"""SHA-256 for a local connectivity directory without publishing scene IDs."""
import hashlib
import sys
from pathlib import Path


def scan(root):
    source = root/'scans.txt'
    names = sorted(source.read_text(encoding='ascii').splitlines())
    if len(names) != len(set(names)) or len(names) != 90 or not all(x.isalnum() for x in names):
        raise ValueError('unexpected map index')
    files = [('scans.txt', source)]
    files.extend((f'map-{i:03}.json', root/(name+'_connectivity.json'))
                 for i, name in enumerate(names, 1))
    for label, f in files:
        print(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+label)


if __name__ == '__main__':
    scan(Path(sys.argv[1]))
