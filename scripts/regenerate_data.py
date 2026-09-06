#!/usr/bin/env python3
"""
regenerate_data.py -- rebuilds roster.csv, identity_map.csv, ground_truth.csv,
and activity.parquet from the generators in src/identity_fixtures/generation/.

Usage:
    python scripts/regenerate_data.py [--seed N]

Deterministic given the same seed -- diff the output before committing if
you change generation logic, so drift/shadow case counts don't silently
shift.
"""

import argparse
import dataclasses
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from identity_fixtures.generation import build_roster, build_activity, DEFAULT_SEED  # noqa: E402

DATA_DIR = REPO_ROOT / "src" / "identity_fixtures" / "data"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Generating roster (seed={args.seed})...")
    employees, identity_map_rows = build_roster(seed=args.seed)

    roster_rows = []
    ground_truth_rows = []
    for e in employees:
        row = dataclasses.asdict(e)
        row["aws_iam_groups"] = ";".join(e.aws_iam_groups)
        row["aws_iam_policies"] = ";".join(e.aws_iam_policies)
        del row["case_type"], row["case_notes"], row["first_name"], row["last_name"], row["preferred_name"]
        roster_rows.append(row)
        ground_truth_rows.append({
            "employee_id": e.employee_id,
            "case_type": e.case_type,
            "notes": e.case_notes,
        })

    roster_df = pd.DataFrame(roster_rows)
    roster_path = DATA_DIR / "roster.csv"
    roster_df.to_csv(roster_path, index=False)
    print(f"  wrote {len(roster_df)} rows -> {roster_path.relative_to(REPO_ROOT)}")

    identity_map_df = pd.DataFrame(identity_map_rows)
    identity_map_path = DATA_DIR / "identity_map.csv"
    identity_map_df.to_csv(identity_map_path, index=False)
    print(f"  wrote {len(identity_map_df)} rows -> {identity_map_path.relative_to(REPO_ROOT)}")

    ground_truth_df = pd.DataFrame(ground_truth_rows)
    ground_truth_path = DATA_DIR / "ground_truth.csv"
    ground_truth_df.to_csv(ground_truth_path, index=False)
    print(f"  wrote {len(ground_truth_df)} rows -> {ground_truth_path.relative_to(REPO_ROOT)}")

    case_counts = ground_truth_df["case_type"].value_counts().to_dict()
    print(f"  case_type breakdown: {case_counts}")

    print("Generating activity time series (this takes a moment)...")
    events = build_activity(employees, seed=args.seed)
    activity_df = pd.DataFrame(events)
    activity_path = DATA_DIR / "activity.parquet"
    activity_df.to_parquet(activity_path, index=False)
    print(f"  wrote {len(activity_df)} events -> {activity_path.relative_to(REPO_ROOT)}")
    print(f"  date range: {activity_df['event_time'].min()} .. {activity_df['event_time'].max()}")
    print(f"  distinct identities with activity: {activity_df['employee_id'].nunique()}")

    print("Done.")


if __name__ == "__main__":
    main()
