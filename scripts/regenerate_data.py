#!/usr/bin/env python3
"""
regenerate_data.py -- rebuilds roster.csv, identity_map.csv, ground_truth.csv,
activity.parquet, and the GCP-side files (gcp_iam_bindings.csv,
gcp_service_accounts.csv, gcp_ground_truth.csv, gcp_activity.parquet)
from the generators in src/identity_fixtures/generation/.

Usage:
    python scripts/regenerate_data.py [--seed N]

Deterministic given the same seed -- diff the output before committing if
you change generation logic, so drift/shadow case counts don't silently
shift. That statement is stale for gcp_activity.parquet only: it depends
on Python hash ordering (gcp_activity.py:61), so compare it under a fixed
PYTHONHASHSEED and leave the committed file as is unless regenerating it
deliberately.
"""

import argparse
import dataclasses
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from identity_fixtures.generation import build_roster, build_activity, DEFAULT_SEED  # noqa: E402
from identity_fixtures.generation.gcp_roster import (  # noqa: E402
    build_gcp_bindings_for_humans, build_gcp_service_accounts,
)
from identity_fixtures.generation.gcp_activity import build_gcp_activity  # noqa: E402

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

    print("Generating GCP IAM bindings, service accounts, and activity...")
    human_bindings, human_gt_rows, shadow_ids, legit_broad_ids = build_gcp_bindings_for_humans(
        employees, seed=args.seed
    )
    service_accounts, sa_bindings, sa_gt_rows = build_gcp_service_accounts(seed=args.seed)
    gcp_events, key_last_used_by_sa_id = build_gcp_activity(
        employees, shadow_ids, legit_broad_ids, service_accounts, sa_bindings, seed=args.seed
    )
    for sa in service_accounts:
        if sa.sa_id in key_last_used_by_sa_id:
            sa.key_last_used_date = key_last_used_by_sa_id[sa.sa_id]

    all_bindings = human_bindings + sa_bindings
    bindings_df = pd.DataFrame([dataclasses.asdict(b) for b in all_bindings])
    bindings_path = DATA_DIR / "gcp_iam_bindings.csv"
    bindings_df.to_csv(bindings_path, index=False)
    print(f"  wrote {len(bindings_df)} rows -> {bindings_path.relative_to(REPO_ROOT)}")

    sa_rows = []
    for sa in service_accounts:
        row = dataclasses.asdict(sa)
        del row["case_type"], row["case_notes"]
        sa_rows.append(row)
    service_accounts_df = pd.DataFrame(sa_rows)
    service_accounts_path = DATA_DIR / "gcp_service_accounts.csv"
    service_accounts_df.to_csv(service_accounts_path, index=False)
    print(f"  wrote {len(service_accounts_df)} rows -> {service_accounts_path.relative_to(REPO_ROOT)}")

    gcp_ground_truth_df = pd.DataFrame(human_gt_rows + sa_gt_rows)
    gcp_ground_truth_path = DATA_DIR / "gcp_ground_truth.csv"
    gcp_ground_truth_df.to_csv(gcp_ground_truth_path, index=False)
    print(f"  wrote {len(gcp_ground_truth_df)} rows -> {gcp_ground_truth_path.relative_to(REPO_ROOT)}")
    print(f"  GCP case_type breakdown: {gcp_ground_truth_df['case_type'].value_counts().to_dict()}")

    gcp_activity_df = pd.DataFrame(gcp_events)
    gcp_activity_path = DATA_DIR / "gcp_activity.parquet"
    gcp_activity_df.to_parquet(gcp_activity_path, index=False)
    print(f"  wrote {len(gcp_activity_df)} GCP events -> {gcp_activity_path.relative_to(REPO_ROOT)}")

    print("Done.")


if __name__ == "__main__":
    main()
