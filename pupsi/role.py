"""Independent sender, receiver and initial-only cloud processes."""
import argparse
import json
import resource
import secrets
import time
from pathlib import Path

from .channel import Channel, connect, listener
from .crypto import (Q, PublicKey, SecretKey, bucket, bucket_from_encoding, check_parameters, encode,
                     encrypted_convolution, evaluate, polynomial)
from .private import OT, evaluate_equality, garble_equality
from .parallel import LocalWorkers


def memory_mb():
    # Linux ru_maxrss: cumulative process peak in KiB, not phase-local peak.
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


class Owner:
    def __init__(self, role, inputs, config):
        self.role, self.config, self.inputs = role, config, inputs
        self.elements = set(inputs['initial'])
        if len(self.elements) != len(inputs['initial']):
            raise ValueError('duplicate initial input')
        self.polys, self.cache = {}, {}
        self.components = {}
        self.preparation_token = object()

    def initial_buckets(self):
        active = self.config.get('benchmark_active_buckets')
        if active is not None:
            if (self.config.get('initial_psi') != 'rr22' or
                    self.config.get('preset_initial_state', False) or
                    not self.config.get('initial_cache_offline', False)):
                raise ValueError('reduced-cache benchmark requires real RR22 and offline initial caches')
            if (not active or active != sorted(set(active)) or
                    any(type(j) is not int or not 0 <= j < self.config['m'] for j in active)):
                raise ValueError('invalid public active bucket coverage')
        self.buckets = {j: set() for j in (active if active is not None else range(self.config['m']))}
        self.encoding_to_element = {}
        for x in self.elements:
            a = encode(x, self.config)
            j = bucket_from_encoding(a, self.config)
            if active is not None and j not in self.buckets:
                continue
            if a in self.encoding_to_element:
                raise ValueError('encoding collision detected')
            self.encoding_to_element[a] = x
            self.buckets[j].add(x)
        self.check_state()

    def require_active(self, indices):
        active = self.config.get('benchmark_active_buckets')
        if active is not None and any(j not in self.buckets for j in indices):
            raise ValueError('benchmark attempted to access an unmaterialized bucket')

    def component(self, name, start):
        self.components[name] = self.components.get(name, 0.0) + time.perf_counter() - start

    def check_state(self, indices=None):
        if len(self.elements) > self.config['nmax']:
            raise ValueError('Nmax exceeded')
        if any(len(self.buckets[j]) > self.config['delta'] for j in (self.buckets if indices is None else indices)):
            raise ValueError('bucket overflow')

    def prepare_refresh(self, minus, plus, base_minus=()):
        # Pure local preparation: does not install future state or send anything.
        minus, plus, base_minus = set(minus), set(plus), set(base_minus)
        plus_by_bucket = {}
        for x in plus:
            plus_by_bucket.setdefault(bucket(x, self.config), set()).add(x)
        indices = sorted({bucket(x, self.config) for x in minus} | plus_by_bucket.keys())
        self.require_active(indices)
        contents = {j: (self.buckets[j] - minus - base_minus) |
                       plus_by_bucket.get(j, set()) for j in indices}
        polys = {j: polynomial(contents[j], self.role, self.config) for j in indices}
        ciphertexts = {j: self.workers.encrypt_async(self.sk.pk, polys[j], sk=self.sk) for j in indices}
        return {'minus': minus, 'plus': plus, 'contents': contents, 'polys': polys,
                'pending': ciphertexts, 'entries': None, 'consumed': False,
                'owner_token': self.preparation_token, 'public_modulus': self.sk.pk.n,
                'before': {j:self.buckets[j]-base_minus for j in indices},
                'plus_by_bucket':plus_by_bucket,
                'minus_encoding':{x:encode(x,self.config) for x in minus},
                'plus_encoding':{x:encode(x,self.config) for x in plus}}

    @staticmethod
    def finish_preparation(prepared):
        if prepared['entries'] is None:
            prepared['entries'] = [[j, pending.result()] for j, pending in prepared['pending'].items()]
        return prepared

    def refresh(self, minus, plus, send=True, prepared=None):
        start = time.perf_counter()
        minus, plus = set(minus), set(plus)
        if not minus <= self.elements or plus & self.elements:
            raise ValueError('invalid update history')
        if prepared is None:
            prepared = self.prepare_refresh(minus, plus)
        if prepared['minus'] != minus or prepared['plus'] != plus:
            raise ValueError('prepared refresh batch mismatch')
        if prepared['consumed'] or prepared['owner_token'] is not self.preparation_token or prepared['public_modulus'] != self.sk.pk.n:
            raise ValueError('prepared refresh already consumed or belongs to another owner/key')
        indices = sorted(prepared['polys'])
        if any(self.buckets[j] != prepared['before'][j] for j in indices):
            raise ValueError('stale prepared bucket snapshot')
        if self.config.get('offline_update_preparation',False) and (prepared['entries'] is None or 'wire_frame' not in prepared):
            raise ValueError('update coefficients were not fully prepared before online phase')
        prepared['consumed'] = True
        self.elements.difference_update(minus)
        self.elements.update(plus)
        for x in minus:
            del self.encoding_to_element[prepared['minus_encoding'][x]]
        for x in plus:
            a = prepared['plus_encoding'][x]
            if a in self.encoding_to_element:
                raise ValueError('encoding collision detected')
            self.encoding_to_element[a] = x
        plus_by_bucket = prepared['plus_by_bucket']
        for j in indices:
            self.buckets[j] -= minus
            self.buckets[j] |= plus_by_bucket.get(j, set())
            if self.buckets[j] != prepared['contents'][j]:
                raise ValueError('stale prepared bucket snapshot')
        self.check_state(indices)
        self.finish_preparation(prepared)
        self.polys.update(prepared['polys'])
        self.component('refresh_local_seconds', start)
        self.components['refreshed_buckets'] = self.components.get('refreshed_buckets', 0) + len(indices)
        if send:
            # Publication order and fixed-length ciphertext vectors unchanged.
            if 'wire_frame' in prepared:self.peer.send_prepared(prepared['wire_frame'])
            else:self.peer.send(prepared['entries'])
        return prepared['entries']

    def receive_refresh(self):
        entries = self.peer.recv()
        previous = -1
        for j, ciphertexts in entries:
            if not previous < j < self.config['m'] or len(ciphertexts) != self.config['delta'] + 1:
                raise ValueError('invalid refresh shape')
            self.require_active([j])
            self.cache[j] = ciphertexts
            previous = j

    def prepare_match_material(self, candidates):
        candidates = sorted(candidates)
        secrets.SystemRandom().shuffle(candidates)
        alpha = [encode(x, self.config) for x in candidates]
        masks = [secrets.randbelow(self.other_pk.n - self.tmax) for _ in alpha]
        indices = [bucket_from_encoding(a, self.config) for a in alpha]
        self.require_active(indices)
        return (candidates, alpha, masks, self.workers.encrypt_async(self.other_pk, masks),
                indices, [s % Q for s in masks])

    def match(self, owner, candidates, tag):
        """The peer holding the candidates does encrypted evaluation locally."""
        sid = self.session + tag.encode()
        start = time.perf_counter()
        if self.role != owner:
            material = self.prepared_match_material.pop(tag, None)
            if material is None:
                if self.config.get('offline_update_preparation',False):
                    raise ValueError('match material was not prepared before online phase')
                candidates, alpha, masks, encrypted_masks, indices, residues = self.prepare_match_material(candidates)
                encrypted_masks = encrypted_masks.result()
            else:
                candidates, alpha, masks, encrypted_masks, indices, residues = material
            self.require_active(indices)
            encrypted = self.workers.evaluate_and_mask(
                self.other_pk, [self.cache[j] for j in indices],
                alpha, masks, Q, encrypted_masks=encrypted_masks)
            self.component('encrypted_evaluation_and_mask_seconds', start)
            self.peer.send(encrypted)
        else:
            encrypted = self.peer.recv()
            start = time.perf_counter()
            residues = [v % Q for v in self.workers.decrypt(self.sk, encrypted)]
            self.component('match_decryption_seconds', start)
            alpha = None
        count = len(residues)
        if count == 0:
            return set() if self.role == 'R' else None
        start = time.perf_counter()
        if self.role == 'S':
            shares = garble_equality(self.peer, self.ot, residues, Q.bit_length(), sid)
        else:
            shares = evaluate_equality(self.peer, self.ot, residues, Q.bit_length(), sid)
        if owner == 'S':
            if self.role == 'S':
                self.peer.send(shares)
                self.component('private_match_wall_seconds', start)
                return None
            sender_shares = self.peer.recv()
            self.component('private_match_wall_seconds', start)
            return {x for x, a, b in zip(candidates, shares, sender_shares) if a == b}
        if self.role == 'S':
            messages = []
            for a, share in zip(alpha, shares):
                pair = [b'\x00' * 33, b'\x00' * 33]
                pair[share] = b'\x01' + a.to_bytes(32, 'big')
                messages.append(pair)
            self.ot.send(messages)
            self.component('private_match_wall_seconds', start)
            return None
        delivered = self.ot.recv(shares)
        self.component('private_match_wall_seconds', start)
        mapping = self.encoding_to_element
        result = set()
        for item in delivered:
            if item[0] == 1:
                a = int.from_bytes(item[1:], 'big')
                if a not in mapping:
                    raise ValueError('delivered match absent from receiver state')
                result.add(mapping[a])
            elif item != b'\x00' * 33:
                raise ValueError('invalid no-match marker')
        return result

    def run(self):
        role, config = self.role, self.config
        offline_updates=config.get('offline_update_preparation',False)
        if offline_updates and not config.get('precompute_updates',False):
            raise ValueError('offline update boundary requires local preparation enabled')
        schedule=config.get('benchmark_update_networks')
        if schedule is not None and (len(schedule)!=config['days'] or any(n not in ('LAN','WAN200') for n in schedule)):
            raise ValueError('invalid public benchmark network schedule')
        if role == 'S':
            server = listener(config['peer_port'])
            self.peer = Channel(server.accept()[0])
            server.close()
        else:
            self.peer = connect(config['peer_port'])
        preset = config.get('preset_initial_state', False)
        rr22 = config.get('initial_psi', 'cloud') == 'rr22'
        if preset and rr22:
            raise ValueError('RR22 and preset state are mutually exclusive')
        cloud = None if preset or rr22 else connect(config['cloud_port'])
        if cloud is not None:
            cloud.send({'role': role})
        self.peer.barrier(role)
        start, sent0 = time.perf_counter(), self.peer.sent + (cloud.sent if cloud is not None else 0)
        self.initial_buckets()
        cache_indices = sorted(self.buckets)
        phase_start = time.perf_counter()
        self.sk = SecretKey(config['paillier_bits'], experimental_legacy=config.get('experimental_legacy_paillier', False))
        self.component('key_generation_seconds', phase_start)
        if role == 'S':
            self.session = secrets.token_bytes(32)
            self.peer.send([self.sk.pk.n, self.session])
            self.other_pk = PublicKey(self.peer.recv())
        else:
            n, self.session = self.peer.recv()
            self.other_pk = PublicKey(n)
            self.peer.send(self.sk.pk.n)
        keys = [self.sk.pk, self.other_pk] if role == 'S' else [self.other_pk, self.sk.pk]
        self.tmax, self.smax = check_parameters(config, keys)
        self.workers = LocalWorkers(config.get('workers', 1),
            encrypt_chunk=config.get('encrypt_chunk', 8),
            evaluate_chunk=config.get('evaluate_chunk', 16),
            inline_decrypt_limit=config.get('inline_decrypt_limit', 0),
            resident_keys=config.get('resident_keys', False), own_key=self.sk, peer_key=self.other_pk)
        phase_start = time.perf_counter()
        self.ot = OT(self.peer, role, self.session)
        self.component('base_ot_setup_wall_seconds', phase_start)
        offline_entries = None
        if config.get('initial_cache_offline',False):
            if not rr22 or preset:
                raise ValueError('offline cache boundary requires real RR22 initialization')
            offline_entries={}
            batch=2*config.get('workers',1)
            for first in range(0,len(cache_indices),batch):
                pending={j:self.workers.initial_bucket_async(self.buckets[j],role,config)
                         for j in cache_indices[first:first+batch]}
                for j,job in pending.items():
                    value=job.result()[0]
                    self.polys[j]=value['coefficients']
                    offline_entries[j]=value['encrypted']
            self.peer.barrier(role)
            self.offline_initialization={'seconds':time.perf_counter()-start,
                'sent_bytes':self.peer.sent-sent0,'prepared_buckets':len(offline_entries),
                'coefficient_encryptions':len(offline_entries)*(config['delta']+1)}
            self.components={}
            start,sent0=time.perf_counter(),self.peer.sent
        if rr22:
            from .rr22 import initial_intersection
            phase_start = time.perf_counter()
            output, self.rr22_stats = initial_intersection(self.elements, role, config)
            self.component('rr22_total_wall_seconds', phase_start)
        if preset or rr22:
            # Valid-state benchmark, NOT execution of the cloud PSI at d=0.
            # The normal path exchanges all buckets. The explicitly public
            # reduced-cache benchmark exchanges only its declared active region.
            phase_start = time.perf_counter()
            batch = 2*config.get('workers',1) if config.get('parallel_initial_buckets',False) else 8
            if offline_entries is not None:
                # Prepared ciphertexts need no arithmetic scheduling. Amortize
                # network round trips independently of the arithmetic pool size.
                batch = config.get('initial_cache_batch', batch)
            for first in range(0, len(cache_indices), batch):
                indices = cache_indices[first:first+batch]
                if offline_entries is not None:
                    entries=[[j,offline_entries[j]] for j in indices]
                elif config.get('parallel_initial_buckets',False):
                    pending = {j:self.workers.initial_bucket_async(self.buckets[j],role,config) for j in indices}
                    entries=[]
                    for j in indices:
                        value=pending[j].result()[0]
                        self.polys[j]=value['coefficients']
                        entries.append([j,value['encrypted']])
                        for name in ('polynomial_worker_seconds','encryption_worker_seconds'):
                            self.components[name]=self.components.get(name,0)+value[name]
                else:
                    for j in indices:
                        self.polys[j] = polynomial(self.buckets[j], role, config)
                    pending = {j: self.workers.encrypt_async(self.sk.pk, self.polys[j], sk=self.sk) for j in indices}
                    entries = [[j, pending[j].result()] for j in indices]
                if role == 'S':
                    self.peer.send(entries)
                    self.receive_refresh()
                else:
                    self.receive_refresh()
                    self.peer.send(entries)
                if (first // batch) % 8 == 0 or first + batch >= len(cache_indices):
                    print(f'CACHE {role}: {min(first+batch, len(cache_indices))}/{len(cache_indices)} materialized buckets (global m={config["m"]})', flush=True)
            if set(self.cache) != set(cache_indices):
                raise ValueError('incomplete peer coefficient cache')
            self.component('preset_cache_preparation_seconds' if preset else 'rr22_cache_preparation_seconds', phase_start)
            if preset:
                output = set(self.inputs['preset_initial_intersection']) if role == 'R' else None
            if role == 'R' and not output <= self.elements:
                raise ValueError('invalid preset receiver intersection')
        else:
            # Build even empty buckets, with fresh owner-specific dummy roots.
            phase_start = time.perf_counter()
            self.polys = {j: polynomial(self.buckets[j], role, config) for j in self.buckets}
            own_cache = [[j, self.workers.encrypt(self.sk.pk, self.polys[j], sk=self.sk)] for j in self.buckets]
            self.component('initial_polynomials_and_cache_encryption_seconds', phase_start)
            phase_start = time.perf_counter()
            if role == 'S':
                self.peer.send(own_cache)
                self.receive_refresh()
            else:
                self.receive_refresh()
                self.peer.send(own_cache)
            self.component('initial_cache_exchange_seconds', phase_start)
            receiver_pk = keys[1]
            phase_start = time.perf_counter()
            upload = [self.workers.encrypt(receiver_pk, self.polys[j], sk=self.sk if role == 'R' else None) for j in self.buckets]
            self.component('cloud_upload_encryption_seconds', phase_start)
            phase_start = time.perf_counter()
            cloud.send({'pk': receiver_pk.n, 'smax': self.smax, 'coefficients': upload})
            self.component('cloud_upload_send_seconds', phase_start)
            phase_start = time.perf_counter()
            response = cloud.recv()
            self.component('cloud_response_wait_seconds', phase_start)
            output = None
            if role == 'R':
                phase_start = time.perf_counter()
                recovered = [[v % Q for v in self.workers.decrypt(self.sk, p)] for p in response]
                output = {x for x in self.elements if evaluate(recovered[bucket(x, config)], encode(x, config)) == 0}
                self.component('cloud_response_recovery_seconds', phase_start)
            elif response != 'done':
                raise ValueError('cloud status mismatch')
        self.peer.barrier(role)
        records = [self.record(0, time.perf_counter() - start, self.peer.sent + (cloud.sent if cloud is not None else 0) - sent0
                               + (self.rr22_stats['sent_bytes'] if rr22 else 0), output)]
        if cloud is not None:
            cloud.sock.close()
        for day, change in enumerate(self.inputs['updates'], 1):
            network_control_seconds=network_control_sent=0;network_change_evidence=None
            round_network=schedule[day-1] if schedule is not None else config.get('network')
            if schedule is not None and (day==1 or schedule[day-1]!=schedule[day-2]):
                # Public experimental environment setup, outside both local and
                # online protocol clocks. OT state is NOT reset at this boundary.
                control_start=time.perf_counter();control_sent0=self.peer.sent
                self.peer.barrier(role)
                if role=='S':
                    import subprocess
                    from .network import PROFILES,probe
                    delay,rate,_,_=PROFILES[round_network]
                    subprocess.run(['tc','qdisc','change','dev','lo','root','netem','delay',delay,'rate',rate,'limit','100000'],check=True)
                    network_change_evidence=probe(round_network)
                self.peer.barrier(role)
                network_control_seconds=time.perf_counter()-control_start
                network_control_sent=self.peer.sent-control_sent0
            self.peer.barrier(role)
            start, sent0 = time.perf_counter(), self.peer.sent
            self.components = {}
            cache_buckets = config.get('randomizer_cache_buckets', 0)
            offline_start = time.perf_counter()
            if cache_buckets:
                # Before inspecting the current batch. Public cache capacities
                # and previous unused inventory alone determine the refill.
                self.workers.refill_randomizers(self.sk.pk, self.other_pk,
                    cache_buckets * (config['delta'] + 1),
                    config.get('randomizer_cache_masks', 4), self.sk)
            offline_seconds = time.perf_counter() - offline_start if cache_buckets else 0.0
            self.components['randomizer_precompute_seconds'] = offline_seconds
            response_start = time.perf_counter()
            minus, plus = set(change['minus']), set(change['plus'])
            if len(minus) != len(change['minus']) or len(plus) != len(change['plus']):
                raise ValueError('duplicate update elements')
            if not minus <= self.elements or plus & self.elements:
                raise ValueError('invalid input history')
            pipeline = config.get('pipeline_updates', False)
            prepared_first = prepared_last = None
            self.prepared_match_material = {}
            preparation_seconds = preparation_sync_seconds = 0.0
            if config.get('precompute_updates', False):
                # Both owners prepare concurrently, after this batch is available.
                # R's future insertion snapshot excludes R deletions, but is not
                # installed until matching and intersection merge have finished.
                phase_start = time.perf_counter()
                prepared_first = self.prepare_refresh(minus, set() if role == 'R' else plus)
                if role == 'R' and not pipeline:
                    prepared_last = self.prepare_refresh(set(), plus, base_minus=minus)
                # Candidate order, mask coins and mask ciphertexts are local;
                # polynomial evaluation must wait for the peer's refreshed cache.
                batches = [('S-del', minus), ('S-add', plus)] if role == 'S' else [('R-add', plus)]
                for label, candidates in batches:
                    self.prepared_match_material[f'{day}/{label}'] = self.prepare_match_material(candidates)
                if role == 'R' and pipeline:
                    prepared_last = self.prepare_refresh(set(), plus, base_minus=minus)
                self.finish_preparation(prepared_first)
                if prepared_last is not None and (not pipeline or offline_updates):
                    self.finish_preparation(prepared_last)
                for tag, material in self.prepared_match_material.items():
                    candidates, alpha, masks, pending, indices, residues = material
                    self.prepared_match_material[tag] = candidates, alpha, masks, pending.result(), indices, residues
                if offline_updates:
                    for prepared in (prepared_first,prepared_last):
                        if prepared is not None:
                            prepared['wire_frame']=Channel.prepare_frame(prepared['entries'])
                preparation_seconds = time.perf_counter() - phase_start
                self.components['refresh_preparation_seconds'] = preparation_seconds
                # No new network barrier: proceed as soon as this owner's
                # preparation is ready; ordinary protocol receives await data.
            local_ready=time.perf_counter()
            ready_sent0=self.peer.sent
            if offline_updates:self.peer.barrier(role)
            online_start = time.perf_counter()
            online_sent0=self.peer.sent
            deferred_insertion_seconds = 0.0
            # Publish R deletion, S combined, then R insertion in paper order.
            if role == 'R':
                self.refresh(minus, set(), prepared=prepared_first)
                self.receive_refresh()
            else:
                self.receive_refresh()
                self.refresh(minus, plus, prepared=prepared_first)
            deleted = self.match('R', minus if role == 'S' else None, f'{day}/S-del')
            added_s = self.match('R', plus if role == 'S' else None, f'{day}/S-add')
            added_r = self.match('S', plus if role == 'R' else None, f'{day}/R-add')
            if role == 'R':
                output.difference_update(minus)
                output.difference_update(deleted)
                output.update(added_s)
                output.update(added_r)
                insertion_start = time.perf_counter()
                self.refresh(set(), plus, prepared=prepared_last)
                deferred_insertion_seconds = time.perf_counter() - insertion_start
            else:
                self.receive_refresh()
            self.peer.barrier(role)
            end = time.perf_counter()
            record = self.record(day, end - start, self.peer.sent - sent0, output)
            record.update(online_seconds=end - online_start,
                          final_receiver_refresh_seconds=deferred_insertion_seconds,
                          response_seconds=end - response_start,
                          randomizer_precompute_seconds=offline_seconds,
                          local_precompute_seconds=preparation_seconds,
                          precompute_sync_seconds=preparation_sync_seconds)
            if offline_updates:
                record.update(local_update_preparation_seconds=local_ready-start,
                    update_readiness_sync_seconds=online_start-local_ready,
                    update_readiness_sent_bytes=online_sent0-ready_sent0,
                    online_only_seconds=end-online_start,
                    online_only_sent_bytes=self.peer.sent-online_sent0,
                    fully_prepared_update_buckets=sum(len(p['polys']) for p in (prepared_first,prepared_last) if p is not None))
                if day==1:
                    examples=[]
                    for p in (prepared_first,prepared_last):
                        if p is not None and p['entries']:
                            j,ciphertexts=p['entries'][0]
                            examples.append({'bucket':j,'contents':sorted(p['contents'][j]),
                                'polynomial_coefficients':p['polys'][j],
                                'encrypted_coefficients':ciphertexts})
                    record['prepared_update_example']={'synthetic_fixture_only':True,
                        'public_modulus':self.sk.pk.n,'examples':examples,
                        'note':'One owner-local prepared bucket for illustration. No secret key, mask values or OT tapes. Fresh bundles are consumed once per update.'}
            if schedule is not None:
                record.update(update_network_profile=round_network,
                    benchmark_network_control_seconds=network_control_seconds,
                    benchmark_network_control_sent_bytes=network_control_sent)
                if network_change_evidence is not None:record['benchmark_network_evidence']=network_change_evidence
            records.append(record)
        self.peer.sock.close()
        self.workers.close()
        return records

    def record(self, day, seconds, sent, output):
        recording_start = time.perf_counter()
        record = {'role': self.role, 'state': day, 'seconds': seconds, 'sent_bytes': sent,
                  'process_peak_rss_mb': memory_mb(), 'components': dict(self.components),
                  'local_worker_peak_rss_mb_by_pid': dict(self.workers.peak_rss),
                  'randomizer_inventory': self.workers.randomizer_counters(),
                  'inline_decryption_count': self.workers.inline_decryptions,
                  'peer_cache_bucket_count': len(self.cache)}
        if self.role == 'R':
            if self.config.get('benchmark_compact_outputs', False):
                from .evidence import intersection_fingerprint
                record['intersection_fingerprint'] = intersection_fingerprint(output)
            else:
                record['intersection'] = sorted(output)
        if self.config.get('benchmark_active_buckets') is not None:
            record['cache_scope'] = {'mode': 'reduced-active-cache-benchmark',
                'global_bucket_count': self.config['m'], 'materialized_bucket_count': len(self.buckets),
                'unmaterialized_buckets_queryable': False, 'inactive_cache_work_executed': False}
        record['output_materialization_seconds_outside_update'] = time.perf_counter() - recording_start
        if day == 0 and hasattr(self, 'rr22_stats'):
            record['rr22'] = dict(self.rr22_stats)
        if day == 0 and hasattr(self,'offline_initialization'):
            record['offline_initialization']=dict(self.offline_initialization)
        return record


def cloud_bucket(payload):
    """Cloud-local job: encrypted coefficients and public parameters only."""
    sender, receiver, delta, n, smax = payload
    pk = PublicKey(n)
    omega_s = [secrets.randbelow(Q) for _ in range(delta + 1)]
    omega_r = [secrets.randbelow(Q) for _ in range(delta + 1)]
    start = time.perf_counter()
    terms_s = encrypted_convolution(sender, omega_s, pk)
    terms_r = encrypted_convolution(receiver, omega_r, pk)
    convolution = time.perf_counter() - start
    start = time.perf_counter()
    out = []
    for k in range(2 * delta + 1):
        c = pk.encrypt(Q * secrets.randbelow(smax + 1))
        out.append(c * terms_s[k] * terms_r[k] % pk.n2)
    return out, convolution, time.perf_counter() - start


def cloud_run(config):
    server = listener(config['cloud_port'])
    parties = {}
    for _ in range(2):
        ch = Channel(server.accept()[0])
        who = ch.recv()['role']
        if who not in ('S', 'R') or who in parties:
            raise ValueError('cloud role mismatch')
        parties[who] = ch
    server.close()
    start = time.perf_counter()
    data = {role: ch.recv() for role, ch in parties.items()}
    if data['S']['pk'] != data['R']['pk'] or data['S']['smax'] != data['R']['smax']:
        raise ValueError('cloud configuration mismatch')
    pk = PublicKey(data['R']['pk'])
    delta = config['delta']
    compute_start = time.perf_counter()
    payloads = ((data['S']['coefficients'][j], data['R']['coefficients'][j],
                 delta, pk.n, data['R']['smax']) for j in range(config['m']))
    pool = None
    if config.get('cloud_workers', 1) > 1:
        import multiprocessing
        from concurrent.futures import ProcessPoolExecutor
        pool = ProcessPoolExecutor(max_workers=config['cloud_workers'],
                                   mp_context=multiprocessing.get_context('spawn'))
        pending = pool.map(cloud_bucket, payloads, chunksize=1)
    else:
        pending = map(cloud_bucket, payloads)
    result = []
    convolution_seconds = mask_seconds = 0.0
    try:
        for out, convolution, masks in pending:
            result.append(out)
            convolution_seconds += convolution
            mask_seconds += masks
            if len(result) % 16 == 0 or len(result) == config['m']:
                print(f'CLOUD {len(result)}/{config["m"]} buckets', flush=True)
    finally:
        if pool is not None:
            pool.shutdown(wait=True)
    compute_seconds = time.perf_counter() - compute_start
    parties['R'].send(result)
    parties['S'].send('done')
    for ch in parties.values():
        ch.sock.close()
    return [{'role': 'CS', 'state': 0, 'seconds': time.perf_counter() - start,
             'sent_bytes': sum(c.sent for c in parties.values()), 'process_peak_rss_mb': memory_mb(),
             'cloud_workers': config.get('cloud_workers', 1),
             'components': {'encrypted_convolution_seconds': convolution_seconds, 'cloud_masks_seconds': mask_seconds,
                            'cloud_compute_elapsed_seconds': compute_seconds}}]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--role', choices=['S', 'R', 'CS'], required=True)
    parser.add_argument('--config', required=True)
    parser.add_argument('--input')
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text())
    if args.role == 'CS':
        records = cloud_run(config)
    else:
        inputs = json.loads(Path(args.input).read_text())
        if len(inputs['updates']) != config['days']:
            raise ValueError('update count differs from public round bound')
        records = Owner(args.role, inputs, config).run()
    Path(args.output).write_text(json.dumps(records, indent=2) + '\n')
    print(json.dumps({'role': args.role, 'completed': True, 'states': len(records)}), flush=True)


if __name__ == '__main__':
    main()
