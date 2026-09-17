"""
gcp_roster.py -- GCP IAM bindings for human identities (reusing the same
Employee roster/employee_id built by roster.py, not a parallel roster)
plus a small fleet of synthetic GCP service accounts (a resource type
with no AWS-side analog in this fixture -- no department/manager/hire_date,
so it doesn't fit Employee's shape at all).

Three GCP-native planted cases, chosen deliberately over forcing every
AWS case type onto GCP (naming_drift/stale_identity_map/
orphaned_no_okta/unmapped_live_user are about HR/Okta/AWS-username
reconciliation, a different problem than IAM entitlement, and GCP
principals don't have a separate "GCP username" to drift from the way
Okta/AWS usernames do):

1. `gcp_shadowed_binding` -- a narrow PROJECT-level role binding that
   looks sufficient on its own, but the same principal also holds a
   broader FOLDER- or ORG-level role binding that unconditionally
   supersedes it via GCP's real resource-hierarchy IAM inheritance
   (permissions flow down org -> folder -> project -> resource). The
   direct GCP-native analog of the AWS side's group-shadowing case.
2. `unused_service_account_key` -- a service account key that exists but
   is never exercised in the activity window at all.
3. `orphaned_service_account` -- a service account that exists in
   gcp_service_accounts.csv but holds zero rows in gcp_iam_bindings.csv
   at all: a real-world shape (a leftover/decommissioned/never-granted
   account) that neither of the two case types above actually models --
   `unused_service_account_key` is about a live, bound key nobody
   exercises, a fundamentally different problem from never having been
   granted any access in the first place. Deliberately scoped to
   bindings only, not a stale-mapping variant: GCP has no
   identity_map.csv-equivalent linking a service account to an owner or
   a "last verified" record the way the AWS side's stale_identity_map
   case needs, and inventing one from scratch here wouldn't be grounded
   in anything this fixture already has. See docs/SCHEMA.md for the
   full rationale (this gap is why `identity-fixtures`' identity bridge
   had to alias MIG's real `orphan-svc` to an *approximate*
   `unused_service_account_key` match -- no planted case modeled its
   real shape until now).

A small "legit broad access" cohort (same trick as roster.py's
apply_legit_admin_cohort -- stays case_type "clean", not a new category)
also holds a folder/org-level broad role, so "never uses the broad
grant" isn't a free tell for the shadow cases here either.
"""

import random
from dataclasses import dataclass
from datetime import date, timedelta

from .gcp_hierarchy import ORG_ID, PROJECTS
from .gcp_roles import GCP_ROLE_CATALOG
from .roster import DATA_ASOF_DATE, Employee

# role_title -> (narrow project-scoped role, project_id) an identity in
# that role is assigned by default if GCP-eligible.
GCP_ELIGIBLE_NARROW_BINDING: dict[str, tuple[str, str]] = {
    "Software Engineer": ("roles/storage.objectViewer", "eng-prod-5f2a1"),
    "Senior Software Engineer": ("roles/storage.objectViewer", "eng-prod-5f2a1"),
    "Staff Software Engineer": ("roles/storage.objectAdmin", "eng-prod-5f2a1"),
    "Engineering Manager": ("roles/storage.objectViewer", "eng-prod-5f2a1"),
    "Site Reliability Engineer": ("roles/compute.instanceAdmin.v1", "eng-prod-5f2a1"),
    "DevOps Engineer": ("roles/compute.instanceAdmin.v1", "eng-prod-5f2a1"),
    "QA Engineer": ("roles/storage.objectViewer", "eng-staging-9c3d2"),
    "Financial Analyst": ("roles/bigquery.dataViewer", "finance-reporting-7b1e4"),
    "Controller": ("roles/bigquery.dataViewer", "finance-reporting-7b1e4"),
    "Accountant": ("roles/bigquery.dataViewer", "finance-reporting-7b1e4"),
    "Security Engineer": ("roles/logging.viewer", "shared-security-4a6c1"),
    "SecOps Analyst": ("roles/logging.viewer", "shared-logging-2d9f8"),
    "IAM Administrator": ("roles/iam.serviceAccountUser", "shared-security-4a6c1"),
    "Security Manager": ("roles/logging.viewer", "shared-security-4a6c1"),
    "Chief Information Security Officer": ("roles/logging.viewer", "shared-security-4a6c1"),
    "Chief Technology Officer": ("roles/compute.viewer", "eng-prod-5f2a1"),
    "VP Engineering": ("roles/compute.viewer", "eng-prod-5f2a1"),
}

# Roles excluded from the shadow-case candidate pool -- these people are
# expected to plausibly need broad access as part of their real job, same
# exclusion pattern as roster.py's apply_shadow_permission_cases.
SECURITY_ADJACENT_ROLES = {
    "Security Engineer", "SecOps Analyst", "IAM Administrator",
    "Security Manager", "Chief Information Security Officer",
}

_FOLDER_BY_PROJECT = {p.hierarchy_id: p.folder_id for p in PROJECTS}


@dataclass
class GcpBinding:
    binding_id: str
    principal_type: str  # "user" | "service_account"
    principal_ref: str  # employee_id or sa_id
    role: str
    hierarchy_level: str  # "organization" | "folder" | "project"
    hierarchy_id: str


@dataclass
class ServiceAccount:
    sa_id: str
    display_name: str
    project_id: str
    purpose: str
    status: str
    created_date: date
    key_created_date: date | None = None
    key_last_used_date: date | None = None
    case_type: str = "clean"
    case_notes: str = ""


def build_gcp_bindings_for_humans(
    employees: list[Employee], seed: int
) -> tuple[list[GcpBinding], list[dict], set[str], set[str]]:
    """Returns (bindings, ground_truth_rows, shadow_employee_ids,
    legit_broad_employee_ids) -- the last two are handed to
    gcp_activity.py so admin-tell activity generation doesn't have to
    re-derive them from ground_truth_rows (which stays answer-key-only)."""
    rng = random.Random(seed + 10)
    bindings: list[GcpBinding] = []
    ground_truth_rows: list[dict] = []
    binding_counter = 0

    def next_binding_id() -> str:
        nonlocal binding_counter
        binding_counter += 1
        return f"GBIND{binding_counter:04d}"

    eligible = [
        e for e in employees
        if e.role_title in GCP_ELIGIBLE_NARROW_BINDING and e.employment_status == "active"
    ]

    for emp in eligible:
        role, project_id = GCP_ELIGIBLE_NARROW_BINDING[emp.role_title]
        assert role in GCP_ROLE_CATALOG, f"{role!r} missing from GCP_ROLE_CATALOG"
        bindings.append(GcpBinding(
            binding_id=next_binding_id(),
            principal_type="user",
            principal_ref=emp.employee_id,
            role=role,
            hierarchy_level="project",
            hierarchy_id=project_id,
        ))

    shadow_candidates = [e for e in eligible if e.role_title not in SECURITY_ADJACENT_ROLES]
    shadow_targets = rng.sample(shadow_candidates, k=min(15, len(shadow_candidates)))
    for emp in shadow_targets:
        folder_id = _FOLDER_BY_PROJECT[GCP_ELIGIBLE_NARROW_BINDING[emp.role_title][1]]
        bindings.append(GcpBinding(
            binding_id=next_binding_id(),
            principal_type="user",
            principal_ref=emp.employee_id,
            role="roles/editor",
            hierarchy_level="folder",
            hierarchy_id=folder_id,
        ))
        narrow_role = GCP_ELIGIBLE_NARROW_BINDING[emp.role_title][0]
        ground_truth_rows.append({
            "principal_ref": emp.employee_id,
            "principal_type": "user",
            "case_type": "gcp_shadowed_binding",
            "notes": (
                f"Narrow project-level binding ({narrow_role} on "
                f"{GCP_ELIGIBLE_NARROW_BINDING[emp.role_title][1]}) looks sufficient on its "
                f"own, but a folder-level roles/editor binding on {folder_id} "
                f"unconditionally supersedes it via GCP's real IAM hierarchy "
                f"inheritance (org -> folder -> project). Only detectable via "
                f"effective-permission computation across the resource "
                f"hierarchy, not by reading the project-level binding alone."
            ),
        })

    legit_broad_candidates = [
        e for e in eligible
        if e.role_title in SECURITY_ADJACENT_ROLES
        and e.employee_id not in {t.employee_id for t in shadow_targets}
    ]
    legit_broad_targets = rng.sample(legit_broad_candidates, k=min(5, len(legit_broad_candidates)))
    for emp in legit_broad_targets:
        bindings.append(GcpBinding(
            binding_id=next_binding_id(),
            principal_type="user",
            principal_ref=emp.employee_id,
            role="roles/iam.securityAdmin",
            hierarchy_level="organization",
            hierarchy_id=ORG_ID,
        ))
        # case_type stays "clean" -- sanctioned broad access, not a finding.

    shadow_ids = {e.employee_id for e in shadow_targets}
    legit_broad_ids = {e.employee_id for e in legit_broad_targets}
    for emp in eligible:
        if emp.employee_id in shadow_ids:
            continue
        ground_truth_rows.append({
            "principal_ref": emp.employee_id,
            "principal_type": "user",
            "case_type": "clean",
            "notes": "",
        })

    return bindings, ground_truth_rows, shadow_ids, legit_broad_ids


SERVICE_ACCOUNT_DEFS = [
    # (name_slug, project_id, display_name, purpose)
    ("cicd-deploy", "eng-prod-5f2a1", "CI/CD Deploy Automation", "Deploys build artifacts to Engineering Prod"),
    ("data-etl", "finance-reporting-7b1e4", "Finance ETL Pipeline", "Nightly ETL job loading BigQuery finance tables"),
    ("monitoring-collector", "shared-logging-2d9f8", "Monitoring Log Collector", "Forwards infra logs to central logging project"),
    ("staging-batch-job", "eng-staging-9c3d2", "Staging Batch Job", "One-off batch job set up during a staging migration"),
    ("legacy-report-export", "finance-reporting-7b1e4", "Legacy Report Exporter", "Old scheduled export job, superseded by data-etl"),
    ("infra-provisioner", "eng-prod-5f2a1", "Infra Provisioner", "Terraform-driven infra provisioning in Engineering Prod"),
    ("security-scanner", "shared-security-4a6c1", "Security Scanner", "Periodic vulnerability scanning across shared services"),
    ("backup-archiver", "shared-logging-2d9f8", "Backup Archiver", "Archives logging exports to cold storage"),
    ("qa-test-runner", "eng-staging-9c3d2", "QA Test Runner", "Runs integration tests against staging"),
    ("finance-adhoc-export", "finance-reporting-7b1e4", "Finance Ad-hoc Export", "One-time export requested for an audit, never cleaned up"),
    ("workload-identity-eng", "eng-prod-5f2a1", "Workload Identity Federated Service", "Uses workload identity federation, no long-lived key"),
    ("workload-identity-finance", "finance-reporting-7b1e4", "Workload Identity Federated Service", "Uses workload identity federation, no long-lived key"),
    # orphaned_service_account cases (session: GCP orphaned-SA case type)
    # -- these 8 are NEW, additive service accounts; none of the 12
    # above are touched or reclassified. Each gets zero rows in
    # gcp_iam_bindings.csv -- see build_gcp_service_accounts()'s
    # binding-skip logic below.
    ("old-migration-runner", "eng-staging-9c3d2", "Old Migration Runner", "One-off SA created for a 2024 staging migration; its binding was revoked after cutover but the account itself was never deleted"),
    ("decommissioned-etl", "finance-reporting-7b1e4", "Decommissioned ETL Job", "Replaced by data-etl in 2025; its project-level binding was revoked during the cutover, account left in place"),
    ("poc-ml-pipeline", "eng-prod-5f2a1", "ML Pipeline Proof of Concept", "Created for a machine-learning proof of concept that was shelved before launch; never granted a role"),
    ("former-vendor-integration", "shared-security-4a6c1", "Former Vendor Integration", "Provisioned for a third-party security vendor integration that was cancelled before go-live; never granted a role"),
    ("abandoned-log-forwarder", "shared-logging-2d9f8", "Abandoned Log Forwarder", "A second log-forwarding SA created during an infra migration, superseded by monitoring-collector before it was ever bound to a role"),
    ("test-automation-old", "eng-staging-9c3d2", "Old Test Automation Runner", "Predecessor to qa-test-runner; its project-level binding was removed during a permissions cleanup and never re-granted"),
    ("deprecated-billing-export", "finance-reporting-7b1e4", "Deprecated Billing Export", "Created for a billing-export project cancelled after a scoping review; never granted a role"),
    ("unused-devops-tooling", "eng-prod-5f2a1", "Unused DevOps Tooling", "Provisioned ahead of a DevOps tooling rollout that was deprioritized; account exists, binding was never created"),
]

# service accounts whose key is planted as unused (case_type applied below)
UNUSED_KEY_SA_NAMES = {
    "staging-batch-job", "legacy-report-export", "finance-adhoc-export",
    "backup-archiver", "security-scanner",
}
# service accounts using workload identity federation -- no key at all,
# genuinely secure, not a finding (distinct from "key exists but unused").
KEYLESS_SA_NAMES = {"workload-identity-eng", "workload-identity-finance"}
# service accounts planted with zero live IAM bindings -- see this
# module's own docstring on why this is a genuinely distinct case type
# from unused_service_account_key, not a variant of it. Also keyless:
# an account nobody bound to any role also very plausibly never had a
# key minted for it either, and keeping these keyless guarantees they
# can never be mistaken for an unused_service_account_key candidate at
# the data level (not just at the ground-truth-label level) -- a real
# key-usage detector would never even consider them.
ORPHANED_SA_NAMES = {
    "old-migration-runner", "decommissioned-etl", "poc-ml-pipeline",
    "former-vendor-integration", "abandoned-log-forwarder",
    "test-automation-old", "deprecated-billing-export", "unused-devops-tooling",
}


def build_gcp_service_accounts(seed: int) -> tuple[list[ServiceAccount], list[GcpBinding], list[dict]]:
    rng = random.Random(seed + 11)
    service_accounts: list[ServiceAccount] = []
    bindings: list[GcpBinding] = []
    ground_truth_rows: list[dict] = []
    binding_counter = 0

    def next_binding_id() -> str:
        nonlocal binding_counter
        binding_counter += 1
        return f"GBINDSA{binding_counter:04d}"

    for name_slug, project_id, display_name, purpose in SERVICE_ACCOUNT_DEFS:
        sa_id = f"sa-{name_slug}@{project_id}.iam.gserviceaccount.com"
        created_date = DATA_ASOF_DATE - timedelta(days=rng.randint(180, 900))

        if name_slug in KEYLESS_SA_NAMES:
            key_created_date = None
            key_last_used_date = None
            case_type = "clean"
            notes = "Uses workload identity federation -- no long-lived key exists to go stale."
        elif name_slug in UNUSED_KEY_SA_NAMES:
            key_created_date = created_date + timedelta(days=rng.randint(1, 10))
            key_last_used_date = None
            case_type = "unused_service_account_key"
            notes = (
                f"Key created {key_created_date.isoformat()} but never exercised in the "
                f"activity window -- a live credential nobody is using."
            )
        elif name_slug in ORPHANED_SA_NAMES:
            key_created_date = None
            key_last_used_date = None
            case_type = "orphaned_service_account"
            notes = f"Exists with zero live IAM bindings -- {purpose.lower()}."
        else:
            key_created_date = created_date + timedelta(days=rng.randint(1, 10))
            key_last_used_date = None  # filled in once activity is generated
            case_type = "clean"
            notes = ""

        sa = ServiceAccount(
            sa_id=sa_id,
            display_name=display_name,
            project_id=project_id,
            purpose=purpose,
            status="active",
            created_date=created_date,
            key_created_date=key_created_date,
            key_last_used_date=key_last_used_date,
            case_type=case_type,
            case_notes=notes,
        )
        service_accounts.append(sa)

        # orphaned_service_account is defined BY having zero live
        # bindings -- the one deliberate skip of this loop's normal
        # "every SA gets a project-level binding" behavior. Everything
        # else (including unused_service_account_key SAs, which do
        # have a real, bound, simply-unexercised key) still gets one.
        if name_slug not in ORPHANED_SA_NAMES:
            role = "roles/storage.objectAdmin" if "backup" in name_slug or "cicd" in name_slug or "infra" in name_slug else (
                "roles/bigquery.dataViewer" if "finance" in project_id or "etl" in name_slug or "export" in name_slug else
                "roles/logging.viewer" if "logging" in project_id or "monitoring" in name_slug or "security" in name_slug else
                "roles/storage.objectViewer"
            )
            assert role in GCP_ROLE_CATALOG, f"{role!r} missing from GCP_ROLE_CATALOG"
            bindings.append(GcpBinding(
                binding_id=next_binding_id(),
                principal_type="service_account",
                principal_ref=sa_id,
                role=role,
                hierarchy_level="project",
                hierarchy_id=project_id,
            ))

        ground_truth_rows.append({
            "principal_ref": sa_id,
            "principal_type": "service_account",
            "case_type": case_type,
            "notes": notes,
        })

    return service_accounts, bindings, ground_truth_rows
