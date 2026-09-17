"""
loaders.py -- public API for consuming the packaged fixture data.

    from identity_fixtures import load_roster, load_activity

Ground truth is exposed separately and deliberately -- see load_ground_truth's
docstring before wiring it into anything that's supposed to be doing real
detection.
"""

import json
from importlib import resources
from io import BytesIO, StringIO

import pandas as pd

_DATA_PACKAGE = "identity_fixtures.data"


def _read_csv(filename: str) -> pd.DataFrame:
    raw = resources.files(_DATA_PACKAGE).joinpath(filename).read_bytes()
    return pd.read_csv(StringIO(raw.decode("utf-8")))


def load_roster() -> pd.DataFrame:
    """The ~500-employee HR-source-of-truth roster, including each
    identity's Okta and AWS IAM linkage fields as recorded by HR/IT --
    this is the 'what the org thinks is true' view, drift and all."""
    return _read_csv("roster.csv")


def load_identity_map() -> pd.DataFrame:
    """The separate identity-reconciliation table (HR/Okta/AWS username
    cross-reference), analogous to MIG's identity_map.json. Deliberately
    incomplete (see load_ground_truth: unmapped_live_user) and in places
    deliberately stale (stale_identity_map) -- reconciliation logic should
    not assume every live identity has a row here, or that every row here
    is still accurate."""
    return _read_csv("identity_map.csv")


def load_activity() -> pd.DataFrame:
    """CloudTrail-style activity events, one row per event, for every
    AWS-eligible identity in the roster, over a 180-day window. Joins to
    load_roster() on employee_id."""
    raw = resources.files(_DATA_PACKAGE).joinpath("activity.parquet").read_bytes()
    return pd.read_parquet(BytesIO(raw))


def load_ground_truth() -> pd.DataFrame:
    """The answer key: employee_id -> case_type -> notes, for every
    deliberately-planted drift/shadow case (and 'clean' for everyone else).

    This is for SCORING a detection engine's output or for supervised
    model training labels -- it is not meant to be joined into whatever
    features/inputs a detection pipeline consumes. If your engine reads
    this file to decide what to flag, it isn't detecting anything; it's
    reading the answer key. Keep it on the evaluation side of the wall.
    """
    return _read_csv("ground_truth.csv")


def load_gcp_iam_bindings() -> pd.DataFrame:
    """GCP IAM role bindings for both human identities (principal_ref is
    an employee_id, joins to load_roster()) and service accounts
    (principal_ref is a sa_id, joins to load_gcp_service_accounts()).
    hierarchy_level/hierarchy_id record WHERE in the org -> folder ->
    project hierarchy each binding lives -- real GCP IAM inherits
    permissions down this hierarchy, which is what makes a narrow
    project-level binding shadowable by a broader folder/org-level one."""
    return _read_csv("gcp_iam_bindings.csv")


def load_gcp_service_accounts() -> pd.DataFrame:
    """Synthetic GCP service accounts (non-human identities) -- no
    department/manager/hire_date the way roster.csv's employees have,
    so they're their own table rather than forced into roster.csv's
    shape. key_created_date/key_last_used_date are None for a service
    account using workload identity federation (no long-lived key to go
    stale) -- distinct from key_last_used_date being None while
    key_created_date is set, which means a live key nobody has used
    (see load_gcp_ground_truth's unused_service_account_key case)."""
    return _read_csv("gcp_service_accounts.csv")


def load_gcp_activity() -> pd.DataFrame:
    """GCP audit-log-style activity, scoped to Admin-Activity-equivalent
    events only (IAM policy changes for humans; routine real-permission
    usage for service accounts, which is what determines whether a key
    is actually being used) -- see generation/gcp_activity.py's
    docstring for why this is narrower in scope than load_activity()'s
    full CloudTrail-style log."""
    raw = resources.files(_DATA_PACKAGE).joinpath("gcp_activity.parquet").read_bytes()
    return pd.read_parquet(BytesIO(raw))


def load_gcp_ground_truth() -> pd.DataFrame:
    """The GCP-side answer key: principal_ref (employee_id or sa_id) ->
    principal_type -> case_type -> notes. Same evaluation-side-of-the-wall
    rule as load_ground_truth() -- covers only GCP-eligible principals
    (identities with at least one gcp_iam_bindings row), not every
    employee in the roster."""
    return _read_csv("gcp_ground_truth.csv")


def load_identity_bridge() -> dict:
    """The real, committed declared identity-alias bridge between MIG's
    real (sanitized) identity_map.json identities, this package's own
    synthetic roster/service-account population, and any registered
    real external non-human identity (see the returned dict's
    "nhi_registry" section -- currently one real entry, zero-trust-mcp's
    "claude-code").

    Every "bridges" row is a DECLARED alias for cross-project
    correlation testing, never a discovered/inferred identity match --
    see the returned dict's own top-level "_description" key, which
    says the same thing and should be treated as authoritative.

    A real packaging correction, not the original shape: this file
    shipped for one prior session as a bare repo-root bridge/
    directory, readable only by accident of an editable/source-checkout
    install (identity_fixtures.__file__ happening to resolve into a
    live source tree a sibling bridge/ directory could be found next
    to). A real, documented consumer (ciem-engine) correctly flagged
    that this would silently fail against this package's own real,
    documented distribution mechanism (`pip install git+https://...`),
    which only ever vendors this package's own data (see
    pyproject.toml's package-data declaration) -- never a repo-root
    directory outside it. The file itself is unchanged content-wise;
    only its location and how it's loaded changed."""
    raw = resources.files(_DATA_PACKAGE).joinpath("identity_bridge.json").read_bytes()
    return json.loads(raw.decode("utf-8"))
