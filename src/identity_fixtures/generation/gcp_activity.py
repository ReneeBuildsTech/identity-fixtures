"""
gcp_activity.py -- synthetic GCP audit-log-style activity, scoped
deliberately narrower than the AWS side's activity.py: **Admin Activity
-equivalent events only** (IAM policy changes, service-account key
lifecycle), not a full data-plane log -- matching what real GCP actually
audit-logs by default (Data Access logs, e.g. object reads, are off by
default in real GCP, so fabricating a full data-plane log here would be
modeling something most real GCP orgs don't even have turned on).

Two activity populations, for two different reasons:

- **Humans**: only ever emit genuine Admin-Activity IAM methods
  (SetIamPolicy, CreateServiceAccountKey, etc.) -- the direct GCP analog
  of AWS activity.py's `_ADMIN_TELL_ACTIONS`. The `gcp_shadowed_binding`
  cohort (see gcp_roster.py) never emits these; the legit-broad-access
  cohort does, sparingly -- same "zero usage isn't a free tell" design as
  the AWS side.
- **Service accounts**: emit routine usage activity using the REAL
  permission their bound role actually grants (see gcp_roles.py's
  GCP_ROLE_CATALOG) -- this is what "was this key ever used" genuinely
  means for the `unused_service_account_key` case, which is a usage
  question, not an IAM-admin-action question. `unused_service_account_key`
  service accounts deliberately emit zero events for the whole window.
"""

import random
from datetime import timedelta

from .activity import _fire_probability, _random_timestamp
from .gcp_roles import GCP_ROLE_CATALOG
from .gcp_roster import GcpBinding, ServiceAccount
from .roster import DATA_ASOF_DATE, Employee

ACTIVITY_WINDOW_DAYS = 180
ACTIVITY_START_DATE = DATA_ASOF_DATE - timedelta(days=ACTIVITY_WINDOW_DAYS)

# Real Cloud Audit Log Admin Activity method names the legit-broad-access
# human cohort occasionally exercises -- mirrors AWS activity.py's
# LEGIT_ADMIN_EXTRA_TEMPLATES (sparse, "rare" frequency).
_HUMAN_ADMIN_TELL_METHODS = (
    "google.iam.admin.v1.SetIamPolicy",
    "google.cloud.resourcemanager.v3.Folders.SetIamPolicy",
)


def _service_account_role(sa_id: str, sa_bindings: list[GcpBinding]) -> str:
    return next(b.role for b in sa_bindings if b.principal_ref == sa_id)


def build_gcp_activity_for_humans(
    employees: list[Employee],
    shadow_employee_ids: set[str],
    legit_broad_employee_ids: set[str],
    seed: int,
) -> list[dict]:
    rng = random.Random(seed + 12)
    event_counter = 0
    events: list[dict] = []
    by_id = {e.employee_id: e for e in employees}

    for employee_id in legit_broad_employee_ids:
        emp = by_id[employee_id]
        d = ACTIVITY_START_DATE
        while d <= DATA_ASOF_DATE:
            for method_name in _HUMAN_ADMIN_TELL_METHODS:
                if rng.random() < _fire_probability("rare", d):
                    event_counter += 1
                    ts = _random_timestamp(rng, d, on_call_flavor=False)
                    events.append({
                        "event_id": f"GEVT{event_counter:06d}",
                        "principal_ref": emp.employee_id,
                        "principal_type": "user",
                        "event_time": ts.isoformat() + "Z",
                        "method_name": method_name,
                        "resource_type": "iam_policy",
                        "resource_id": "folders/445566110022",
                    })
            d += timedelta(days=1)

    assert not (set(shadow_employee_ids) & {e["principal_ref"] for e in events}), (
        "gcp_shadowed_binding identities must never emit admin-tell activity"
    )
    return events


def build_gcp_activity_for_service_accounts(
    service_accounts: list[ServiceAccount], sa_bindings: list[GcpBinding], seed: int
) -> tuple[list[dict], dict[str, str]]:
    """Returns (events, key_last_used_by_sa_id) -- the latter so
    gcp_roster.py's ServiceAccount rows can be updated with the real
    last-used date this activity actually produced, rather than a
    separately-invented one."""
    rng = random.Random(seed + 13)
    event_counter = 0
    events: list[dict] = []
    key_last_used_by_sa_id: dict[str, str] = {}

    for sa in service_accounts:
        if sa.case_type == "unused_service_account_key":
            continue  # deliberately zero activity -- that's the finding
        if sa.case_type == "orphaned_service_account":
            # Zero live bindings means zero real permission to exercise
            # -- there is nothing this account is authorized to do, so
            # there's no role to look up and no real activity to
            # generate. Distinct reason from unused_service_account_key
            # above (a real, bound, simply-unexercised key) but the
            # same "deliberately zero activity" outcome.
            continue

        role = _service_account_role(sa.sa_id, sa_bindings)
        permissions = GCP_ROLE_CATALOG[role]
        method_name = permissions[0] if permissions != ("*",) else "storage.objects.get"

        last_event_time: str | None = None
        d = ACTIVITY_START_DATE
        while d <= DATA_ASOF_DATE:
            if rng.random() < _fire_probability("daily", d):
                event_counter += 1
                ts = _random_timestamp(rng, d, on_call_flavor=False)
                event_time = ts.isoformat() + "Z"
                events.append({
                    "event_id": f"GEVT{event_counter:06d}",
                    "principal_ref": sa.sa_id,
                    "principal_type": "service_account",
                    "event_time": event_time,
                    "method_name": method_name,
                    "resource_type": "project",
                    "resource_id": sa.project_id,
                })
                last_event_time = event_time
            d += timedelta(days=1)

        if last_event_time is not None:
            key_last_used_by_sa_id[sa.sa_id] = last_event_time

    return events, key_last_used_by_sa_id


def build_gcp_activity(
    employees: list[Employee],
    shadow_employee_ids: set[str],
    legit_broad_employee_ids: set[str],
    service_accounts: list[ServiceAccount],
    sa_bindings: list[GcpBinding],
    seed: int,
) -> tuple[list[dict], dict[str, str]]:
    human_events = build_gcp_activity_for_humans(employees, shadow_employee_ids, legit_broad_employee_ids, seed)
    sa_events, key_last_used_by_sa_id = build_gcp_activity_for_service_accounts(service_accounts, sa_bindings, seed)
    all_events = sorted(human_events + sa_events, key=lambda e: e["event_time"])
    return all_events, key_last_used_by_sa_id
