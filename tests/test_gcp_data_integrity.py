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

EXPECTED_GCP_CASE_TYPES = {"clean", "gcp_shadowed_binding", "unused_service_account_key"}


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
    # workload-identity SAs have no key at all (secure, clean) -- distinct
    # from a key existing but never used.
    keyless = service_accounts[service_accounts["key_created_date"].isna()]
    assert len(keyless) > 0
    keyless_case_types = gcp_ground_truth[
        gcp_ground_truth["principal_ref"].isin(keyless["sa_id"])
    ]["case_type"]
    assert (keyless_case_types == "clean").all()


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
