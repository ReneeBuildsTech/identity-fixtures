# Spec: measurable legit-admin cohort (AWS)

Status: draft for implementation, 2026-12-02
Scope: identity-fixtures generator change, AWS only
Decided: route A (change the fixtures), AWS first, 5 of the 6 legit admins converted, shape "replace"
Deferred to v2: route B (engine scope for admin-level holders with no narrow grant), planned and scoped on the results this change measures, and the GCP side (both clouds), which needs an engine classification decision as well as a fixtures change

## Purpose

ciem-engine's eval is meant to report shadowed-type precision and the false-positive rate of each legit cohort. On the AWS side neither is measurable today. The legit AWS cohort (the 6 clean holders of platform-admins) is built to stay out of the detector: each holds AdministratorAccess through the group, and the one role policy each also carries (IAMAdminScopedPolicy or SecurityToolingPolicy) is classed by the engine as admin-level by name. The shadowed detector emits findings only for an identity that holds an admin-level grant and at least one narrow grant, so the cohort cannot produce a finding. Its false-positive rate is 0 of 6 by construction rather than by measurement, and shadowed precision has no clean identity that could lower it.

This change gives most of the cohort a narrow grant, so the detector has something to judge and the eval can measure the outcome.

## Current state (before the change)

- Generator order in build_roster (roster.py): generate_employees, apply_shadow_permission_cases, apply_legit_admin_cohort, apply_drift_cases.
- Legit AWS cohort: EMP0430, EMP0431, EMP0433 (IAM Administrator), EMP0434, EMP0435 (Security Manager), EMP0495 (Chief Information Security Officer). All are labelled clean in ground_truth.csv and hold platform-admins as their only group.
- The eval derives the cohort as the clean holders of platform-admins and expects exactly 6.
- build_activity draws from one shared random generator across all employees in order. It does not read aws_iam_policies.

## Change (shape "replace")

Add one deterministic step after apply_legit_admin_cohort in build_roster. It draws no random numbers and adds no seed offset, so no other generator step sees a different sequence.

For each employee that apply_legit_admin_cohort selected, except the held-back employee below, replace the role's narrow policy list with a single non-admin narrow policy:

| Role | Policy before | Policy after |
|---|---|---|
| IAM Administrator | IAMAdminScopedPolicy | ITSupportIAMReadOnly |
| Security Manager | SecurityToolingPolicy | ComplianceAuditReadOnly |
| Chief Information Security Officer | SecurityToolingPolicy | ComplianceAuditReadOnly |

Both replacement policies already exist in the generator's policy catalogue. Confirm at implementation that neither name is in the engine's admin-adjacent list.

Converted at the current seed (5): EMP0431, EMP0433, EMP0434, EMP0435, EMP0495.

Unchanged: the group list (platform-admins stays, so the cohort stays 6), role, status, case_type (clean), every other roster column, every label, identity_map.csv and all GCP files.

Held back: EMP0430. It is the bridge alias of MIG's admin user and identity_bridge.json mentions it four times, so the cross-repo story depends on it staying as it is. A test enforces the invariant that no converted employee appears in identity_bridge.json.

## Expected effect (prediction, not yet measured)

Each converted employee holds an admin-level grant plus one narrow grant, so the detector emits a finding for each. The earlier simulation probe in ciem-engine's README (legit-admin cohort) shows EMP0435 and EMP0495 simulating safe and the others would_break. That predicts:

- AWS legit-cohort false-positive rate: 2 of 5 evaluated
- Shadowed-type precision: 18 of 20 (18 planted cases, 2 clean positives)

These come from the probe. The positive rule for the shadowed type has not been re-read for this spec, so the measured values replace them once the eval runs against the new pin.

## Acceptance checks

Run before the change to set the baseline, then after:

1. Regenerate with the unchanged generator and diff against the committed data. This confirms determinism and settles how the parquet files are compared (as data frames, not bytes).
2. roster.csv differs from baseline in exactly 5 rows, and only in the aws_iam_policies column.
3. ground_truth.csv, identity_map.csv and every GCP file are identical to baseline.
4. activity.parquet is equal to baseline as a data frame, all rows and all columns, so no other employee's events moved.
5. The cohort derivation (clean holders of platform-admins) still returns 6.
6. The existing test suite is green. Tests that name ids or assert counts are updated deliberately, not loosened.

New tests: the converted set equals the cohort minus the held-back employee; each converted row holds platform-admins plus exactly one mapped narrow policy; no converted id appears in identity_bridge.json; two builds with the same seed are equal.

Docs change in the same commit: BUILD_LOG.md, docs/SCHEMA.md (the legit-cohort descriptions) and README.md.

## Downstream effects in ciem-engine (separate commit, after the new pin is pushed)

- The README probe table and the statements that these quantities are not measurable are superseded for AWS.
- Tests that name these ids or assert counts change: test_effective_permissions, test_scoring, test_simulation, test_eval_score and test_eval_harness.
- ARCHITECTURE prose that states the legit-cohort sizes and the shadowed scoring is brought up to date.
- The pin moves to the final identity-fixtures commit.

## Not in this change (v2)

- Route B: bring admin-level holders with no narrow grant into engine scope. It is planned for v2 and scoped on the results measured from this change, not committed in advance. It does not add measurability of the AWS cohort rates, because this change does that. What it adds is coverage of the 13 other admin-level holders besides the legit cohort, which is the more realistic case.
- GCP: a separate piece of work, not a repeat of this change. The 5 legit-broad principals hold roles/iam.securityAdmin, which the engine does not class as admin-level. Making that side measurable needs an engine classification decision as well as a fixtures change (what they hold, plus regenerated GCP activity), and that decision belongs with the scope questions route B raises.
- Bundling: GCP and route B both touch engine scope, so they are intended to ship under one pin bump and one docs round.
- Until v2, the ciem-engine README states that AWS is measured and that GCP and route B are dated future work.

## Addendum (2026-12-02): GCP activity check under a fixed hash seed

`gcp_activity.parquet` varies between regenerations because the GCP
activity path depends on Python hash ordering (`gcp_activity.py:61`), so
the acceptance checks above cannot compare it to the committed file. The
GCP activity check is run under a fixed `PYTHONHASHSEED` against the same
code before and after the change, which shows the conversion moves no GCP
events. The committed `gcp_activity.parquet` stays as is. All other files
are still compared byte-for-byte (AWS activity as a data frame equal to
the baseline).

## Addendum (2026-12-05): measured results

The change in this spec is implemented (`BUILD_LOG.md`, 2026-12-02). The
status "draft for implementation" and the heading "Expected effect
(prediction, not yet measured)" are superseded; the text above is left as
written. ciem-engine measured the change on 2026-12-04:

- AWS legit-cohort false-positive rate: 2 of 5 evaluated (EMP0435,
  EMP0495; EMP0430 has no record)
- Shadowed-type precision: 18 of 20; recall: 18 of 18

The false-positive and precision figures match the predictions. GCP and
route B remain as described under "Not in this change (v2)".
