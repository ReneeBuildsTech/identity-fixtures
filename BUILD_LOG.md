# Build Log -- identity-fixtures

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
