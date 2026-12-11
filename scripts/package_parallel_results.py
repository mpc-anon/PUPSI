"""Assemble a standalone, checksummed archive from completed real evidence."""
import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    for name in ('suite', 'reference', 'analysis', 'public', 'archive'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    suite, reference, analysis, public, archive = map(Path, (
        args.suite, args.reference, args.analysis, args.public, args.archive))
    complete = json.loads((suite / 'complete.json').read_text())
    assert complete['all_passed'] and complete['completed'] == 12
    public.mkdir(parents=True, exist_ok=True)
    shutil.copytree(suite, public / 'raw', dirs_exist_ok=True)
    for file in analysis.iterdir():
        if file.is_file() and file.name != 'manifest-sha256.json':
            shutil.copy2(file, public / file.name)
    # Enough original evidence to re-run the independent paired-input audit;
    # the full original roles are already retained in the original dataset.
    for kind in ('insertion', 'deletion', 'mixed'):
        for rep in (1, 2, 3):
            relative = Path(f'{kind}-N32-u1-LAN') / f'repetition-{rep}'
            dest = public / 'historical-reference' / relative
            dest.mkdir(parents=True, exist_ok=True)
            for name in ('summary.json', 'config.json', 'S-input.json', 'R-input.json'):
                shutil.copy2(reference / relative / name, dest / name)
    for file in public.rglob('*'):
        if file.is_file() and file.suffix in ('.json', '.md', '.log', '.svg', '.tex', '.txt'):
            file.write_bytes(file.read_bytes().replace(b'\r\n', b'\n'))
    manifest = {file.relative_to(public).as_posix(): hashlib.sha256(file.read_bytes()).hexdigest()
                for file in sorted(public.rglob('*')) if file.is_file() and file.name != 'manifest-sha256.json'}
    (public / 'manifest-sha256.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8', newline='\n')
    shutil.copy2(public / 'manifest-sha256.json', analysis / 'manifest-sha256.json')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
        for file in public.rglob('*'):
            if file.is_file():
                z.write(file, 'PUPSI-parallel-updates/' + file.relative_to(public).as_posix())
    print(f'Archived {len(manifest)} files: {archive}')


if __name__ == '__main__':
    main()
