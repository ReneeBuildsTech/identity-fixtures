# Schema (proposed, v0.1 -- expect this to change)

This documents what's actually shipped in v1. None of it is final; it's
written down so the next iteration has something concrete to react to
rather than starting from a blank page.

## `roster.csv` (500 rows, one per employee)

| Column | Type | Notes |
|---|---|---|
| `employee_id` | string | `EMP0001`..`EMP0500`, stable join key |
| `full_name` | string | HR system's name of record |
| `department` | string | one of 11 departments (Engineering, Customer Support, Finance Ops, Risk & Compliance, Sales, Marketing, IT & Security, Product, Legal, HR & People, Executive) |
| `role_title` | string | |
| `manager_employee_id` | string, nullable | self-referential FK; null only for the CEO |
| `employment_status` | enum | `active` \| `terminated` \| `on_leave` |
| `hire_date` | date | |
| `term_date` | date, nullable | set only when `employment_status == terminated` |
| `okta_username` | string, nullable | null = no Okta account at all (see `orphaned_no_okta` in ground truth) |
| `okta_status` | enum, nullable | `active` \| `suspended` \| `deprovisioned` |
| `aws_iam_user` | string, nullable | null if the role has no AWS footprint (most departments don't) |
| `aws_iam_groups` | string | `;`-joined, e.g. `platform-admins` |
| `aws_iam_policies` | string | `;`-joined managed/customer policy names attached directly to the user |
| `mfa_enrolled` | bool | |

**This is the "what the org's systems currently say" view** -- it includes
the drift and shadow cases inline (a naming_drift row's `okta_username`
really is the drifted string, not the "correct" one).

## `identity_map.csv` (424 rows in v1 -- fewer than the roster on purpose)

A separate reconciliation table, modeled on MIG's `identity_map.json`.
Deliberately **not** 1:1 with the roster:

| Column | Type | Notes |
|---|---|---|
| `map_id` | string | |
| `employee_id_ref` | string | FK to `roster.employee_id` |
| `mapped_display_name` | string | independently-formatted from `roster.full_name` for `naming_drift` cases (e.g. `"Krugerrand, V."` vs roster's `"Lavinia Krugerrand"`) |
| `mapped_okta_username` | string | for `stale_identity_map` cases, deliberately does **not** match `roster.okta_username` |
| `mapped_aws_iam_user` | string | same staleness applies |
| `last_verified_date` | date | stale rows carry an old date (400-900 days back) |

Employees with `case_type` of `orphaned_no_okta` or `unmapped_live_user`
have **no row here at all** -- that absence is the point, not a bug to
backfill.

## `ground_truth.csv` (500 rows -- answer key, not an input feature)

| Column | Type | Notes |
|---|---|---|
| `employee_id` | string | |
| `case_type` | enum | `clean` \| `shadow_permission` \| `stale_identity_map` \| `orphaned_no_okta` \| `naming_drift` \| `unmapped_live_user` |
| `notes` | string | free-text explanation of the specific planted issue |

**Keep this on the evaluation side of the wall.** It exists to score a
detection engine's output or as supervised-training labels -- if a
detection pipeline reads this file to decide what to flag, it's reading
the answer key, not detecting anything. `loaders.load_ground_truth()`'s
docstring says the same thing; repeating it here since it's the single
most important rule for how this package should be used.

## `activity.parquet` (74,887 rows in v1)

CloudTrail-style event log, 180-day window (`2026-03-10` .. `2026-09-06`),
242 distinct identities with any activity (only AWS-eligible, active
employees generate events -- most departments have none, matching a real
org where most employees never touch the cloud console).

| Column | Type | Notes |
|---|---|---|
| `event_id` | string | |
| `employee_id` | string | FK to `roster.employee_id` |
| `actor_identity` | string | the `aws_iam_user` string as it appears in the event |
| `event_time` | string (ISO 8601, UTC) | |
| `event_name` | string | CloudTrail-style API action, e.g. `GetObject`, `AssumeRole` |
| `event_source` | string | e.g. `s3.amazonaws.com` |
| `permission_used` | string | IAM action form, e.g. `s3:GetObject` |
| `aws_region` | string | |
| `source_ip` | string | synthetic, RFC1918-shaped |
| `success` | bool | ~3% failure rate |
| `error_code` | string, nullable | `AccessDenied` on failure, else null |

**Periodicity is real, not decorative.** Each role has a profile of
permissions tagged `daily` / `weekly` / `monthly` / `rare`, with
weekday/weekend bias and a month-end volume spike for Finance Ops and
Risk & Compliance roles (days 1 and 26-31). `shadow_permission` identities
draw from the *same* profile as a normal peer in their role and never emit
an admin-tell action (`CreateRole`, `AttachRolePolicy`, `PutUserPolicy`,
`DeleteRole`, `CreateUser`, `TerminateInstances`) -- their broad group
grant is real but *never exercised*, which is what makes it a genuine
effective-permissions problem rather than something a log-watcher would
catch. A small "legit admin" cohort (6 people) also holds
`platform-admins` membership but *does* occasionally use it --
included so "zero elevated-action usage" isn't a free tell for telling
shadow cases apart from sanctioned broad access.

## Case type reference (from `ground_truth.csv`, v1 counts)

| `case_type` | count | what it tests |
|---|---|---|
| `clean` | 420 | baseline |
| `naming_drift` | 20 | fuzzy/deterministic identity reconciliation across HR/Okta/AWS/map |
| `shadow_permission` | 18 | effective-permission computation (policy UNION group), not policy-reading alone |
| `stale_identity_map` | 16 | map entries that don't match live state |
| `orphaned_no_okta` | 14 | live AWS identity, no IdP link |
| `unmapped_live_user` | 12 | live identity absent from the map entirely (distinct from stale) |

## Known v1 simplifications (candidates for v2, not fixed now)

- No Okta-native events (sign-ins, MFA challenges) -- activity is AWS/CloudTrail-flavored only.
- No multi-department AWS access modeling (e.g. a Finance Analyst who also touches a shared Engineering bucket) -- each role's activity profile is single-department.
- `identity_map.csv`'s staleness is binary (current or stale-since-N-days) rather than a real edit history.
- Activity volume (~75k events / 242 active identities) is real, not toy, but could be scaled up further if a specific downstream model needs more density.
