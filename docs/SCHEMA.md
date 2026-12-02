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
catch. A small "legit admin" cohort (6 people, `case_type` `clean`) also
holds `platform-admins` membership but *does* occasionally use it --
included so "zero elevated-action usage" isn't a free tell for telling
shadow cases apart from sanctioned broad access.

**What the legit cohort holds in `aws_iam_policies` (2026-12-02).** The
earlier text here, and the earlier data, gave every cohort member only
their role's admin-adjacent policy (`IAMAdminScopedPolicy` or
`SecurityToolingPolicy`) next to the group grant. That description is
stale for 5 of the 6. `apply_legit_admin_narrow_grant` (`roster.py`)
now replaces that policy with a single non-admin narrow policy:

| Role | `aws_iam_policies` now |
|---|---|
| IAM Administrator | `ITSupportIAMReadOnly` |
| Security Manager | `ComplianceAuditReadOnly` |
| Chief Information Security Officer | `ComplianceAuditReadOnly` |

At the default seed that is EMP0431, EMP0433, EMP0434, EMP0435 and
EMP0495. EMP0430 is held back on purpose: it is the bridge alias of the
`multicloud-identity-governance` admin user and `identity_bridge.json`
references it, so it keeps `IAMAdminScopedPolicy`. Invariants: all six
still hold `platform-admins` as their only group and stay `clean`, so
the count of clean holders of `platform-admins` stays exactly 6; the step draws
no random numbers and adds no seed offset; role, status, every other
roster column, every label, `identity_map.csv`, the AWS activity and
every GCP file are unchanged; no converted employee appears in
`identity_bridge.json` (enforced in `tests/test_legit_admin_cohort.py`).

Purpose: a converted employee holds an admin-level grant plus one narrow
grant, which gives a shadowed-permission detector something to judge on
a sanctioned admin. Predictions, not measurements: a false-positive rate
of 2 of 5 for the converted AWS legit cohort and shadowed-type precision
of 18 of 20 are expected. These stay predictions until `ciem-engine`
measures them against the new data.

**Reproducibility note.** Every file except `gcp_activity.parquet`
regenerates identically for the same seed. The statement that
generation is deterministic given the same seed is stale for
`gcp_activity.parquet` only: its content depends on Python's string hash
ordering, so it can vary between regenerations unless
`PYTHONHASHSEED` is fixed. The committed file is kept as is; see the
known-issue entry in `BUILD_LOG.md`.

## Case type reference (from `ground_truth.csv`, v1 counts)

| `case_type` | count | what it tests |
|---|---|---|
| `clean` | 420 | baseline (includes the 6-person legit admin cohort; 5 of the 6 also hold one narrow non-admin policy, see the activity section above) |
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

## GCP-side files

Added in a later session, deliberately different in kind from the AWS
side: AWS's narrow policy names (`EngineeringS3ReadWrite`, etc.) are
entirely fictional, with no real IAM statement content behind them
anywhere. GCP predefined roles are real, public, Google-documented
objects, so this fixture uses genuine role names (`roles/storage.
objectViewer`, `roles/resourcemanager.organizationAdmin`, etc.) with real
included permissions -- see `generation/gcp_roles.py`'s docstring for
exactly which entries were live-fetched from Google's docs this session
versus compiled from GCP's stable permission-naming convention.
`roles/owner`/`roles/editor` (GCP's real basic/primitive roles) are
represented with a wildcard token (`actions=("*",)`), the same convention
ciem-engine already uses for AWS's `AdministratorAccess` -- their real
permission lists are thousands of entries each, so enumerating them would
be pointless.

Four new files, following the existing "separate table, not one wide
roster row" precedent `identity_map.csv` already set:

### `gcp_iam_bindings.csv` (219 rows in v1)

| Column | Type | Notes |
|---|---|---|
| `binding_id` | string | |
| `principal_type` | enum | `user` (FK to `roster.employee_id`) \| `service_account` (FK to `gcp_service_accounts.sa_id`) |
| `principal_ref` | string | the employee_id or sa_id |
| `role` | string | a real GCP predefined role name, see `generation/gcp_roles.py` |
| `hierarchy_level` | enum | `organization` \| `folder` \| `project` |
| `hierarchy_id` | string | which org/folder/project node -- see `generation/gcp_hierarchy.py` for the static org tree this fixture uses |

Real GCP IAM inherits permissions down the resource hierarchy (org ->
folder -> project -> resource) -- a binding at a broader level
unconditionally covers everything a narrower binding on the same
principal grants. That's what makes a narrow project-level binding
shadowable by a broader folder/org-level one, the GCP-native analog of
the AWS side's group-shadowing case.

### `gcp_service_accounts.csv` (20 rows -- 12 original + 8 `orphaned_service_account` instances)

| Column | Type | Notes |
|---|---|---|
| `sa_id` | string | real GCP service-account email format, `sa-<name>@<project_id>.iam.gserviceaccount.com` |
| `display_name` | string | |
| `project_id` | string | FK to a `generation/gcp_hierarchy.py` project |
| `purpose` | string | short description of what the SA is for |
| `status` | enum | `active` \| `disabled` |
| `created_date` | date | |
| `key_created_date` | date, nullable | null = uses workload identity federation (secure, not a finding) **or** the SA is an `orphaned_service_account` instance (never had a reason to get a key -- see below); both are keyless for different real reasons |
| `key_last_used_date` | date, nullable | null while `key_created_date` is set = a live key nobody has used (see `unused_service_account_key` below) |

**`key_created_date` being null is not on its own a reliable signal for which case type applies** -- both `clean` (workload-identity federation) and `orphaned_service_account` SAs are keyless. The real, defining signal for `orphaned_service_account` is in `gcp_iam_bindings.csv` (below), not this file.

### `gcp_activity.parquet` (677 rows in v1)

Deliberately scoped to **Admin-Activity-equivalent events only**, not a
full data-plane log -- real GCP doesn't audit-log data-plane reads
(object GETs, etc.) by default either, so a full CloudTrail-style GCP log
would be modeling something most real GCP orgs don't even have turned
on. Same 180-day window as `activity.parquet`.

| Column | Type | Notes |
|---|---|---|
| `event_id` | string | |
| `principal_ref` | string | employee_id or sa_id |
| `principal_type` | enum | `user` \| `service_account` |
| `event_time` | string (ISO 8601, UTC) | |
| `method_name` | string | real Cloud Audit Log `protoPayload.methodName`-style string for humans (e.g. `google.iam.admin.v1.SetIamPolicy`), or a real GCP permission string for service accounts (their bound role's actual usage) |
| `resource_type` | string | `iam_policy` \| `project` |
| `resource_id` | string | the hierarchy_id or sa_id this event relates to |

Two different populations for two different reasons: humans only ever
emit genuine Admin-Activity IAM methods (the GCP analog of
`activity.parquet`'s admin-tell actions); service accounts emit routine
usage of their bound role's real permission, because "was this key ever
used" is a usage question, not an IAM-admin-action one.

### `gcp_ground_truth.csv` (207 rows -- covers only GCP-eligible principals, not every roster employee)

| Column | Type | Notes |
|---|---|---|
| `principal_ref` | string | employee_id or sa_id |
| `principal_type` | enum | `user` \| `service_account` |
| `case_type` | enum | `clean` \| `gcp_shadowed_binding` \| `unused_service_account_key` \| `orphaned_service_account` |
| `notes` | string | |

Same "answer key, not an input feature" rule as `ground_truth.csv` --
`load_gcp_ground_truth()`'s docstring says the same thing.

### GCP case type reference (v1 counts)

| `case_type` | count | what it tests |
|---|---|---|
| `clean` | 179 | baseline (includes a 5-person "legit broad access" sub-cohort holding a folder/org-level broad role, same non-negotiable as the AWS side's legit-admin cohort -- see `generation/gcp_roster.py`) |
| `gcp_shadowed_binding` | 15 | resource-hierarchy-aware effective-permission computation (a narrow project-level binding shadowed by a broader folder/org-level one), not reading the project-level binding alone |
| `unused_service_account_key` | 5 | NHI key-hygiene: a live key that exists but is never exercised in the activity window |
| `orphaned_service_account` | 8 | NHI governance: a service account that exists with **zero live IAM bindings at all** -- a real leftover/decommissioned/never-granted account, not a usage question |

### `orphaned_service_account` -- what it represents, and how it's detected

Represents a real-world shape `unused_service_account_key` doesn't
model: an SA that was never granted access in the first place (or had
its one binding revoked and was never deleted), as opposed to a bound,
live key nobody happens to exercise. Genuinely distinct problem, not a
variant -- an `unused_service_account_key` SA has real, exercisable
access sitting unused; an `orphaned_service_account` SA has no access
to exercise at all.

**The detection signal is structural, in `gcp_iam_bindings.csv`, not in
`gcp_service_accounts.csv`**: an `orphaned_service_account` SA has **zero
rows** with `principal_ref` equal to its `sa_id` in
`gcp_iam_bindings.csv`. That is the one and only condition that defines
this case type -- checking it requires `gcp_iam_bindings.csv`, not
`gcp_service_accounts.csv` alone. These SAs are also planted keyless
(`key_created_date` null, same as the workload-identity `clean` SAs) --
deliberately, so they can never be mistaken for an
`unused_service_account_key` candidate even at the raw-data level, not
just in the ground-truth label (a real key-usage check would never even
consider a keyless SA in the first place).

**Deliberately bindings-based only, not a stale-mapping variant.** The
AWS side's `stale_identity_map` case needs `identity_map.csv` -- a real
reconciliation table recording what a mapping *used* to say versus what
it says now. GCP has no equivalent table linking a service account to
an owner or a last-verified record; inventing one from scratch just to
build a parallel "stale GCP mapping" case wouldn't be grounded in
anything this fixture already has, the same reasoning that kept
`naming_drift`/`orphaned_no_okta`/`unmapped_live_user` off the GCP side
below. Scoped to the version that's actually buildable against real,
existing data: bindings, not a mapping table that doesn't exist.

**This is why `identity-fixtures`' real identity bridge
(`identity_bridge.json`) originally had to alias MIG's real `orphan-svc`
to an *approximate* `unused_service_account_key` match** -- no planted
case modeled `orphan-svc`'s real shape until this case type existed.
Revisited in a later session once `orphaned_service_account` existed:
re-pointed to a real `orphaned_service_account` instance
(`sa-poc-ml-pipeline`) as the better available proxy, but **match_quality
stayed `approximate`, not `exact`** -- reading MIG's actual
`identity_map.py`/`diff.py` directly showed `orphan-svc`'s real,
*only* detection mechanism is "GCP identity present, no live Okta/IdP
link" (`is_orphaned()`'s own docstring), an identity-reconciliation gap
structurally identical to the AWS side's `orphaned_no_okta` -- not an
IAM-binding check at all. `orphaned_service_account`'s zero-bindings
condition is a better conceptual analogy than a stale key ("never
governed" reads closer to "never linked" than "governed once, then
neglected" does), but it is still a different real mechanism from
`orphan-svc`'s actual condition, which identity-fixtures has no GCP
case type for at all (that would be the GCP analog of `orphaned_no_okta`,
deliberately not built for the same reason stated above -- GCP has no
separate "GCP username" to drift from). See `identity_bridge.json`'s
`BRIDGE005` row and `BUILD_LOG.md` for the full investigation.

**Status: closed, permanent by design -- not pending, not an open
gap.** `BRIDGE005`'s `match_quality: approximate` has now been
investigated twice (once when the bridge was first built, with no
matching GCP case type at all; again after `orphaned_service_account`
was added specifically to check whether it closed the gap) and reached
the same conclusion both times. Two alternatives were considered and
rejected, each for a real, specific reason, not by default:

1. **Building a GCP identity-mapping table to model the Okta/IdP-link
   mechanism directly** (the true GCP analog of `orphaned_no_okta`) --
   rejected because GCP principals have no separate "GCP username" to
   drift from the way Okta/AWS usernames do; inventing a mapping table
   from scratch just to host this one case wouldn't be grounded in any
   real, existing GCP data this fixture already has (same reasoning
   that kept `naming_drift`/`orphaned_no_okta`/`unmapped_live_user` off
   the GCP side entirely -- see below).
2. **Treating `orphaned_service_account`'s zero-bindings condition as
   equivalent to `orphan-svc`'s real mechanism** -- rejected because
   they are genuinely different real conditions, confirmed by reading
   MIG's actual `identity_map.py`/`diff.py` directly: `orphan-svc`'s
   only real detection mechanism is "GCP identity present, no live
   Okta/IdP link," not an IAM-binding check. `orphaned_service_account`
   is the better available *conceptual* proxy ("never governed" reads
   closer to "never linked" than "governed once, then neglected" does),
   which is why the alias points there -- but a better proxy is still
   not the same mechanism, so `match_quality` stays `approximate`, not
   `exact`.

No future session should treat this as an open thread without new
information that changes one of these two rejected premises (e.g. MIG
or identity-fixtures gaining a real GCP identity-reconciliation table
that doesn't exist today). Re-litigating it from scratch a third time
without that would be re-deriving a conclusion already reached twice.

### GCP case types deliberately not ported from the AWS side

`naming_drift`, `stale_identity_map`, `orphaned_no_okta`, and
`unmapped_live_user` are about HR/Okta/AWS-username reconciliation
mismatches -- a different problem (identity reconciliation) than IAM
entitlement modeling, and GCP principals don't have a separate "GCP
username" to drift from the way Okta/AWS usernames do (the same Google
identity is used end-to-end). Forcing a parallel GCP drift case would
mean inventing a mismatch GCP doesn't actually have a real-world
equivalent for, so this session didn't.

This backlog gap (no case type modeling an ownerless/untracked service
account) is closed as of the `orphaned_service_account` case type
documented above -- see `BUILD_LOG.md` for both the original finding
(identity-bridge session) and the build that closed it.

## `identity_bridge.json` -- a declared alias mechanism, not a discovered identity match

Real package data at `identity_fixtures/data/identity_bridge.json`,
loaded via `load_identity_bridge()` -- same `importlib.resources`
mechanism every other loader in this package uses. **Not** at
`bridge/identity_bridge.json` (a bare repo-root directory) -- that was
this file's original, incorrectly-packaged location for one session:
readable only by accident of an editable/source-checkout install, and
silently absent from a real `pip install git+https://...` wheel
install, this package's own documented distribution mechanism. Moved
into real package data and given a real loader; see `BUILD_LOG.md` for
the correction and how it was verified (a real wheel, installed
non-editable into a fresh temp venv, with no source tree anywhere
nearby).

This file is a **declared** cross-project identity bridge, built to
unblock testing for `ciem-engine`'s and `zero-trust-mcp`'s own
correlation work, both of which independently confirmed **zero real
overlap** between MIG's real (sanitized) `config/identity_map.json`
identities and this repo's synthetic population (see those repos' own
`BUILD_LOG.md`s). Every row is a human/agent-chosen alias for testing
purposes -- **never** a claim that, say, `guest-eve` and `EMP0016` are
"the same identity" in any real-world sense. A consumer that treats
this file as a discovered match rather than a declared one is
misusing it; the file's own top-level `_description` says the same
thing.

- **`bridges`** (5 rows, one per real MIG identity): `bridge_id`,
  `mig_identity` (a real key from MIG's `identity_map.json`),
  `fixture_identity` (a real `roster.csv` `employee_id`, or `null`),
  `nhi_identity` (a real `gcp_service_accounts.csv` `sa_id`, or
  `null` -- exactly one of `fixture_identity`/`nhi_identity` is
  populated per row), `identity_class` (`human` \| `service_account` \|
  `ai_agent`), `match_quality` (`exact` \| `approximate` -- most rows
  are approximate by nature, since the two populations were never
  designed to overlap; `orphan-drift-user` is the one exact case-type
  match), and a `rationale` specific to that row (never boilerplate
  reused across rows).
- **`nhi_registry`**: extends the `principal_type` vocabulary
  documented above (`user` \| `service_account`, used by
  `gcp_iam_bindings.csv`/`gcp_activity.parquet`/`gcp_ground_truth.csv`)
  with a new `ai_agent` value -- **additive only**, this does not
  change those existing files' own `principal_type` column, which
  stays GCP-specific and untouched (an AI agent isn't a GCP principal
  and has no row in any of them). One real entry: `claude-code`,
  zero-trust-mcp's one real agent identity, referencing that project's
  real `policy/allowlist.json` by its real GitHub path --
  `source_of_truth_ref`, never a copy of the policy content itself.
