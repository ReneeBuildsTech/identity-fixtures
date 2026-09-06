"""
loaders.py -- public API for consuming the packaged fixture data.

    from identity_fixtures import load_roster, load_activity

Ground truth is exposed separately and deliberately -- see load_ground_truth's
docstring before wiring it into anything that's supposed to be doing real
detection.
"""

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
