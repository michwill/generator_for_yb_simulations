"""Make one simulator feed from a saved joint Generator A path."""
import argparse
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from calendar_blocks import JointPath
from . import daily, hourly


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--path', type=Path, required=True)
    parser.add_argument('--asset', choices=('btc', 'eth'), required=True)
    parser.add_argument('--model', choices=('daily', 'hourly'), default='daily')
    parser.add_argument('--hourly-fit', type=Path, help='directory containing the fitted hourly model and residuals')
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve() == args.path.resolve():
        parser.error('Choose a separate output file for the report feed')
    if args.hourly_fit and args.model != 'hourly':
        parser.error('--hourly-fit requires --model hourly')
    path = JointPath.load(args.path)
    if args.model == 'daily':
        ts, price = daily.reports(path, args.asset, args.seed)
    else:
        ts, price = hourly.reports(path, args.asset, args.seed, args.hourly_fit or hourly.DEFAULT_MODEL)
    if not (len(ts) and len(ts) == len(price) and np.all(np.diff(ts) > 0)
            and np.isfinite(price).all() and np.all(price > 0)):
        raise ValueError('Invalid report timestamps or prices')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=args.out.parent, delete=False) as handle:
        tmp = Path(handle.name)
        try:
            np.savez(handle, ts=ts, price=price)
            handle.flush()
            tmp.replace(args.out)
        finally:
            tmp.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
