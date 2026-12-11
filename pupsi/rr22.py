"""Owner-local adapter to the native RR22 implementation; no oracle input."""
import json
import subprocess
import tempfile
from pathlib import Path


def initial_intersection(elements, role, config):
    with tempfile.TemporaryDirectory(prefix='pupsi-rr22-') as temporary:
        root = Path(temporary)
        own, output, metrics = root/'input.csv', root/'intersection.csv', root/'metrics.json'
        values = sorted(elements)
        if any(len(x) != 32 or any(c not in '0123456789abcdef' for c in x) for x in values):
            raise ValueError('RR22 adapter requires canonical 128-bit hex element IDs')
        own.write_text('\n'.join(values)+'\n')
        command = [config['rr22_binary'], '0' if role == 'S' else '1', str(own), str(output),
                   str(metrics), f'127.0.0.1:{config["rr22_port"]}',
                   str(config.get('rr22_ssp',40)), str(config.get('rr22_threads',4))]
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, timeout=600)
        if result.returncode:
            raise RuntimeError(f'RR22 failed ({result.returncode}): {result.stdout[-2000:]}')
        stats = json.loads(metrics.read_text())
        if stats['set_size'] != len(elements):
            raise ValueError('native RR22 input size mismatch')
        if role == 'S':
            if output.exists() or 'intersection_size' in stats:
                raise ValueError('RR22 sender must not receive intersection output')
            return None, stats
        intersection = set(output.read_text().splitlines())
        if not intersection <= elements or len(intersection) != stats['intersection_size']:
            raise ValueError('invalid native receiver output')
        return intersection, stats
