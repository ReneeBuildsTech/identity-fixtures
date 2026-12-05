# Build Log -- identity-fixtures

## Doc Refresh: Measured Results, Status and Name Scrub (2026-12-05)

Documentation and metadata only: no generator, data-row or test change.

- `README.md`, `docs/SCHEMA.md` and a new spec addendum record the AWS
  results ciem-engine measured on 2026-12-04: legit-cohort false positives
  2 of 5 evaluated (EMP0435, EMP0495), shadowed-type precision 18 of 20,
  recall 18 of 18. Text calling these predictions is superseded; the
  2026-12-02 entry below stays as written.
- The "v0.1 skeleton" status and the "proposed" schema title are superseded.
- README wording pass; the planted-case list now includes orphaned service
  accounts.
- `identity_bridge.json`: one sentence added to `_description` on what
  "real" means. Rationales unchanged. Re-checked against the data: 6 clean
  holders of `platform-admins`, 8 `orphaned_service_account` rows, none
  with a binding.
- The owner's given name is removed from `README.md`, `CLAUDE.md`,
  `pyproject.toml` and three lines of dated entries below.
- Tests: 54 passed with the `multicloud-identity-governance` sibling present.

## Legit AWS Admins Get a Narrow Grant (2026-12-02)

Implements `docs/SPEC-legit-admin-measurability.md` (shape "replace"):
5 of the 6 legit AWS admins now hold `platform-admins` plus exactly one
non-admin narrow policy, so the legit cohort is measurable by a
shadowed-permission detector instead of being excluded by construction.

**What changed.** `roster.py`: `apply_legit_admin_cohort` now returns
`(employees, legit_targets)` so the selected set is exposed without a
second random draw; new `apply_legit_admin_narrow_grant` runs right after
it in `build_roster`, drawing no random numbers and adding no seed
offset. Mapping: IAM Administrator -> `ITSupportIAMReadOnly`; Security
Manager and Chief Information Security Officer ->
`ComplianceAuditReadOnly`. `BRIDGE_PINNED_EMPLOYEE_ID` (EMP0430) is held
back because `identity_bridge.json` references it (4 mentions). A selected
employee whose role has no mapping (VP Engineering is selectable but not
in the current cohort) is left unchanged.

**Converted at the default seed:** EMP0431, EMP0433 (`IAMAdminScopedPolicy`
-> `ITSupportIAMReadOnly`), EMP0434, EMP0435, EMP0495
(`SecurityToolingPolicy` -> `ComplianceAuditReadOnly`).

**Pre-checks.** Both replacement policies already exist in
`NARROW_POLICIES_BY_ROLE`. Neither is in ciem-engine's
`ADMIN_ADJACENT_POLICY_NAMES`, so neither becomes a wildcard grant in
`_direct_policy_grant`. Activity generation reads `aws_iam_groups` and
`case_type` but never `aws_iam_policies`.

**Verified after regenerating (under `PYTHONHASHSEED=0`).**
- `roster.csv` differs from the baseline in exactly 5 rows, only in
  `aws_iam_policies`.
- `identity_map.csv`, `ground_truth.csv`, `activity.parquet` (byte-identical)
  and all three GCP CSVs are unchanged.
- `gcp_activity.parquet` from the changed code is byte-identical to the
  unchanged-code run under the same hash seed, so the conversion moves no
  GCP events. The committed `gcp_activity.parquet` was not regenerated into
  the commit.
- Clean holders of `platform-admins`: still exactly 6; EMP0430 unchanged.
- New `tests/test_legit_admin_cohort.py` (9 tests): converted set equals
  the cohort minus the held-back id; each converted row is
  `platform-admins` plus one mapped policy; no converted id in
  `identity_bridge.json`; two same-seed builds equal (roster, identity_map
  rows and AWS activity only, never GCP activity); plus cohort size, the
  held-back row, committed-roster agreement and ground-truth labels. No
  existing test needed changing. Suite: 54 passed.

**Predictions, not measurements.** A converted employee holds an
admin-level grant plus one narrow grant, so a detector should emit a
finding for each. From ciem-engine's earlier simulation probe: AWS
legit-cohort false-positive rate 2 of 5 evaluated, shadowed-type
precision 18 of 20. These stay predictions until ciem-engine measures
them against the new pin.

**Known issue (not fixed here, planned with the GCP work in v2):**
`gcp_activity.parquet` is not reproducible across regenerations. The
GCP activity path depends on Python hash ordering:
`build_gcp_activity_for_humans` iterates a `set` of employee ids
(`gcp_activity.py:61`, `for employee_id in legit_broad_employee_ids`)
while drawing from one shared random generator, so the draw order, and
which employee gets which events, changes with `PYTHONHASHSEED`. In a
default regeneration 5 of 677 rows differed in `principal_ref` (all other
columns equal); two runs under `PYTHONHASHSEED=0` are byte-identical to
each other. The committed file is kept as is. The statement that
generation is deterministic given the same seed is stale for
`gcp_activity.parquet` only (see `README.md`, `docs/SCHEMA.md` and
`scripts/regenerate_data.py`).

## BRIDGE005 Closed as a Permanent Limitation, Not an Open Gap (2026-09-17)

Documentation-only closing entry. `orphan-svc`'s `match_quality:
approximate` alias has now been investigated twice -- see "GCP
`orphaned_service_account` Case Type" and "BRIDGE005 Revisit" below,
both same-day sessions -- and reached the same conclusion both times.
This entry exists because neither prior investigation ever stated
plainly that the question is closed, which left it reading like an
open thread inviting a third revisit. It isn't one.

**Both times, the same two alternatives were considered and rejected,
for real reasons, not by default:**

1. Build a real GCP identity-mapping table so a direct Okta/IdP-link
   check (the true GCP analog of `orphaned_no_okta`) could be modeled
   -- rejected both times because GCP principals have no separate "GCP
   username" to drift from, and inventing a mapping table from scratch
   to host one case wouldn't be grounded in any real GCP data this
   fixture already has.
2. Treat `orphaned_service_account`'s zero-live-bindings condition as
   the same mechanism as `orphan-svc`'s real condition -- rejected on
   the second investigation specifically, after reading MIG's actual
   `identity_map.py`/`diff.py` directly: `orphan-svc`'s only real
   detection mechanism is "no live Okta/IdP link," not an IAM-binding
   check. `orphaned_service_account` stays the alias target as the
   better available *conceptual* proxy, but `match_quality` stays
   `approximate` because it is not the same mechanism.

**This is now permanent by design, not pending.** No future session
should re-open this as a gap without new information that changes one
of the two rejected premises above (concretely: MIG or
identity-fixtures gaining a real GCP identity-reconciliation table
that doesn't exist today). See `docs/SCHEMA.md`'s matching closing note
next to the `orphaned_service_account` documentation for the same
statement in the schema reference itself.

## BRIDGE005 Revisit -- orphan-svc's Alias, Now Against `orphaned_service_account` (2026-09-17)

Follow-up to the `orphaned_service_account` case type just built:
revisits `BRIDGE005` (MIG's real `orphan-svc`) now that a
better-fitting GCP case type exists. Re-pointed the alias, but did
**not** upgrade `match_quality` to `exact` -- real investigation found
the task's own working assumption (that `orphan-svc`'s real condition
*is* "zero live IAM bindings") doesn't hold up against MIG's actual
detection code, which matters more than what the case type's name
suggests.

### Investigated before changing anything

- Read `BRIDGE005`'s current row and all 8 new `orphaned_service_account`
  SAs' real fields/backstories directly (not from any prior session's
  summary) -- confirmed exact current state before touching anything.
- **Re-confirmed MIG's real `orphan-svc` entry in `config/identity_map.json`
  fresh** -- unchanged: `gcp_identity` set, `okta_username`/`aws_iam_user`
  both null.
- **Read MIG's actual detection code directly, rather than trust the
  word "orphan" or this task's own framing** -- and found the real
  mechanism is *not* about IAM bindings at all:
  `scripts/identity_map.py`'s `is_orphaned()` docstring states plainly:
  "Returns True if this identity has an AWS or GCP presence but no live
  Okta presence -- the core ORPHANED_ACCOUNT condition." `scripts/diff.py`'s
  `run_diff()` confirms `orphan-svc` is flagged via exactly this check.
  This is an identity-reconciliation gap (cloud presence, no live
  Okta/IdP link) -- structurally identical to the AWS side's
  `orphaned_no_okta`, not a permissions/bindings check.
- Found a second, directly relevant real data point while reading
  `scripts/diff.py`: MIG's own team explicitly built a *separate* check,
  `check_ungoverned_service_accounts()`/`UNGOVERNED_SERVICE_ACCOUNT`
  (applied to a different real identity, `<identity-name>`), and its
  own docstring records an explicit decision *not* to reuse
  `is_orphaned()` for service accounts: "that check's no-Okta-presence-
  equals-risk model doesn't generalize to service accounts, which have
  no Okta presence by design, not as an anomaly." MIG's own team
  already investigated and rejected the exact conflation this task's
  framing risked making.

### The honest conclusion: better proxy, still approximate

`orphan-svc`'s real, only detection mechanism is "no Okta/IdP link" --
identity-fixtures has no GCP case type for that (the GCP analog of
`orphaned_no_okta`), deliberately not built, for the same reason
`naming_drift`/`orphaned_no_okta`/`unmapped_live_user` were never
ported to the GCP side (no separate "GCP username" to drift from).
Neither `unused_service_account_key` (the original alias) nor the new
`orphaned_service_account` is an exact mechanism match. **Re-pointed
anyway, because `orphaned_service_account` is judged the better of the
two available approximate options**: "never granted a real binding" is
a closer conceptual analogy to `orphan-svc`'s own "zero human/IdP
linkage of any kind" character than "granted a real key once, now
idle" is -- "never governed" reads closer to "never linked" than
"governed once, then neglected" does. `match_quality` stays
`approximate`, not `exact`, because the honest investigation doesn't
support `exact` -- not defaulted to it just because a same-category
case type now exists, per explicit instruction.

### Which of the 8, and why

`sa-poc-ml-pipeline` -- the specific differentiator is its own purpose
text: "Created for a machine-learning proof of concept that was
shelved before launch; never granted a role." `orphan-svc` was itself
deliberately planted as a lab/test artifact for reconciliation testing
(`ADR-005`: "synthetic service accounts for reconciliation testing"),
not an organically-abandoned production resource -- the closest real
parallel among the 8 is another SA created for an explicit
test/proof-of-concept purpose that never reached real governance, not
one that had real production governance and later lost it (which is
what `sa-decommissioned-etl`/`sa-test-automation-old`/`sa-old-migration-runner`
represent instead -- a real binding, later revoked).

### Updated

- `identity_bridge.json`'s `BRIDGE005`: `fixture_identity` changed from
  `sa-finance-adhoc-export@...` to `sa-poc-ml-pipeline@...`; `rationale`
  rewritten in full to reflect the real investigation above, not
  reusing the old text. `identity_class` and `match_quality`
  untouched -- confirmed via `git diff`, exactly the two fields
  changed, nothing else, no other bridge row touched.
- `docs/SCHEMA.md`: the note pointing at the old alias updated to
  describe this revisit and its real conclusion; also caught and fixed
  a stale `bridge/identity_bridge.json` path reference left over from
  before the packaging-location fix.

### Real test results

`python -m pytest tests/ -q` -> **45 passed**, zero regressions. The
referential-integrity check (widened in the packaging-fix session to
accept a real `sa_id` under `fixture_identity`, not just an
`employee_id`) confirms the new alias resolves correctly against real
`gcp_service_accounts.csv` data with no further changes needed.

### Not touched

The 8 new SA fixtures themselves; any other bridge row;
`gcp_service_accounts.csv`/`gcp_iam_bindings.csv`/`gcp_ground_truth.csv`.

## GCP `orphaned_service_account` Case Type (2026-09-17)

Closes a real backlog gap the identity-bridge session found and
documented: no GCP case type modeled an ownerless/untracked service
account, which is why MIG's real `orphan-svc` had to alias to an
*approximate* `unused_service_account_key` match instead of an exact
one -- no planted case matched its real shape (a bare service-account
identity with zero human/IdP linkage of any kind).

### Investigated before building anything

- Read `gcp_service_accounts.csv`, `gcp_iam_bindings.csv`, and
  `gcp_ground_truth.csv` directly: confirmed the exact current schema
  (`sa_id, display_name, project_id, purpose, status, created_date,
  key_created_date, key_last_used_date`; `binding_id, principal_type,
  principal_ref, role, hierarchy_level, hierarchy_id`; `principal_ref,
  principal_type, case_type, notes`) before adding anything.
- Confirmed the existing two case types' real scale directly from the
  data rather than from docs prose: 15 `gcp_shadowed_binding`
  (`user`-only), 5 `unused_service_account_key` (`service_account`-only)
  -- sized this new case type comparably (8), not a single lonely
  example.
- **Confirmed, not assumed, that none of the 12 existing SAs already
  have zero bindings**: joined `gcp_service_accounts.csv` against
  `gcp_iam_bindings.csv` directly -- all 12 have at least one real
  binding today. Nothing needed reclassifying, and no separate
  "existing SA already orphaned" finding needed surfacing.
- Read `generation/gcp_roster.py` and `generation/gcp_activity.py`
  fully before writing anything, to match established generation
  convention rather than build ad hoc. Found a real, necessary
  consequence of the design during this read: `gcp_activity.py`'s
  `_service_account_role()` does `next(b.role for b in sa_bindings if
  b.principal_ref == sa_id)` -- a bare `next()` with no default,
  meaning it would raise `StopIteration` for any SA with zero bindings
  that wasn't already excluded from the activity-generation loop. This
  wasn't in the original task framing; found by reading the real
  generator code, not assumed safe.

### Design decision: bindings-based only, no mapping-table variant

GCP has no `identity_map.csv`-equivalent linking a service account to
an owner or a last-verified record -- the AWS side's
`stale_identity_map` case needs exactly that kind of real
reconciliation table to model staleness against. Inventing one from
scratch here, just to build a parallel "stale GCP mapping" case, would
not be grounded in anything this fixture already has -- the same
reasoning that already kept `naming_drift`/`orphaned_no_okta`/
`unmapped_live_user` off the GCP side. Scoped `orphaned_service_account`
to the version actually buildable against real, existing data: zero
rows in `gcp_iam_bindings.csv` for that SA, nothing else.

### Built

- 8 new service-account definitions in `generation/gcp_roster.py`'s
  `SERVICE_ACCOUNT_DEFS` (additive -- none of the original 12 touched
  or reclassified), each with a real, distinct backstory explaining why
  it has no binding (revoked after cutover, never granted, superseded,
  cancelled before go-live), not boilerplate repeated across rows.
- `ORPHANED_SA_NAMES`, mirroring the existing `UNUSED_KEY_SA_NAMES`/
  `KEYLESS_SA_NAMES` set-membership pattern. `build_gcp_service_accounts()`
  gained a new branch: `case_type = "orphaned_service_account"`, keyless
  (`key_created_date`/`key_last_used_date` both null -- deliberately,
  so these can never be mistaken for `unused_service_account_key`
  candidates even at the raw-data level, not just the ground-truth
  label), and the one deliberate skip of this function's normal
  "every SA gets a project-level binding" behavior -- no
  `bindings.append()` call for these.
- `generation/gcp_activity.py`: extended the existing
  `if sa.case_type == "unused_service_account_key": continue` skip to
  also skip `"orphaned_service_account"` -- fixes the real
  `StopIteration` risk found during investigation. Zero live bindings
  means zero real permission to exercise, so there's no role to look
  up and nothing real to generate activity for.
- Regenerated all packaged data via `scripts/regenerate_data.py`
  (same seed). **Diffed every AWS-side file against its pre-regeneration
  copy and confirmed byte-identical** (`roster.csv`, `identity_map.csv`,
  `ground_truth.csv`) -- the GCP generators use independent
  `random.Random(seed+N)` streams, so this change couldn't have shifted
  AWS-side output, confirmed rather than assumed. `gcp_iam_bindings.csv`
  is also byte-identical to before (219 rows, unchanged) -- empirical
  confirmation the 8 new SAs contribute exactly zero binding rows, not
  just a claim from reading the code. `gcp_service_accounts.csv` and
  `gcp_ground_truth.csv` diffs are purely additive (8 new rows appended
  each, nothing else changed).
- `docs/SCHEMA.md`: documents the new case type -- what it represents,
  the exact detection condition (zero rows in `gcp_iam_bindings.csv`,
  not anything in `gcp_service_accounts.csv` alone), why it's
  bindings-based only, and the connection back to `orphan-svc`'s
  approximate bridge alias. Row counts updated (20 SAs, 207 GCP ground
  truth rows). The prior "known gap, backlog" note is replaced with a
  pointer to this section now that it's closed.
- `identity_fixtures.load_gcp_ground_truth()`/`load_gcp_service_accounts()`
  already expose the new rows with no code changes needed -- they load
  the whole CSV, so the new case type and SAs are visible through the
  existing public API automatically.

### Tests

`tests/test_gcp_data_integrity.py`: `EXPECTED_GCP_CASE_TYPES` extended;
`test_keyless_service_accounts_are_distinct_from_unused_key_accounts`
updated (keyless SAs now split into two real, distinct populations --
`clean` workload-identity and `orphaned_service_account` -- both
correctly kept apart from `unused_service_account_key`, not just one).
New: confirms none of the 12 pre-existing SAs were reclassified (and
the reverse -- their own case_types are exactly `{clean,
unused_service_account_key}`, unchanged); count is in the same 5-15
range as the existing case types; every `orphaned_service_account`
identity has zero real bindings; the detection condition (zero
bindings) matches the ground-truth label exactly, not a superset or
subset.

**Non-overlap, checked against the real underlying conditions, not
just `gcp_ground_truth.csv`'s own one-row-per-principal structure**
(which would pass trivially regardless of whether the conditions
actually overlap): a shared `_orphaned_service_account_condition()`/
`_unused_key_condition()` pair of check functions, asserted to have
zero overlap against the real data, **and proven to actually catch a
real collision, not just assumed to work**: a test constructs one
deliberate, synthetic SA satisfying both conditions at once (zero
bindings and an unused key) and confirms the identical check function
flags it. Verified live, the same standard used throughout this
portfolio: temporarily broke the check function (`return set()`),
confirmed both the collision test and the ground-truth-match test
genuinely failed with the real function broken, then restored it
(`diff` against a backup confirmed byte-identical) before re-running
clean. Also added a simpler structural check (`test_no_service_account_has_more_than_one_ground_truth_row`)
for the literal "one CSV row per SA" reading of non-overlap.

`tests/test_identity_bridge.py`'s
`test_gcp_ground_truth_has_no_orphaned_service_account_case_type` --
this test used to confirm the case type's *absence* (the very gap this
session closes). Updated to confirm the new state empirically rather
than leave a now-false assertion in place, renamed to say so plainly.

### Real test results

`python -m pytest tests/ -q` -> **45 passed** (38 prior + 7 new), zero
regressions.

### Not touched

`bridge/identity_bridge.json`/`BRIDGE005` -- revisiting `orphan-svc`'s
alias against this new, better-fitting case type is a separate, future
decision, not made here.

## Identity-Bridge Packaging Correction (2026-09-17)

A real gap in the original bridge-building session that was missed,
not deliberately deferred: `bridge/identity_bridge.json` was never
registered as package data, so it only ever worked by accident of an
editable/source-checkout install. Confirmed and closed this session,
prompted by a real, correct finding a consuming repo (ciem-engine)
flagged after hitting it directly.

### Investigated before changing anything

- Read `pyproject.toml`'s real, current packaging config directly:
  `[tool.setuptools.package-data] identity_fixtures = ["data/*.csv",
  "data/*.parquet"]` -- every existing data file (`roster.csv`,
  `activity.parquet`, the GCP CSVs) ships from *inside* the
  `identity_fixtures` package (`src/identity_fixtures/data/`), served
  via `importlib.resources` in `loaders.py`. `bridge/
  identity_bridge.json` lived at the repo root, a *sibling* of `src/`
  -- not merely missing a glob entry, but structurally outside
  anything `package-data` can ever cover, since setuptools only
  bundles files that live inside a package's own directory tree. A
  glob addition alone could never have fixed this; the file had to
  move.
- Checked whether `nhi_registry` needed a separate fix: confirmed
  directly (searched the whole repo for any other file, found none)
  that it's a top-level key *inside* `identity_bridge.json` itself, not
  a separate file -- same file, same gap, fixed together, nothing
  additional needed.

### Fixed

- Moved `bridge/identity_bridge.json` -> `src/identity_fixtures/data/
  identity_bridge.json` (`git mv`, removed the now-empty `bridge/`
  directory). Content byte-for-byte unchanged -- this was packaging
  only, per explicit instruction.
- `pyproject.toml`: `package-data` glob extended to `"data/*.json"`,
  the same mechanism as the existing `.csv`/`.parquet` entries, not a
  new one.
- Added a real `load_identity_bridge()` to `loaders.py` (and exported
  it from `__init__.py`), matching every other loader's own
  `importlib.resources` pattern exactly -- this package now owns
  loading its own bridge data via its own public API, rather than
  leaving every consumer to reimplement ad-hoc path arithmetic against
  `identity_fixtures.__file__` the way ciem-engine's own
  `load_identity_bridge()` currently does (see "Left open" below).
- `tests/test_identity_bridge.py` updated to load via the new public
  loader instead of a hardcoded repo-root filesystem path -- this test
  file now genuinely exercises the real packaging path, which is what
  would have caught the original gap immediately had it existed from
  the start.

### Proven the real way, not by re-running `pip install -e .`

`pip install -e .` was never broken -- confirming it still works would
have proven nothing. Instead, matching this repo's own original
verification standard exactly: built a real wheel (`python -m build
--wheel`), confirmed `identity_bridge.json` is genuinely inside it
(`zipfile` listing, not assumed), then installed that wheel into a
*fresh*, non-editable temp venv (`pip install <wheel path>`, no `-e`)
with zero connection to this checkout. Confirmed live: `pip show`
reported no `Editable project location` at all, `identity_fixtures.__file__`
resolved into the temp venv's own `site-packages`, and -- run from
`/tmp`, nowhere near any source tree -- `identity_fixtures.load_identity_bridge()`
successfully loaded the real packaged file, including the exact,
correct `orphan-svc` -> `sa-finance-adhoc-export@...` mapping (content
untouched, confirming this was purely a packaging fix). This is
precisely the scenario an editable-only fix would have silently passed
straight through.

### Real test results

`python -m pytest tests/ -q` -> **38 passed**, zero regressions, both
in the normal editable dev install and independently confirmed via the
fresh non-editable wheel install above.

### Left open, flagged for a future ciem-engine-side session

ciem-engine's own `ingestion.load_identity_bridge()` still works (its
path-arithmetic hack against `identity_fixtures.__file__` continues to
resolve correctly for the editable install it happens to use in dev),
but it's now unnecessary -- it should be updated to call this
package's own new, real `load_identity_bridge()` instead. Not touched
here: this session is identity-fixtures-side packaging only, and
ciem-engine is a separate repo or session's work.

## BRIDGE005 Field-Placement Correction (2026-09-17)

A real bug in the row this same session's own tests never could have
caught, found by a targeted follow-up check, not by the original
build's own verification.

### What was wrong

`BRIDGE005` (`orphan-svc`) put its GCP service-account alias
(`sa-finance-adhoc-export@finance-reporting-7b1e4.iam.gserviceaccount.com`)
under `nhi_identity` instead of `fixture_identity`. Checked
`docs/SCHEMA.md` and this file directly for any documented reason the
split might have been intentional (real-vs-synthetic rather than
human-vs-non-human) -- found none. `docs/SCHEMA.md` explicitly
documents `nhi_identity` as "a real `gcp_service_accounts.csv`
`sa_id`" -- this repo's own synthetic fixture data, not a real
external NHI like `claude-code` -- meaning the row didn't even match
what was written down about it. Genuine misplacement, not a deliberate
choice that was simply never recorded.

**Worth stating plainly, not glossed over**: `tests/test_identity_bridge.py`'s
own `validate_bridge()` checked `nhi_identity` against
`fixture_sa_ids` -- the exact same (wrong) field the row itself used.
The validator was internally consistent with the bug, not independent
of it, so the original session's test suite passing was never real
evidence the field placement was correct. A referential-integrity
check that validates the wrong column will pass cleanly no matter
which column holds the right value -- this is worth remembering
generally, not just about this one row.

### Fixed

- `bridge/identity_bridge.json`: moved the SA value from
  `nhi_identity` to `fixture_identity` on `BRIDGE005`; `nhi_identity`
  set back to `null`. `identity_class`, `match_quality`, and
  `rationale` untouched -- confirmed via `git diff`, exactly two lines
  changed, nothing else. `BRIDGE001`-`BRIDGE004` unaffected (they
  already used `fixture_identity` correctly).
- `tests/test_identity_bridge.py`'s `validate_bridge()`:
  `fixture_identity` now validates against `fixture_employee_ids` OR
  `fixture_sa_ids` (both are real, synthetic-fixture identities that
  can legitimately appear there -- the split from `nhi_identity` is
  human-vs-synthetic-fixture vs. real-external-NHI, not
  employee-vs-service-account). `nhi_identity`'s real validation
  target stays genuinely undefined -- deliberately not inventing a
  check against a source that doesn't exist yet; if populated, only
  asserted to be a well-formed non-empty string, with a comment noting
  it's reserved for a real external NHI (e.g. `claude-code`) should a
  future row ever need one outside the separate `nhi_registry` section.
- Replaced the now-obsolete "nonexistent `nhi_identity` fails" test
  (its premise no longer holds under the widened contract) with: a
  same-standard "prove it fails" test for the widened OR-check
  specifically (a `fixture_identity` that's neither a real employee_id
  nor a real sa_id), a test confirming `fixture_identity` correctly
  accepts a real GCP SA id using `BRIDGE005` as the live example, and a
  test confirming `nhi_identity` is `null` on every current row.

### Proven live, both directions, matching this whole portfolio's standard

Confirmed the original "prove it fails on a bad fixture_identity"
guarantee wasn't weakened by the widening: the real committed file was
temporarily edited to put a nonexistent SA-shaped string in
`BRIDGE005.fixture_identity`, confirmed `test_real_bridge_file_is_valid`
genuinely failed with a specific error naming the bad value, then
reverted (`diff` against a backup confirmed byte-identical
restoration) before the suite was re-run clean.

### Real test results

`pytest tests/ -q` -> **38 passed** (36 prior - 1 obsolete test
replaced + 3 new), zero regressions.

## Identity Bridge Table + claude-code NHI Entry (2026-09-17)

Adds `bridge/identity_bridge.json` -- a **declared** identity-alias
bridge between three real/synthetic populations with zero organic
overlap: MIG's real (sanitized) `config/identity_map.json`, this
repo's own synthetic fintech roster/service-account population, and
zero-trust-mcp's real `claude-code` agent identity. Declared, not
discovered: every row is an intentional test alias chosen for
cross-project correlation testing, never presented as evidence of a
real-world identity match -- the file's own top-level `_description`
and `docs/SCHEMA.md`'s new section both say so explicitly, since
conflating the two would be a real, damaging category error for
anything downstream that reads this file.

### Investigated before writing anything

- Re-read MIG's real `config/identity_map.json` directly (not from any
  prior session's notes, per explicit instruction) -- confirmed
  unchanged: `admin-user`, `guest-eve`, `guest-frank`,
  `orphan-drift-user`, `orphan-svc`, 5 identities total.
- **guest-eve/guest-frank's best-fit case type, left open in scoping**:
  both have a real Okta username but null `aws_iam_user`/`gcp_identity`
  -- no case type is a literal mechanism match. `unmapped_live_user` is
  defined as total *absence* from `identity_map.csv`, not presence
  with null fields; `stale_identity_map` needs a live value to diverge
  from, which neither guest has; `orphaned_no_okta` is the literal
  structural inverse (live AWS, missing Okta). Landed on
  `unmapped_live_user` as the closest available concept (a real, live
  identity insufficiently reconciled across systems), explicitly
  flagged as approximate, not exact. Checked MIG's own build history
  (`ITDR_WAVE_BUILD_LOG.md`, `ADR-008`) for any real fact
  distinguishing guest-eve from guest-frank specifically -- found none;
  both are referenced identically everywhere as MIG's paired lab
  identities with the same null-footprint shape. Rather than inventing
  an artificial distinction, aliased both to the *same* case type but
  two *different* real `unmapped_live_user` employees (`EMP0016`,
  `EMP0026`), so the bridge doesn't collapse two distinct real MIG
  identities onto one fixture row.
- **`orphan-drift-user`**: exact match, not approximate --
  `aws_iam_user='orphan-drift-user'` with `okta_username=null` is
  identity-fixtures' `orphaned_no_okta` definition verbatim, aliased to
  a real `orphaned_no_okta` employee (`EMP0004`) with the identical
  shape.
- **GCP orphaned/unmapped-service-account case-type gap, confirmed
  empirically, not assumed from `docs/SCHEMA.md`'s prose**: read
  `gcp_ground_truth.csv`'s real distinct `case_type` values directly --
  exactly `{clean, gcp_shadowed_binding, unused_service_account_key}`.
  No case type models an ownerless/untracked service account. True,
  confirmed, not just documented as true.
- **Closest GCP fixture SA for `orphan-svc`**: read all 12 real
  `gcp_service_accounts.csv` rows and all 5 real
  `unused_service_account_key` ground-truth entries. Picked
  `sa-finance-adhoc-export@finance-reporting-7b1e4.iam.gserviceaccount.com`
  specifically because its own `purpose` field is the only one of the
  five that explicitly says the SA was never cleaned up ("One-time
  export requested for an audit, never cleaned up") -- the strongest
  real textual signal of lost ownership among the candidates, not an
  arbitrary pick among five otherwise-equal rows. Documented plainly
  that this is the closest *available* option, not a real match for
  `orphan-svc`'s actual defining trait (zero human/IdP linkage at all)
  -- no fixture case type captures that dimension, which is the
  backlog item below.
- **admin-user**: aliased to `EMP0430` (Cassius Dimeworth, IAM
  Administrator), one of the real 6-person "legit admin" cohort --
  matches MIG's own characterization of `admin-user`/`<iam-admin-user>` as a
  legitimate, actively-used operational credential, not an anomaly
  (`ITDR_WAVE_BUILD_LOG.md`). Approximate, not exact: MIG's identity is
  one named credential; `EMP0430` is one of six structurally
  equivalent cohort members.

### Built

- `bridge/identity_bridge.json` -- 5 bridge rows (one per real MIG
  identity, comprehensive coverage), each with `bridge_id`,
  `mig_identity`, `fixture_identity`, `nhi_identity`, `identity_class`
  (`human` \| `service_account` \| `ai_agent`), `match_quality` (`exact`
  \| `approximate`), and a specific, non-boilerplate `rationale` --
  plus a separate `nhi_registry` section extending the `principal_type`
  vocabulary (documented elsewhere as `user` \| `service_account`) with
  a new `ai_agent` value and one real entry for `claude-code`,
  referencing zero-trust-mcp's real `policy/allowlist.json` by its real
  GitHub path -- no policy content copied into this repo.
- `tests/test_identity_bridge.py` -- loads MIG's real
  `identity_map.json` and this repo's real `load_roster()`/
  `load_gcp_service_accounts()` (never hardcoded expected values) and
  asserts every bridge reference actually resolves, every rationale is
  non-empty and not duplicated verbatim across rows, and all 5 MIG
  identities are covered. **Proved the negative, not just asserted
  it**: three tests deliberately corrupt a copy of the bridge (a
  nonexistent `fixture_identity`, a nonexistent `nhi_identity`, a
  missing MIG identity) and confirm the validator genuinely raises --
  and, as a live demonstration matching this whole portfolio's own
  standard, the real committed file was temporarily edited to
  reference a nonexistent employee ID, confirmed to make
  `test_real_bridge_file_is_valid` genuinely fail with a specific
  error, then reverted (`diff` against a backup confirmed byte-identical
  restoration) before the suite was re-run clean.
- `docs/SCHEMA.md` -- new section documenting the bridge as a declared
  alias mechanism, explicitly not a discovered/inferred match.

### Backlog (not built, deferred)

- **GCP-side case type gap**: no `gcp_ground_truth.csv` case type
  models an ownerless/untracked/orphaned service account (confirmed
  empirically above) -- the closest existing case,
  `unused_service_account_key`, tests a different real question ("is
  this live key ever exercised") than "does anyone still administer
  this SA at all." A real `gcp_orphaned_service_account` (or similarly
  named) case type is a candidate for a future session, once there's a
  concrete detection use case asking for it specifically -- not
  invented speculatively here just because this session's bridging
  work exposed the gap.

### Real test results

`pytest tests/ -q` -> **36 passed** (26 prior + 10 new), zero
regressions to the existing 26.

### Not touched (additive only, as scoped)

MIG's `config/identity_map.json`; this repo's `roster.csv`,
`identity_map.csv`, `ground_truth.csv`, `gcp_service_accounts.csv`,
`gcp_ground_truth.csv`, `gcp_iam_bindings.csv`; zero-trust-mcp's
`policy/allowlist.json` (referenced by path only, never copied).

## GCP-Side Data Added (2026-09-15)

Mirrors the AWS roster/activity build's rigor for a GCP-native surface,
but deliberately not a 1:1 port -- investigated first, reported findings,
built only what genuinely translates.

### Investigated before writing any generator code: is the AWS gap fixable on the GCP side?

AWS's narrow policy names (`EngineeringS3ReadWrite`, etc.) are entirely
fictional company-specific strings with zero mapping to real IAM actions
anywhere -- confirmed while reading roster.py/activity.py this session:
`NARROW_POLICIES_BY_ROLE` (invented names) and `ROLE_PROFILES` (real AWS
action strings) were built independently and never linked. That gap is
what caused `ciem-engine`'s effective-permissions/simulation/scoring
sessions to hit a wall on narrow AWS grants three times running.

GCP predefined roles are different: real, Google-documented, with real
published permissions. Live-fetched Google's official docs before
committing to this approach (not relying on training-data memory alone):
confirmed real role names and real permission strings for all
`roles/storage.*` roles (16 roles,
https://docs.cloud.google.com/storage/docs/access-control/iam-roles),
`roles/iam.serviceAccountUser`, and `roles/resourcemanager.
organizationAdmin`/`folderAdmin`. `roles/compute.*`, `roles/logging.*`,
`roles/bigquery.*`, `roles/iam.serviceAccountKeyAdmin`, and
`roles/iam.securityAdmin` are real role names (confirmed by name/
description) with permissions compiled from GCP's long-stable
`<service>.<resource>.<verb>` naming convention rather than independently
re-fetched permission-by-permission -- flagged as a lower provenance tier
in `generation/gcp_roles.py`'s docstring, honestly, not presented as
equally verified.

Presented this finding plus two structural questions to the owner before
generating anything: use real roles (yes, confirmed feasible and worth
doing), and how to shape the data (new relational tables --
`gcp_iam_bindings.csv`, `gcp_service_accounts.csv` -- rather than
roster.csv columns, since a binding's hierarchy level is essential
information a flat semicolon-joined column would lose, and service
accounts don't fit Employee's HR-shaped row at all).

### Case-type scope: 2 built, 4 explicitly not ported

Built `gcp_shadowed_binding` (narrow project-level binding shadowed by a
broader folder/org-level one via real GCP IAM hierarchy inheritance) and
`unused_service_account_key` (a live key never exercised in the activity
window) -- the two cases explicitly requested. Confirmed with the owner and
deliberately did NOT port AWS's `naming_drift`/`stale_identity_map`/
`orphaned_no_okta`/`unmapped_live_user` -- those are HR/Okta/AWS-username
reconciliation problems, not IAM entitlement ones, and GCP principals
don't have a separate "GCP username" to drift from the way Okta/AWS
usernames do. Forcing a parallel GCP drift case would have meant
inventing a mismatch GCP doesn't really have.

### What's real now

- `generation/gcp_roles.py` -- the role/permission catalog above, plus
  `GCP_ADMIN_TELL_METHODS` (real Cloud Audit Log method names:
  `SetIamPolicy`, `CreateServiceAccountKey`, etc.), the GCP analog of
  activity.py's `_ADMIN_TELL_ACTIONS`.
- `generation/gcp_hierarchy.py` -- a small static org -> 3 folders -> 5
  projects tree, real GCP ID shapes (numeric org/folder IDs,
  lowercase-hyphenated project IDs), entirely fictional numbers.
- `generation/gcp_roster.py` -- narrow project-level bindings for 187
  GCP-eligible human identities (a role-title subset overlapping but not
  identical to `AWS_ELIGIBLE_ROLES`, reflecting realistic multi-cloud
  overlap), 15 `gcp_shadowed_binding` cases, a 5-person "legit broad
  access" cohort (same non-new-case-type trick as `apply_legit_admin_cohort`
  -- stays `case_type="clean"`), and 12 synthetic service accounts (2
  keyless via workload identity federation, 5 with an unused key, 5
  clean-and-used).
- `generation/gcp_activity.py` -- Admin-Activity-equivalent events only,
  not a full data-plane log (real GCP doesn't audit-log data-plane reads
  by default either, so a full CloudTrail-style GCP log would model
  something most real orgs don't have turned on). Humans emit real IAM
  admin-tell methods (legit-broad cohort sparingly, shadow cohort never
  -- asserted in the generator itself, not just tested after the fact);
  service accounts emit routine usage of their bound role's real
  permission, since "was this key used" is a usage question, not an
  IAM-admin-action one.
- 4 new packaged files: `gcp_iam_bindings.csv` (219 rows),
  `gcp_service_accounts.csv` (12 rows), `gcp_ground_truth.csv` (199 rows:
  179 clean, 15 `gcp_shadowed_binding`, 5 `unused_service_account_key`),
  `gcp_activity.parquet` (677 rows). New loaders
  (`load_gcp_iam_bindings`, `load_gcp_service_accounts`,
  `load_gcp_activity`, `load_gcp_ground_truth`) exported from the
  top-level package, same as the AWS-side loaders.
- `tests/test_gcp_data_integrity.py` -- 15 new tests: role/hierarchy
  referential integrity, shadowed-binding cases have both a narrow and a
  broad binding with the broad one genuinely broad, shadow identities
  never leak admin-tell activity, unused-key accounts have a key but zero
  activity (and are distinct from genuinely keyless accounts), clean
  keyed accounts show real usage. Full suite: `pytest tests/ -q` ->
  `26 passed` (11 existing + 15 new).
- Verified the same way the original AWS-side install was verified: a
  fresh venv, `pip install <path>` (a real, non-editable install, not a
  source checkout), then called all 8 loaders including the new GCP ones
  -- confirmed the new CSV/Parquet files ship correctly as package data,
  not just present in the source tree.

### Not done, flagged for a future session

No policy-catalog equivalent exists for AWS's narrow grants -- this
session fixed the *GCP* side of the gap ciem-engine hit three times, not
the AWS side (that would require either identity-fixtures inventing real
AWS managed-policy content, which would be fabrication the same way an
invented catalog would have been, or a live-AWS ingestion source
replacing this fixture for that specific need). Wiring `ciem-engine`
itself to consume this GCP data is explicitly out of scope for this
session and untouched.

## v0.1 Scaffold (2026-09-06)

Initial scaffold: package structure, roster generator, activity generator,
loaders, tests. Built as a standalone repo consumed by `ciem-engine` (and
eventually MIG and others) via `pip install git+https://...`, not vendored
into any one project.

### Package structure decisions

- `pyproject.toml` (setuptools backend) over `setup.py` -- no reason to use
  the legacy format for a brand-new package in 2026.
- `src/` layout with the data files shipped as an importable subpackage
  (`identity_fixtures.data`, addressed via `importlib.resources`) rather
  than reading paths relative to `__file__` -- works correctly whether
  installed as a wheel, editable install, or straight from a git checkout.
- Generators live inside the installed package
  (`identity_fixtures.generation`), not in a throwaway top-level script --
  a consumer can import and call `build_roster()`/`build_activity()`
  directly if they want to regenerate with a different seed or tweak
  parameters, not just consume the committed CSV/Parquet snapshot.
- Roster + identity_map + ground_truth ship as CSV (small, diffable,
  reviewable in a PR); activity ships as Parquet (75k rows, CSV would work
  but Parquet is smaller and faster to load, and the package already
  depends on pandas/pyarrow for the loader API).

### Data model decisions

- **Four separate files, not one wide table**: `roster.csv` (HR source of
  truth, including each system's current view of Okta/AWS linkage),
  `identity_map.csv` (a separate reconciliation artifact, modeled on MIG's
  `identity_map.json`, deliberately incomplete and in places stale),
  `activity.parquet` (the time series), `ground_truth.csv` (answer key).
  Chose this over folding drift/shadow flags directly into `roster.csv`
  because a flat "is_drift=true" column would hand a detection engine the
  answer for free -- the whole point of `unmapped_live_user` and
  `stale_identity_map` as separate concepts is that they're only visible
  by noticing an *absence* or *mismatch* between roster and identity_map,
  which requires the two to be genuinely separate artifacts.
- **Shadow-permission cases are modeled directly on a real finding**: the
  narrow-policy + `platform-admins`/`AdministratorAccess` shadow
  pattern discovered and fixed in `multicloud-identity-governance` this
  same week, not an invented scenario. Activity generation deliberately
  never emits admin-tell actions for these identities, and a separate
  6-person "legit admin" cohort *does* occasionally use real elevated
  access -- without that second cohort, "zero broad-permission usage in
  the log" would be a perfect (and unrealistic) tell for the shadow cases.

### Bug caught by the integrity tests, fixed before commit

First-pass `apply_drift_cases()` had two bugs, both found by inspecting
actual output rather than trusting a clean generator run:

1. `identity_map.csv`'s `mapped_display_name` for `naming_drift` cases was
   copying the *already-drifted* `roster.full_name`, so the map and roster
   ended up matching each other -- no actual cross-system drift, just a
   name that didn't look like a real full name. Fixed: naming_drift map
   rows now get an independently-formatted display name (`"Last, F."`)
   distinct from both the roster's full name and the drifted
   okta/aws strings.
2. The `stale_identity_map` sampling pool didn't exclude employees already
   tagged `naming_drift`, so one run silently reclassified a naming_drift
   employee as stale instead, and the final counts (20 requested -> 19
   delivered) quietly didn't match. Fixed: stale candidates are now drawn
   only from still-`case_type == "clean"` employees.

Both are now covered by `tests/test_data_integrity.py`
(`test_naming_drift_shows_genuine_three_way_inconsistency`,
`test_every_planted_case_type_present_at_least_once`) so a future
generator change that reintroduces either bug fails loudly instead of
shipping quietly-wrong fixture data.

### Final v0.1 numbers

500 employees, 424 identity_map rows, 74,887 activity events over a
180-day window (2026-03-10 through 2026-09-06), 242 distinct identities
with any AWS activity. Case type breakdown: 420 clean, 20 naming_drift,
18 shadow_permission, 16 stale_identity_map, 14 orphaned_no_okta, 12
unmapped_live_user.

### Not done in v0.1, flagged for the owner

See the delivery report for the full list -- ground-truth exposure
design, Okta-native events, GitHub remote creation, and volume tuning are
all open decisions, not oversights.
