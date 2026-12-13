"""Compact output evidence, computed strictly outside protocol update timers."""
import hashlib


def intersection_fingerprint(elements):
    digest = hashlib.sha256()
    for element in sorted(elements):
        digest.update(element.encode('utf-8'))
        digest.update(b'\n')
    return {'size': len(elements), 'sorted_utf8_lines_sha256': digest.hexdigest()}
