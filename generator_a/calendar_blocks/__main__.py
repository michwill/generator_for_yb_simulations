"""python -m calendar_blocks --start 2026-01-05 --days 28 --seed 0 --out path.npz"""
import argparse

from . import generate
from ._eligibility import RULES


def main():
    parser = argparse.ArgumentParser(description='Joint BTC/ETH calendar-block paths')
    parser.add_argument('--start', required=True, help='Monday 00:00 UTC; enough eligible prior history is required for before-start')
    parser.add_argument('--days', type=int, required=True, help='28 or 112; full-record exception: 2024-01-02, 1033, full-history')
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--donors', choices=RULES, default='before-start')
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    generate(args.start, args.days, args.seed, args.donors).save(args.out)


if __name__ == '__main__':
    main()
