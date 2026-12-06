"""Generate or check SHA-256 for repository contents; excludes caches and local replay outputs."""
import argparse
import hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'SHA256SUMS.txt'
SKIP = {'.git', '.venv', 'venv', '__pycache__', '.pytest_cache', '.replay', 'build', 'dist', 'htmlcov'}

def paths():
    return sorted((p for p in ROOT.rglob('*') if p.is_file() and p != MANIFEST
                   and not any(part in SKIP or part.endswith('.egg-info') for part in p.relative_to(ROOT).parts)
                   and p.suffix not in {'.pyc', '.pyo'} and p.name not in {'.DS_Store', '.env', '.coverage'}),
                  key=lambda p: p.relative_to(ROOT).as_posix())

def current():
    return ''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}\n' for p in paths())

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['write', 'check'])
    args = parser.parse_args()
    value = current()
    if args.mode == 'write':
        MANIFEST.write_text(value, encoding='utf-8', newline='\n')
        print(f'Wrote {len(value.splitlines())} entries')
    else:
        if MANIFEST.read_text(encoding='utf-8') != value:
            raise SystemExit('FAIL: manifest mismatch; inspect changed, missing or unlisted files')
        print(f'PASS: {len(value.splitlines())} manifest entries')

if __name__ == '__main__':
    main()
