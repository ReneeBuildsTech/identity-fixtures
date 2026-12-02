# identity-fixtures

A shared, reusable synthetic identity/activity dataset for the IAM/CIEM
portfolio projects. Built first for `ciem-engine`, intended to be reused by
`multicloud-identity-governance` and other repos that need a realistic
identity dataset with deliberately planted drift and shadow-permission
cases, rather than each project hand-rolling its own toy fixtures.

**Everything in this dataset is fictional.** "FinTech Fictional Corp" does
not exist; all 500 names are deliberately absurd (pun surnames, over-the-top
titles) specifically so nobody mistakes this for real PII.

## Install

```bash
pip install "identity-fixtures @ git+https://github.com/ReneeBuildsTech/identity-fixtures.git"
```

## Use

```python
from identity_fixtures import load_roster, load_identity_map, load_activity, load_ground_truth

roster = load_roster()          # 500 employees
identity_map = load_identity_map()  # reconciliation table, deliberately incomplete/stale in places
activity = load_activity()      # ~75k CloudTrail-style events, 180-day window
ground_truth = load_ground_truth()  # answer key -- see warning below
```

GCP-side data (bindings use real GCP predefined role names with real
permissions -- see `docs/SCHEMA.md`'s "GCP-side files" section for why
that's a deliberately different, stronger approach than the AWS side's
fictional policy names):

```python
from identity_fixtures import (
    load_gcp_iam_bindings, load_gcp_service_accounts,
    load_gcp_activity, load_gcp_ground_truth,
)

gcp_bindings = load_gcp_iam_bindings()      # role bindings, org/folder/project hierarchy
gcp_service_accounts = load_gcp_service_accounts()  # synthetic NHI service accounts
gcp_activity = load_gcp_activity()          # Admin-Activity-equivalent events, 180-day window
gcp_ground_truth = load_gcp_ground_truth()  # answer key -- same rule as load_ground_truth()
```

**`load_ground_truth()` is an answer key, not an input feature.** It exists
to score a detection engine's output or as supervised-training labels. If
your pipeline reads it to decide what to flag, it's reading the answer key,
not detecting anything -- keep it on the evaluation side of the wall.

See [`docs/SCHEMA.md`](docs/SCHEMA.md) for the full column-by-column
schema and what each planted case type is testing.

## What's deliberately planted

- **Drift**: stale identity-map entries, orphaned identities with no Okta
  link, naming-format drift across HR/Okta/AWS/the map, and live users
  that were simply never added to the map at all.
- **Shadow permissions**: identities with a narrow, job-appropriate IAM
  policy directly attached, who are *also* in a group carrying
  `AdministratorAccess` -- the group grant is real but never exercised in
  their activity, so it's only detectable by computing effective
  permissions (policy UNION group), not by reading either the policy or
  the activity log alone.

- **A measurable legit AWS admin cohort**: 6 `clean` identities hold
  `platform-admins` and use it occasionally. 5 of them also hold exactly
  one narrow, non-admin policy (`ITSupportIAMReadOnly` or
  `ComplianceAuditReadOnly`) instead of an admin-adjacent role policy, so a
  detector has a narrow grant to judge on them; the sixth, EMP0430, is
  held back because the identity bridge references it. Older text
  describing the cohort as holding only role policies is stale. The
  false-positive rate and precision effects this is expected to have (2 of
  5 and 18 of 20) are predictions until `ciem-engine` measures them. See
  `docs/SPEC-legit-admin-measurability.md`.

This mirrors a real pattern found and fixed in `multicloud-identity-governance`
(`<iam-admin-user>`'s membership in `platform-admins`, carrying
`AdministratorAccess`, shadowing a separately-scoped `GRCPlatformPolicy`) --
the fixture is modeled directly on that finding rather than an invented
scenario.

- **GCP shadowed bindings**: the same shadowing pattern, GCP-native --
  a narrow project-level role binding shadowed by a broader folder- or
  org-level binding via GCP's real IAM hierarchy inheritance.
- **Unused service-account keys**: a live GCP service-account key that
  exists but is never exercised in the activity window -- an NHI
  key-hygiene finding with no AWS-side analog in this fixture.

AWS's other four case types (naming_drift, stale_identity_map,
orphaned_no_okta, unmapped_live_user) are deliberately not ported to GCP
-- they're about HR/Okta/AWS-username reconciliation, a different problem
than IAM entitlement, and don't have a natural GCP equivalent (see
`docs/SCHEMA.md`).

## Regenerating the data

```bash
python -m venv venv && source venv/bin/activate
pip install -e ".[dev]"
python scripts/regenerate_data.py --seed 20260906
pytest tests/ -q
```

Generation is seeded for reproducibility, with one exception: that
statement is stale for `gcp_activity.parquet`, which can vary between
regenerations because it depends on Python hash ordering (see the
known-issue entry in `BUILD_LOG.md`; fix `PYTHONHASHSEED` to compare runs,
and keep the committed file as is). If you change generator logic,
diff the output (row counts, `case_type` breakdown) before committing --
see `BUILD_LOG.md` for a generator bug this exact check caught in v1.

## Status

v0.1 skeleton: real (generated, not placeholder) data, package structure
works end-to-end (`pip install -e .` -> `load_roster()` etc. -> tests
pass), schema is proposed and expected to change. See the report this was
delivered with for open decisions.
