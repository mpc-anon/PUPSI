"""Verify vendored source archives, unpack and apply the recorded API patch."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

manifest=json.loads(Path('/bridge/manifest.json').read_text())
for name,destination in [('volepsi-visa.zip','/opt/rr22-visa'),
                         ('sparsehash-c11.zip','/opt/sparsehash')]:
    source=Path('/vendor')/name
    assert hashlib.sha256(source.read_bytes()).hexdigest()==manifest['archives'][name]
    target=Path(destination)
    target.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(source) as archive:
        for member in archive.infolist():
            parts=Path(member.filename).parts[1:]
            if not parts:continue
            path=target.joinpath(*parts)
            if not path.resolve().is_relative_to(target.resolve()):
                raise ValueError('archive path outside extraction directory')
            if member.is_dir():path.mkdir(parents=True,exist_ok=True)
            else:
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(archive.read(member))
subprocess.run([sys.executable,'/bridge/compat.py','/opt/rr22-visa'],check=True)
cmake=Path('/opt/rr22-visa/CMakeLists.txt')
with cmake.open('a') as f:
    f.write('\nadd_executable(pupsi_rr22 /bridge/bridge.cpp)\n'
            'target_link_libraries(pupsi_rr22 PRIVATE volePSI)\n')
