"""
Sanity checks on the packaged GCP-side fixture data -- same purpose as
test_data_integrity.py, mirrored for gcp_iam_bindings.csv,
gcp_service_accounts.csv, gcp_activity.parquet, and gcp_ground_truth.csv.
"""

import pandas as pd
import pytest

from identity_fixtures import (
    load_roster,
    load_gcp_iam_bindings,
    load_gcp_service_accounts,
    load_gcp_activity,
    load_gcp_ground_truth,
)
from identity_fixtures.generation.gcp_hierarchy import FOLDERS_BY_ID, ORG_ID, PROJECTS_BY_ID
from identity_fixtures.generation.gcp_roles import GCP_ADMIN_TELL_METHODS, GCP_ROLE_CATALOG, is_broad_role

EXPECTED_GCP_CASE_TYPES = {
    "clean", "gcp_shadowed_binding", "unused_service_account_key", "orphaned_service_account",
}


@pytest.fixture(scope="module")
def roster():
    return load_roster()


@pytest.fixture(scope="module")
def bindings():
    return load_gcp_iam_bindings()


@pytest.fixture(scope="module")
def service_accounts():
    return load_gcp_service_accounts()


@pytest.fixture(scope="module")
def gcp_activity():
    return load_gcp_activity()


@pytest.fixture(scope="module")
def gcp_ground_truth():
    return load_gcp_ground_truth()


def test_bindings_use_only_cataloged_real_roles(bindings):
    assert set(bindings["role"]).issubset(set(GCP_ROLE_CATALOG))


def test_bindings_hierarchy_level_values_are_valid(bindings):
    assert set(bindings["hierarchy_level"]).issubset({"organization", "folder", "project"})


def test_bindings_hierarchy_ids_reference_real_hierarchy_nodes(bindings):
    org_rows = bindings[bindings["hierarchy_level"] == "organization"]
    assert (org_rows["hierarchy_id"] == ORG_ID).all()

    folder_rows = bindings[bindings["hierarchy_level"] == "folder"]
    assert set(folder_rows["hierarchy_id"]).issubset(set(FOLDERS_BY_ID))

    project_rows = bindings[bindings["hierarchy_level"] == "project"]
    assert set(project_rows["hierarchy_id"]).issubset(set(PROJECTS_BY_ID))


def test_user_bindings_reference_real_roster_employees(roster, bindings):
    user_bindings = bindings[bindings["principal_type"] == "user"]
    assert set(user_bindings["principal_ref"]).issubset(set(roster["employee_id"]))


def test_service_account_bindings_reference_real_service_accounts(bindings, service_accounts):
    sa_bindings = bindings[bindings["principal_type"] == "service_account"]
    assert set(sa_bindings["principal_ref"]).issubset(set(service_accounts["sa_id"]))


def test_service_account_ids_unique(service_accounts):
    assert service_accounts["sa_id"].is_unique


def test_ground_truth_case_types_are_known(gcp_ground_truth):
    assert set(gcp_ground_truth["case_type"]).issubset(EXPECTED_GCP_CASE_TYPES)


def test_every_gcp_case_type_present_at_least_once(gcp_ground_truth):
    present = set(gcp_ground_truth["case_type"])
    missing = EXPECTED_GCP_CASE_TYPES - present
    assert not missing, f"missing GCP case types: {missing}"


def test_ground_truth_principals_are_real(roster, service_accounts, gcp_ground_truth):
    user_rows = gcp_ground_truth[gcp_ground_truth["principal_type"] == "user"]
    assert set(user_rows["principal_ref"]).issubset(set(roster["employee_id"]))

    sa_rows = gcp_ground_truth[gcp_ground_truth["principal_type"] == "service_account"]
    assert set(sa_rows["principal_ref"]).issubset(set(service_accounts["sa_id"]))


def test_gcp_shadowed_binding_identities_have_both_a_narrow_and_a_broad_binding(bindings, gcp_ground_truth):
    shadow_ids = gcp_ground_truth.loc[
        gcp_ground_truth["case_type"] == "gcp_shadowed_binding", "principal_ref"
    ]
    assert len(shadow_ids) > 0
    for principal_ref in shadow_ids:
        principal_bindings = bindings[bindings["principal_ref"] == principal_ref]
        levels = set(principal_bindings["hierarchy_level"])
        assert "project" in levels, f"{principal_ref} missing its narrow project-level binding"
        assert levels & {"folder", "organization"}, f"{principal_ref} missing a broader binding"
        broad_roles = principal_bindings.loc[
            principal_bindings["hierarchy_level"].isin(["folder", "organization"]), "role"
        ]
        assert all(is_broad_role(r) for r in broad_roles)


def test_gcp_shadowed_binding_identities_never_emit_admin_tell_activity(gcp_ground_truth, gcp_activity):
    shadow_ids = set(
        gcp_ground_truth.loc[gcp_ground_truth["case_type"] == "gcp_shadowed_binding", "principal_ref"]
    )
    leaked = set(gcp_activity[gcp_activity["principal_ref"].isin(shadow_ids)]["method_name"]) & GCP_ADMIN_TELL_METHODS
    assert not leaked, f"gcp_shadowed_binding identities leaked admin-tell activity: {leaked}"


def test_unused_service_account_keys_have_a_key_but_zero_activity(service_accounts, gcp_ground_truth, gcp_activity):
    unused_sa_ids = gcp_ground_truth.loc[
        gcp_ground_truth["case_type"] == "unused_service_account_key", "principal_ref"
    ]
    assert len(unused_sa_ids) > 0
    for sa_id in unused_sa_ids:
        sa_row = service_accounts[service_accounts["sa_id"] == sa_id].iloc[0]
        assert pd.notna(sa_row["key_created_date"]), f"{sa_id} should have a key"
        assert pd.isna(sa_row["key_last_used_date"]), f"{sa_id}'s key should show as never used"
        assert (gcp_activity["principal_ref"] == sa_id).sum() == 0, f"{sa_id} should have zero activity"


def test_keyless_service_accounts_are_distinct_from_unused_key_accounts(service_accounts, gcp_ground_truth):
    # Two real, distinct populations are keyless (key_created_date is
    # null): workload-identity SAs (secure, clean -- no key exists to
    # go stale) and orphaned_service_account SAs (never had a reason to
    # get one, since nothing was ever bound to them). Neither must ever
    # be mistaken for unused_service_account_key -- a live, bound key
    # that exists but is simply never exercised, a genuinely different
    # real shape from "no key was ever minted."
    keyless = service_accounts[service_accounts["key_created_date"].isna()]
    assert len(keyless) > 0
    keyless_case_types = set(
        gcp_ground_truth[gcp_ground_truth["principal_ref"].isin(keyless["sa_id"])]["case_type"]
    )
    assert keyless_case_types == {"clean", "orphaned_service_account"}
    assert "unused_service_account_key" not in keyless_case_types


def test_clean_keyed_service_accounts_show_real_key_usage(service_accounts, gcp_ground_truth):
    clean_sa_ids = gcp_ground_truth.loc[gcp_ground_truth["case_type"] == "clean", "principal_ref"]
    clean_with_keys = service_accounts[
        service_accounts["sa_id"].isin(clean_sa_ids) & service_accounts["key_created_date"].notna()
    ]
    assert len(clean_with_keys) > 0
    assert clean_with_keys["key_last_used_date"].notna().all()


def test_gcp_activity_joins_cleanly_to_principals(roster, service_accounts, gcp_activity):
    known_principals = set(roster["employee_id"]) | set(service_accounts["sa_id"])
    assert set(gcp_activity["principal_ref"]).issubset(known_principals)


# The 12 real service accounts that existed before orphaned_service_account
# was added -- confirmed by reading gcp_service_accounts.csv directly
# before building anything. Used below to prove none of them were
# reclassified, not just that new ones were added.
PRE_EXISTING_SA_IDS = {
    "sa-cicd-deploy@eng-prod-5f2a1.iam.gserviceaccount.com",
    "sa-data-etl@finance-reporting-7b1e4.iam.gserviceaccount.com",
    "sa-monitoring-collector@shared-logging-2d9f8.iam.gserviceaccount.com",
    "sa-staging-batch-job@eng-staging-9c3d2.iam.gserviceaccount.com",
    "sa-legacy-report-export@finance-reporting-7b1e4.iam.gserviceaccount.com",
    "sa-infra-provisioner@eng-prod-5f2a1.iam.gserviceaccount.com",
    "sa-security-scanner@shared-security-4a6c1.iam.gserviceaccount.com",
    "sa-backup-archiver@shared-logging-2d9f8.iam.gserviceaccount.com",
    "sa-qa-test-runner@eng-staging-9c3d2.iam.gserviceaccount.com",
    "sa-finance-adhoc-export@finance-reporting-7b1e4.iam.gserviceaccount.com",
    "sa-workload-identity-eng@eng-prod-5f2a1.iam.gserviceaccount.com",
    "sa-workload-identity-finance@finance-reporting-7b1e4.iam.gserviceaccount.com",
}


def _orphaned_service_account_condition(service_accounts: pd.DataFrame, bindings: pd.DataFrame) -> set[str]:
    """The real, documented detection condition for orphaned_service_account:
    an SA that exists in gcp_service_accounts.csv with zero rows in
    gcp_iam_bindings.csv. Factored out so both the real-data test and
    the deliberate-collision test below exercise the identical check."""
    bound_sa_ids = set(bindings[bindings["principal_type"] == "service_account"]["principal_ref"])
    return set(service_accounts["sa_id"]) - bound_sa_ids


def _unused_key_condition(service_accounts: pd.DataFrame) -> set[str]:
    """The real, documented detection condition for unused_service_account_key:
    a key that exists (key_created_date is set) but was never exercised
    (key_last_used_date is null)."""
    matches = service_accounts[
        service_accounts["key_created_date"].notna() & service_accounts["key_last_used_date"].isna()
    ]
    return set(matches["sa_id"])


def test_orphaned_service_accounts_are_new_not_reclassified_existing(service_accounts, gcp_ground_truth):
    orphaned_ids = set(
        gcp_ground_truth.loc[gcp_ground_truth["case_type"] == "orphaned_service_account", "principal_ref"]
    )
    assert orphaned_ids, "expected at least one real orphaned_service_account instance"
    assert orphaned_ids.isdisjoint(PRE_EXISTING_SA_IDS), (
        f"orphaned_service_account must only apply to new SAs, not reclassify existing ones: "
        f"{orphaned_ids & PRE_EXISTING_SA_IDS}"
    )
    # And the reverse -- none of the 12 pre-existing SAs' own case_type
    # changed as a side effect of this build.
    pre_existing_case_types = set(
        gcp_ground_truth[gcp_ground_truth["principal_ref"].isin(PRE_EXISTING_SA_IDS)]["case_type"]
    )
    assert pre_existing_case_types == {"clean", "unused_service_account_key"}


def test_orphaned_service_account_count_is_comparable_to_other_planted_case_types(gcp_ground_truth):
    orphaned_count = (gcp_ground_truth["case_type"] == "orphaned_service_account").sum()
    # gcp_shadowed_binding uses 15, unused_service_account_key uses 5 --
    # sized in the same range, not a single lonely example.
    assert 5 <= orphaned_count <= 15


def test_orphaned_service_account_identities_have_zero_iam_bindings(gcp_ground_truth, bindings):
    orphaned_ids = set(
        gcp_ground_truth.loc[gcp_ground_truth["case_type"] == "orphaned_service_account", "principal_ref"]
    )
    bound_sa_ids = set(bindings[bindings["principal_type"] == "service_account"]["principal_ref"])
    assert orphaned_ids.isdisjoint(bound_sa_ids), (
        f"orphaned_service_account identities must have zero bindings, but these have at least one: "
        f"{orphaned_ids & bound_sa_ids}"
    )


def test_orphaned_service_account_detection_condition_matches_ground_truth_exactly(service_accounts, bindings, gcp_ground_truth):
    # The real, documented condition (zero bindings) must identify
    # exactly the same set of SAs the ground truth actually labels --
    # not a superset or subset of it.
    detected = _orphaned_service_account_condition(service_accounts, bindings)
    labeled = set(
        gcp_ground_truth.loc[gcp_ground_truth["case_type"] == "orphaned_service_account", "principal_ref"]
    )
    assert detected == labeled


def test_orphaned_and_unused_key_conditions_never_overlap_in_real_data(service_accounts, bindings):
    # Non-overlap, checked against the real underlying conditions, not
    # just ground_truth.csv's own one-row-per-principal structure
    # (which would pass trivially regardless of whether the conditions
    # actually overlap). orphaned_service_account SAs are deliberately
    # keyless specifically so this can never collide with
    # unused_service_account_key's own condition.
    overlap = _orphaned_service_account_condition(service_accounts, bindings) & _unused_key_condition(service_accounts)
    assert overlap == set()


def test_overlap_check_genuinely_detects_a_real_collision(service_accounts, bindings):
    # Proves the check above would actually catch a real collision,
    # not just that today's real data happens to have none -- the same
    # "prove it fails, don't just assert it should" standard used
    # elsewhere in this portfolio. Constructs one deliberate, synthetic
    # SA satisfying BOTH conditions at once (zero bindings AND an
    # unused key) and confirms the identical check function used above
    # correctly flags it.
    colliding_sa = pd.DataFrame([{
        "sa_id": "sa-deliberately-colliding@DENYLIST_ENTRY_28.iam.gserviceaccount.com",
        "display_name": "Deliberate Test Collision",
        "project_id": "DENYLIST_ENTRY_28",
        "purpose": "exists only to prove the overlap check works",
        "status": "active",
        "created_date": "2024-01-01",
        "key_created_date": "2024-01-02",  # has a key...
        "key_last_used_date": pd.NA,  # ...that was never used
    }])
    colliding_service_accounts = pd.concat([service_accounts, colliding_sa], ignore_index=True)
    # bindings deliberately unchanged -- the fake SA gets zero bindings,
    # same real shape as any genuine orphaned_service_account instance.

    overlap = (
        _orphaned_service_account_condition(colliding_service_accounts, bindings)
        & _unused_key_condition(colliding_service_accounts)
    )
    assert overlap == {"sa-deliberately-colliding@DENYLIST_ENTRY_28.iam.gserviceaccount.com"}


def test_no_service_account_has_more_than_one_ground_truth_row(gcp_ground_truth):
    sa_rows = gcp_ground_truth[gcp_ground_truth["principal_type"] == "service_account"]
    counts = sa_rows["principal_ref"].value_counts()
    assert (counts == 1).all(), f"SAs with more than one ground-truth row: {counts[counts > 1].to_dict()}"
