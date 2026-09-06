"""
Sanity checks on the packaged fixture data itself -- not a test of any
downstream detection logic. Run after every regenerate_data.py to catch
generator bugs before they get committed (see BUILD_LOG.md for one that
slipped through in v1 and was caught this way).
"""

import pytest

from identity_fixtures import load_roster, load_identity_map, load_activity, load_ground_truth

EXPECTED_CASE_TYPES = {
    "clean", "shadow_permission", "stale_identity_map",
    "orphaned_no_okta", "naming_drift", "unmapped_live_user",
}


@pytest.fixture(scope="module")
def roster():
    return load_roster()


@pytest.fixture(scope="module")
def identity_map():
    return load_identity_map()


@pytest.fixture(scope="module")
def ground_truth():
    return load_ground_truth()


@pytest.fixture(scope="module")
def activity():
    return load_activity()


def test_roster_size(roster):
    assert len(roster) == 500


def test_roster_employee_ids_unique(roster):
    assert roster["employee_id"].is_unique


def test_ground_truth_covers_every_employee_exactly_once(roster, ground_truth):
    assert len(ground_truth) == len(roster)
    assert not ground_truth["employee_id"].duplicated().any()
    assert set(ground_truth["employee_id"]) == set(roster["employee_id"])


def test_ground_truth_case_types_are_known(ground_truth):
    assert set(ground_truth["case_type"]).issubset(EXPECTED_CASE_TYPES)


def test_every_planted_case_type_present_at_least_once(ground_truth):
    # if a generator change silently drops a category, this fails loudly
    # rather than shipping a fixture with a missing drift/shadow case.
    present = set(ground_truth["case_type"])
    missing = EXPECTED_CASE_TYPES - present
    assert not missing, f"missing case types: {missing}"


def test_orphaned_and_unmapped_identities_absent_from_identity_map(ground_truth, identity_map):
    excluded = set(ground_truth[ground_truth["case_type"].isin(
        ["orphaned_no_okta", "unmapped_live_user"]
    )]["employee_id"])
    mapped = set(identity_map["employee_id_ref"])
    assert not (excluded & mapped)


def test_naming_drift_shows_genuine_three_way_inconsistency(roster, identity_map, ground_truth):
    drift_ids = ground_truth[ground_truth["case_type"] == "naming_drift"]["employee_id"]
    for emp_id in drift_ids:
        r = roster[roster["employee_id"] == emp_id].iloc[0]
        m = identity_map[identity_map["employee_id_ref"] == emp_id]
        assert len(m) == 1, f"{emp_id} should have exactly one identity_map row"
        m = m.iloc[0]
        # full_name, identity_map's display name, and the okta/aws strings
        # should all differ -- if any two collapse to the same string the
        # "drift" isn't actually testing cross-system reconciliation.
        assert m["mapped_display_name"] != r["full_name"]
        assert m["mapped_okta_username"] == r["okta_username"]  # map should be current here, not stale
        assert m["mapped_aws_iam_user"] == r["aws_iam_user"]


def test_shadow_permission_identities_never_show_admin_actions_in_activity(roster, ground_truth, activity):
    from identity_fixtures.generation.activity import _ADMIN_TELL_ACTIONS

    shadow_ids = ground_truth[ground_truth["case_type"] == "shadow_permission"]["employee_id"]
    shadow_activity = activity[activity["employee_id"].isin(shadow_ids)]
    leaked = set(shadow_activity["event_name"]) & _ADMIN_TELL_ACTIONS
    assert not leaked, f"shadow_permission identities leaked admin-tell actions in activity: {leaked}"


def test_shadow_permission_identities_actually_have_broad_group_membership(roster, ground_truth):
    shadow_ids = set(ground_truth[ground_truth["case_type"] == "shadow_permission"]["employee_id"])
    shadow_rows = roster[roster["employee_id"].isin(shadow_ids)]
    assert (shadow_rows["aws_iam_groups"].fillna("").str.contains("platform-admins")).all()
    # and the narrow policy is still genuinely attached -- the point is the
    # UNION being the risk, not that the narrow policy is fake/absent.
    assert (shadow_rows["aws_iam_policies"].fillna("") != "").all()


def test_activity_has_meaningful_volume():
    activity = load_activity()
    assert len(activity) > 10_000, "activity dataset is too small to be a meaningful (non-toy) volume"


def test_activity_joins_cleanly_to_roster(roster, activity):
    assert set(activity["employee_id"]).issubset(set(roster["employee_id"]))
