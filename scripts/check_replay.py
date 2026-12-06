"""Check reproduced v0.4 CSVs against archived outputs, without modifying either."""
import argparse
import hashlib
from pathlib import Path
import pandas as pd
from pandas.testing import assert_frame_equal

ROOT = Path(__file__).resolve().parents[1]
FILES = ('screening.csv', 'replay_summary.csv', 'replay_timeseries.csv')

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('replay', type=Path)
    p.add_argument('--reference', type=Path, default=ROOT / 'results_v04')
    args = p.parse_args()
    for name in FILES:
        a, b = args.reference / name, args.replay / name
        sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
        exact = sha(a) == sha(b)
        left, right = pd.read_csv(a), pd.read_csv(b)
        # Preserve shape, column labels, order, bool/string values; allow only small numeric drift.
        assert_frame_equal(left, right, check_exact=False, atol=1e-7, rtol=1e-8,
                           check_dtype=False, check_like=False)
        print(f'{name}: {len(left)} rows; numerical/categorical comparison PASS; byte-identical={exact}')
    print('PASS: all three v0.4 CSVs compared')

if __name__ == '__main__':
    main()
