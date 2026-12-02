"""
Tests for the legit AWS admin cohort's narrow grant (see
docs/SPEC-legit-admin-measurability.md): 5 of the 6 clean holders of
platform-admins hold exactly one non-admin narrow policy next to the group
grant; the sixth (the bridge-pinned employee) is deliberately unchanged.

These cover the roster and AWS activity only. Nothing here builds GCP
activity.
"""

import dataclasses
import json
from importlib import resources

import pytest

from identity_fixtures import load_ground_truth, load_roster
from identity_fixtures.generation import DEFAULT_SEED, build_activity, build_roster
from identity_fixtures.generation.roster import (
    BRIDGE_PINNED_EMPLOYEE_ID,
    LEGIT_ADMIN_NARROW_GRANT_BY_ROLE,
)

# The two names ciem-engine classes as admin-level by name; a converted
# legit admin must no longer hold either.
ADMIN_ADJACENT = {"IAMAdminScopedPolicy", "SecurityToolingPolicy"}


@pytest.fixture(scope="module")
def built():
    employees, identity_map_rows = build_roster(seed=DEFAULT_SEED)
    return employees, identity_map_rows


@pytest.fixture(scope="module")
def cohort(built):
    """The eval's derivation: clean holders of platform-admins."""
    employees, _ = built
    return [
        e for e in employees
        if "platform-admins" in e.aws_iam_groups and e.case_type == "clean"
    ]


def test_cohort_is_still_six(cohort):
    assert len(cohort) == 6


def test_converted_set_is_the_legit_cohort_minus_the_held_back_id(cohort):
    cohort_ids = {e.employee_id for e in cohort}
    converted = {
        e.employee_id for e in cohort
        if not (set(e.aws_iam_policies) & ADMIN_ADJACENT)
    }
    assert BRIDGE_PINNED_EMPLOYEE_ID in cohort_ids
    assert len(converted) == 5
    assert converted == cohort_ids - {BRIDGE_PINNED_EMPLOYEE_ID}


def test_held_back_employee_keeps_its_admin_adjacent_policy(cohort):
    held = next(e for e in cohort if e.employee_id == BRIDGE_PINNED_EMPLOYEE_ID)
    assert held.aws_iam_groups == ["platform-admins"]
    assert set(held.aws_iam_policies) & ADMIN_ADJACENT


def test_each_converted_row_holds_platform_admins_plus_exactly_one_mapped_policy(cohort):
    converted = [e for e in cohort if e.employee_id != BRIDGE_PINNED_EMPLOYEE_ID]
    assert len(converted) == 5
    for e in converted:
        assert e.aws_iam_groups == ["platform-admins"], e.employee_id
        assert e.aws_iam_policies == [LEGIT_ADMIN_NARROW_GRANT_BY_ROLE[e.role_title]], e.employee_id
        assert e.case_type == "clean"


def test_mapped_policies_are_not_admin_adjacent():
    assert not (set(LEGIT_ADMIN_NARROW_GRANT_BY_ROLE.values()) & ADMIN_ADJACENT)


def test_no_converted_id_appears_in_identity_bridge_json(cohort):
    text = (
        resources.files("identity_fixtures") / "data" / "identity_bridge.json"
    ).read_text(encoding="utf-8")
    json.loads(text)  # the file is real JSON, not just a string to search
    converted_ids = [e.employee_id for e in cohort if e.employee_id != BRIDGE_PINNED_EMPLOYEE_ID]
    assert len(converted_ids) == 5
    for emp_id in converted_ids:
        assert emp_id not in text, f"{emp_id} is converted but referenced by identity_bridge.json"


def test_two_builds_with_the_same_seed_are_equal():
    """Roster, identity_map rows and AWS activity only -- GCP activity is
    deliberately not part of this check."""
    emp_a, map_a = build_roster(seed=DEFAULT_SEED)
    emp_b, map_b = build_roster(seed=DEFAULT_SEED)
    assert [dataclasses.asdict(e) for e in emp_a] == [dataclasses.asdict(e) for e in emp_b]
    assert map_a == map_b
    assert build_activity(emp_a, seed=DEFAULT_SEED) == build_activity(emp_b, seed=DEFAULT_SEED)


def test_committed_roster_matches_the_generator_for_groups_and_policies(built):
    employees, _ = built
    roster = load_roster().set_index("employee_id")
    for e in employees:
        row = roster.loc[e.employee_id]
        assert (row["aws_iam_groups"] if isinstance(row["aws_iam_groups"], str) else "") == ";".join(e.aws_iam_groups)
        assert (row["aws_iam_policies"] if isinstance(row["aws_iam_policies"], str) else "") == ";".join(e.aws_iam_policies)


def test_every_cohort_member_is_labelled_clean_in_ground_truth(cohort):
    gt = load_ground_truth().set_index("employee_id")
    for e in cohort:
        assert gt.loc[e.employee_id, "case_type"] == "clean"
