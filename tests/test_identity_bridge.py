"""
test_identity_bridge.py -- validates bridge/identity_bridge.json, the
declared identity-alias bridge between MIG's real (sanitized)
identity_map.json, this repo's own synthetic roster/service-account
population, and zero-trust-mcp's real claude-code agent identity.

Every check below loads REAL sources (MIG's real identity_map.json off
disk, this repo's real load_roster()/load_gcp_service_accounts()) and
asserts the bridge's references actually resolve against them -- not
hardcoded expected values, which would validate nothing about whether
the bridge stayed in sync with its real sources.

This is a DECLARED alias mechanism, not a discovered/inferred identity
match -- see bridge/identity_bridge.json's own top-level "_description"
and BUILD_LOG.md for why. These tests confirm the declared references
are real and resolvable, not that they represent a genuine real-world
identity match (they don't, and never claim to).
"""

import copy
import json
from pathlib import Path

import pytest

from identity_fixtures import load_gcp_service_accounts, load_roster

BRIDGE_PATH = Path(__file__).resolve().parents[1] / "bridge" / "identity_bridge.json"
MIG_IDENTITY_MAP_PATH = Path("/home/user/multicloud-identity-governance-NEW/config/identity_map.json")

pytestmark = pytest.mark.skipif(
    not MIG_IDENTITY_MAP_PATH.exists(),
    reason=(
        "MIG's real identity_map.json isn't present at its known local path on this "
        "host -- these tests validate a real cross-repo reference, not a vendored copy, "
        "so they can't run meaningfully without the sibling repo checked out."
    ),
)


def _load_bridge() -> dict:
    with open(BRIDGE_PATH) as f:
        return json.load(f)


def _load_mig_identities() -> set[str]:
    with open(MIG_IDENTITY_MAP_PATH) as f:
        return set(json.load(f).keys())


def validate_bridge(bridge: dict, mig_ids: set[str], fixture_employee_ids: set[str], fixture_sa_ids: set[str]) -> None:
    """Raises AssertionError on the first real problem found. Shared by
    the real-file test (should pass) and the deliberately-corrupted
    test (should fail) below, so both exercise the identical check --
    proving the check itself actually rejects a bad reference, not
    just that the real file happens to look fine."""
    rows = bridge["bridges"]
    seen_mig_ids = set()

    for row in rows:
        for field in ("bridge_id", "mig_identity", "identity_class", "match_quality", "rationale"):
            assert row.get(field), f"{row.get('bridge_id', '<unknown>')}: {field!r} must be non-empty"

        assert row["mig_identity"] in mig_ids, (
            f"{row['bridge_id']}: mig_identity {row['mig_identity']!r} is not a real key "
            f"in MIG's identity_map.json"
        )
        seen_mig_ids.add(row["mig_identity"])

        if row.get("fixture_identity") is not None:
            assert row["fixture_identity"] in fixture_employee_ids, (
                f"{row['bridge_id']}: fixture_identity {row['fixture_identity']!r} is not a real "
                f"employee_id in identity-fixtures' roster"
            )

        if row.get("nhi_identity") is not None:
            assert row["nhi_identity"] in fixture_sa_ids, (
                f"{row['bridge_id']}: nhi_identity {row['nhi_identity']!r} is not a real sa_id "
                f"in identity-fixtures' gcp_service_accounts"
            )

        assert row.get("fixture_identity") or row.get("nhi_identity"), (
            f"{row['bridge_id']}: must reference at least one real identity "
            f"(fixture_identity or nhi_identity)"
        )

        assert row["identity_class"] in ("human", "service_account", "ai_agent")
        assert row["match_quality"] in ("exact", "approximate")

    assert seen_mig_ids == mig_ids, (
        f"bridge covers {seen_mig_ids} but MIG's real identity_map.json has {mig_ids} -- "
        f"missing: {mig_ids - seen_mig_ids}, extra/stale: {seen_mig_ids - mig_ids}"
    )


@pytest.fixture(scope="module")
def mig_ids():
    return _load_mig_identities()


@pytest.fixture(scope="module")
def fixture_employee_ids():
    return set(load_roster()["employee_id"])


@pytest.fixture(scope="module")
def fixture_sa_ids():
    return set(load_gcp_service_accounts()["sa_id"])


@pytest.fixture(scope="module")
def bridge():
    return _load_bridge()


def test_real_bridge_file_is_valid(bridge, mig_ids, fixture_employee_ids, fixture_sa_ids):
    validate_bridge(bridge, mig_ids, fixture_employee_ids, fixture_sa_ids)


def test_all_five_mig_identities_covered(bridge, mig_ids):
    assert len(mig_ids) == 5, f"expected MIG's real identity_map.json to have 5 identities, found {len(mig_ids)}"
    covered = {row["mig_identity"] for row in bridge["bridges"]}
    assert covered == mig_ids


def test_every_rationale_is_specific_not_reused_boilerplate(bridge):
    rationales = [row["rationale"] for row in bridge["bridges"]]
    assert all(len(r) > 40 for r in rationales), "a rationale this short is almost certainly boilerplate"
    # Exact-duplicate text across rows would mean at least one row's
    # rationale doesn't actually explain that row's specific reasoning.
    assert len(set(rationales)) == len(rationales), "no two rows may share identical rationale text verbatim"


def test_validator_genuinely_fails_on_a_bridge_row_with_a_nonexistent_fixture_identity(
    bridge, mig_ids, fixture_employee_ids, fixture_sa_ids
):
    # Proves the validator actually rejects a bad reference -- not just
    # an assertion that it "should" -- by mutating a real copy of the
    # bridge and confirming validate_bridge() raises.
    corrupted = copy.deepcopy(bridge)
    corrupted["bridges"][0]["fixture_identity"] = "EMP9999"  # does not exist in roster.csv
    assert "EMP9999" not in fixture_employee_ids  # sanity: confirm the fixture really doesn't exist

    with pytest.raises(AssertionError, match="EMP9999"):
        validate_bridge(corrupted, mig_ids, fixture_employee_ids, fixture_sa_ids)


def test_validator_genuinely_fails_on_a_bridge_row_with_a_nonexistent_nhi_identity(
    bridge, mig_ids, fixture_employee_ids, fixture_sa_ids
):
    corrupted = copy.deepcopy(bridge)
    corrupted["bridges"][4]["nhi_identity"] = "sa-does-not-exist@nowhere.iam.gserviceaccount.com"
    assert corrupted["bridges"][4]["mig_identity"] == "orphan-svc"  # confirm we mutated the right row
    assert corrupted["bridges"][4]["nhi_identity"] not in fixture_sa_ids

    with pytest.raises(AssertionError, match="sa-does-not-exist"):
        validate_bridge(corrupted, mig_ids, fixture_employee_ids, fixture_sa_ids)


def test_validator_genuinely_fails_when_a_mig_identity_is_missing_entirely(
    bridge, mig_ids, fixture_employee_ids, fixture_sa_ids
):
    corrupted = copy.deepcopy(bridge)
    corrupted["bridges"] = [row for row in corrupted["bridges"] if row["mig_identity"] != "orphan-svc"]

    with pytest.raises(AssertionError, match="orphan-svc"):
        validate_bridge(corrupted, mig_ids, fixture_employee_ids, fixture_sa_ids)


def test_orphan_drift_user_is_exact_match_and_orphan_svc_is_approximate(bridge):
    # Spot-checks the two most confident real findings from this
    # session's investigation aren't accidentally mislabeled.
    by_mig_id = {row["mig_identity"]: row for row in bridge["bridges"]}
    assert by_mig_id["orphan-drift-user"]["match_quality"] == "exact"
    assert by_mig_id["orphan-svc"]["match_quality"] == "approximate"
    assert by_mig_id["orphan-svc"]["identity_class"] == "service_account"


def test_guest_eve_and_guest_frank_alias_to_different_fixture_identities(bridge):
    # They're structurally identical in MIG's real data (see the
    # rationale text) -- confirms the bridge still didn't collapse two
    # distinct real MIG identities onto the same fixture row.
    by_mig_id = {row["mig_identity"]: row for row in bridge["bridges"]}
    assert by_mig_id["guest-eve"]["fixture_identity"] != by_mig_id["guest-frank"]["fixture_identity"]


def test_nhi_registry_claude_code_entry_references_real_zero_trust_mcp_path_not_a_copy(bridge):
    entries = bridge["nhi_registry"]["entries"]
    claude_code = next(e for e in entries if e["identity_name"] == "claude-code")
    assert claude_code["principal_type"] == "ai_agent"
    assert claude_code["source_of_truth_ref"].endswith("policy/allowlist.json")
    assert "zero-trust-mcp" in claude_code["source_of_truth_ref"]
    # Must be a reference, not a copy -- no actual policy content (tool
    # names, identities) duplicated into this repo.
    assert "drive_list_files" not in json.dumps(bridge)
    assert "drive_read_file" not in json.dumps(bridge)


def test_gcp_ground_truth_has_no_orphaned_service_account_case_type():
    # Empirically confirms the backlog gap this session documents,
    # rather than trusting docs/SCHEMA.md's prose alone.
    from identity_fixtures import load_gcp_ground_truth

    case_types = set(load_gcp_ground_truth()["case_type"])
    assert case_types == {"clean", "gcp_shadowed_binding", "unused_service_account_key"}
    assert "orphaned_service_account" not in case_types
    assert "unmapped_service_account" not in case_types
