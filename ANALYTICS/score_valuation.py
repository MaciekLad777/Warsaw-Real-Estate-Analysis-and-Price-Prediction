"""Score a weekly feature table with the frozen transaction valuation bundle."""
import argparse
from pathlib import Path
import joblib
import pandas as pd
from .valuation_research import score


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--offers', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    bundle = joblib.load(args.model)
    offers = pd.read_parquet(args.offers)
    latest = offers[offers.valuation_date.eq(offers.valuation_date.max())]
    result = score(bundle, latest)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    result.to_parquet(args.out, index=False)
    print(result.valuation_mode.value_counts().to_string())


if __name__ == '__main__':
    main()
