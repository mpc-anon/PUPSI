"""Record actual loopback RTT/throughput before protocol timing begins."""
import json
import socket
import statistics
import subprocess
import threading
import time


PROFILES = {'LAN': ('0.1ms', '1000mbit', 0.2, 1000),
            'WAN200': ('40ms', '200mbit', 80, 200),
            'WAN50': ('40ms', '50mbit', 80, 50),
            'WAN5': ('40ms', '5mbit', 80, 5)}


def probe(profile):
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(('127.0.0.1', 0))
    server.listen(1)
    port = server.getsockname()[1]
    samples, size = [], 1024 * 1024
    errors = []

    def exact(sock, count):
        while count:
            data = sock.recv(min(65536, count))
            if not data:
                raise EOFError('network probe disconnected')
            count -= len(data)

    def worker():
        try:
            connection, _ = server.accept()
            with connection:
                connection.settimeout(30)
                connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                for _ in range(15):
                    exact(connection, 64)
                    connection.sendall(b'x' * 64)
                exact(connection, size)
                connection.sendall(b'x')
        except Exception as e:
            errors.append(repr(e))
        finally:
            server.close()

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    with socket.create_connection(('127.0.0.1', port), timeout=30) as client:
        client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        for i in range(15):
            start = time.perf_counter()
            client.sendall(b'x' * 64)
            exact(client, 64)
            if i >= 3:
                samples.append((time.perf_counter() - start) * 1000)
        start = time.perf_counter()
        client.sendall(b'x' * size)
        exact(client, 1)
        elapsed = time.perf_counter() - start
    thread.join(timeout=35)
    if thread.is_alive() or errors:
        raise RuntimeError(f'network probe failed: {errors}')
    target = PROFILES.get(profile)
    median = statistics.median(samples)
    if target and median < target[2] * 0.5:
        raise RuntimeError(f'RTT {median:.3f}ms is inconsistent with target {target[2]}ms')
    return {'profile': profile, 'target_rtt_ms': target[2] if target else None,
            'target_mbps': target[3] if target else None,
            'observed_rtt_ms_median': median, 'observed_rtt_ms_samples': samples,
            'payload_probe_bytes': size, 'payload_probe_seconds': elapsed,
            'effective_payload_mbps_including_startup_and_ack': 8 * size / elapsed / 1e6,
            'tc_qdisc': json.loads(subprocess.check_output(['tc', '-j', 'qdisc', 'show', 'dev', 'lo'])),
            'note': 'Probe excluded from protocol timing. Effective throughput includes TCP startup and final RTT.'}
