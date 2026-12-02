"""
roster.py -- generates the ~500-employee "FinTech Fictional Corp" roster,
its identity_map reconciliation table, and a ground_truth answer key.

Deliberately seeded (see DEFAULT_SEED) so regeneration is reproducible.
All output is synthetic/fictional -- see README for the fictional-data
disclaimer.
"""

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

from .names import make_name

DEFAULT_SEED = 20260906

COMPANY_START_DATE = date(2018, 3, 1)
DATA_ASOF_DATE = date(2026, 9, 6)

# (department, [(role_title, count), ...])
ORG_STRUCTURE = [
    ("Engineering", [
        ("Software Engineer", 70),
        ("Senior Software Engineer", 35),
        ("Staff Software Engineer", 10),
        ("Engineering Manager", 12),
        ("Site Reliability Engineer", 12),
        ("DevOps Engineer", 6),
        ("QA Engineer", 5),
    ]),
    ("Customer Support", [
        ("Support Agent", 70),
        ("Senior Support Agent", 18),
        ("Support Team Lead", 8),
        ("Support Ops Manager", 4),
    ]),
    ("Finance Ops", [
        ("Accountant", 18),
        ("Financial Analyst", 15),
        ("Payments Ops Specialist", 10),
        ("AP/AR Clerk", 5),
        ("Controller", 2),
    ]),
    ("Risk & Compliance", [
        ("Compliance Analyst", 15),
        ("Risk Analyst", 12),
        ("AML Analyst", 8),
        ("Internal Auditor", 3),
        ("Compliance Officer", 2),
    ]),
    ("Sales", [
        ("Account Executive", 22),
        ("Sales Development Rep", 12),
        ("Sales Manager", 5),
        ("Partnerships Lead", 1),
    ]),
    ("Marketing", [
        ("Content Specialist", 10),
        ("Growth Marketer", 8),
        ("Marketing Manager", 5),
        ("Brand Designer", 2),
    ]),
    ("IT & Security", [
        ("IT Support Specialist", 10),
        ("Security Engineer", 8),
        ("SecOps Analyst", 6),
        ("IAM Administrator", 4),
        ("Security Manager", 2),
    ]),
    ("Product", [
        ("Product Manager", 10),
        ("Product Designer", 6),
        ("UX Researcher", 4),
    ]),
    ("Legal", [
        ("Corporate Counsel", 5),
        ("Paralegal", 6),
        ("Contracts Manager", 4),
    ]),
    ("HR & People", [
        ("HR Business Partner", 8),
        ("Recruiter", 8),
        ("People Ops Coordinator", 4),
    ]),
    ("Executive", [
        ("Chief Executive Officer", 1),
        ("Chief Financial Officer", 1),
        ("Chief Technology Officer", 1),
        ("Chief Operating Officer", 1),
        ("Chief Information Security Officer", 1),
        ("Chief Product Officer", 1),
        ("Chief Risk Officer", 1),
        ("Chief Marketing Officer", 1),
        ("VP Engineering", 1),
        ("VP Sales", 1),
    ]),
]

# Roles that legitimately carry AWS access. Everything not listed here is
# assumed to have Okta-only / internal-tool access, no AWS footprint.
AWS_ELIGIBLE_ROLES = {
    "Software Engineer", "Senior Software Engineer", "Staff Software Engineer",
    "Engineering Manager", "Site Reliability Engineer", "DevOps Engineer",
    "QA Engineer", "Financial Analyst", "Controller", "Accountant",
    "Compliance Analyst", "Risk Analyst", "AML Analyst", "Internal Auditor",
    "Compliance Officer", "IT Support Specialist", "Security Engineer",
    "SecOps Analyst", "IAM Administrator", "Security Manager",
    "Product Manager", "Chief Technology Officer", "Chief Information Security Officer",
    "Chief Risk Officer", "VP Engineering",
}

# IAM group -> attached managed policy, mirroring the real
# platform-admins/AdministratorAccess pattern this fixture is modeled on.
IAM_GROUPS = {
    "platform-admins": "AdministratorAccess",
    "read-only-analysts": "ReadOnlyAccess",
    "finance-ops-group": "FinanceOpsScopedPolicy",
    "security-team-group": "SecurityToolingPolicy",
}

# Narrow, job-appropriate policies attached directly to individuals --
# these are the policies that LOOK sufficient on their own.
NARROW_POLICIES_BY_ROLE = {
    "Software Engineer": ["EngineeringS3ReadWrite", "EngineeringCloudWatchLogs"],
    "Senior Software Engineer": ["EngineeringS3ReadWrite", "EngineeringCloudWatchLogs"],
    "Staff Software Engineer": ["EngineeringS3ReadWrite", "EngineeringCloudWatchLogs", "EngineeringLambdaDeploy"],
    "Engineering Manager": ["EngineeringS3ReadWrite", "EngineeringCloudWatchLogs"],
    "Site Reliability Engineer": ["SREEC2Describe", "SRECloudWatchFull", "EngineeringLambdaDeploy"],
    "DevOps Engineer": ["SREEC2Describe", "SRECloudWatchFull", "EngineeringLambdaDeploy"],
    "QA Engineer": ["EngineeringS3ReadWrite"],
    "Financial Analyst": ["FinanceReportingReadOnly"],
    "Controller": ["FinanceReportingReadOnly", "FinanceGLWrite"],
    "Accountant": ["FinanceReportingReadOnly"],
    "Compliance Analyst": ["ComplianceAuditReadOnly"],
    "Risk Analyst": ["ComplianceAuditReadOnly"],
    "AML Analyst": ["ComplianceAuditReadOnly"],
    "Internal Auditor": ["ComplianceAuditReadOnly"],
    "Compliance Officer": ["ComplianceAuditReadOnly"],
    "IT Support Specialist": ["ITSupportIAMReadOnly"],
    "Security Engineer": ["SecurityToolingPolicy"],
    "SecOps Analyst": ["SecurityToolingPolicy"],
    "IAM Administrator": ["IAMAdminScopedPolicy"],
    "Security Manager": ["SecurityToolingPolicy"],
    "Product Manager": ["ProductAnalyticsReadOnly"],
    "Chief Technology Officer": ["EngineeringS3ReadWrite"],
    "Chief Information Security Officer": ["SecurityToolingPolicy"],
    "Chief Risk Officer": ["ComplianceAuditReadOnly"],
    "VP Engineering": ["EngineeringS3ReadWrite"],
}


# The one legit AWS admin that is NOT converted to a narrow grant by
# apply_legit_admin_narrow_grant. EMP0430 is the bridge alias of the
# multicloud-identity-governance admin user, and identity_bridge.json
# references it, so the cross-repo story depends on it keeping the exact
# grants it had when the bridge was written.
BRIDGE_PINNED_EMPLOYEE_ID = "EMP0430"

# Role -> the single non-admin narrow policy a converted legit admin holds
# in place of the role's admin-adjacent one (IAMAdminScopedPolicy /
# SecurityToolingPolicy, which ciem-engine classes as admin-level by name).
# Both targets already exist in NARROW_POLICIES_BY_ROLE.
LEGIT_ADMIN_NARROW_GRANT_BY_ROLE = {
    "IAM Administrator": "ITSupportIAMReadOnly",
    "Security Manager": "ComplianceAuditReadOnly",
    "Chief Information Security Officer": "ComplianceAuditReadOnly",
}


@dataclass(eq=False)
class Employee:
    employee_id: str
    first_name: str
    last_name: str
    preferred_name: str
    full_name: str
    department: str
    role_title: str
    manager_employee_id: str | None
    employment_status: str
    hire_date: date
    term_date: date | None
    okta_username: str | None
    okta_status: str | None
    aws_iam_user: str | None
    aws_iam_groups: list[str] = field(default_factory=list)
    aws_iam_policies: list[str] = field(default_factory=list)
    mfa_enrolled: bool = True
    case_type: str = "clean"
    case_notes: str = ""


def _slug(*parts: str) -> str:
    return "".join(p.lower().replace("'", "").replace("-", "").replace(".", "").replace(" ", "") for p in parts if p)


def _okta_username(first: str, last: str) -> str:
    return f"{first[0].lower()}{_slug(last)}"


def _aws_iam_user(first: str, last: str) -> str:
    return f"{first.lower()}.{_slug(last)}"


def _random_hire_date(rng: random.Random) -> date:
    span_days = (DATA_ASOF_DATE - COMPANY_START_DATE).days
    return COMPANY_START_DATE + timedelta(days=rng.randint(0, span_days))


def generate_employees(seed: int = DEFAULT_SEED) -> list[Employee]:
    rng = random.Random(seed)
    employees: list[Employee] = []
    counter = 1
    dept_role_pools: dict[str, list[str]] = {}

    for department, roles in ORG_STRUCTURE:
        dept_role_pools[department] = []
        for role_title, count in roles:
            for _ in range(count):
                first, last, preferred = make_name(rng)
                emp_id = f"EMP{counter:04d}"
                counter += 1

                hire_date = _random_hire_date(rng)
                employment_status = rng.choices(
                    ["active", "terminated", "on_leave"], weights=[91, 7, 2], k=1
                )[0]
                term_date = None
                if employment_status == "terminated":
                    term_date = hire_date + timedelta(days=rng.randint(60, max(61, (DATA_ASOF_DATE - hire_date).days)))
                    if term_date > DATA_ASOF_DATE:
                        term_date = DATA_ASOF_DATE - timedelta(days=rng.randint(1, 30))

                okta_username = _okta_username(first, last)
                okta_status = "active" if employment_status == "active" else (
                    "deprovisioned" if employment_status == "terminated" else "suspended"
                )

                aws_iam_user = None
                aws_iam_groups: list[str] = []
                aws_iam_policies: list[str] = []
                if role_title in AWS_ELIGIBLE_ROLES and employment_status == "active":
                    aws_iam_user = _aws_iam_user(first, last)
                    aws_iam_policies = list(NARROW_POLICIES_BY_ROLE.get(role_title, []))

                emp = Employee(
                    employee_id=emp_id,
                    first_name=first,
                    last_name=last,
                    preferred_name=preferred,
                    full_name=f"{first} {last}",
                    department=department,
                    role_title=role_title,
                    manager_employee_id=None,  # filled in second pass
                    employment_status=employment_status,
                    hire_date=hire_date,
                    term_date=term_date,
                    okta_username=okta_username,
                    okta_status=okta_status,
                    aws_iam_user=aws_iam_user,
                    aws_iam_groups=aws_iam_groups,
                    aws_iam_policies=aws_iam_policies,
                    mfa_enrolled=rng.random() > 0.04,
                )
                employees.append(emp)
                dept_role_pools[department].append(emp_id)

    _assign_managers(employees, rng)
    return employees


def _assign_managers(employees: list[Employee], rng: random.Random) -> None:
    by_id = {e.employee_id: e for e in employees}
    exec_ids = [e.employee_id for e in employees if e.department == "Executive"]
    ceo_id = next(e.employee_id for e in employees if e.role_title == "Chief Executive Officer")

    manager_titles = {
        "Engineering Manager", "Support Team Lead", "Support Ops Manager",
        "Controller", "Compliance Officer", "Sales Manager", "Marketing Manager",
        "Security Manager", "VP Engineering", "VP Sales",
    }

    for e in employees:
        if e.department == "Executive":
            e.manager_employee_id = None if e.role_title == "Chief Executive Officer" else ceo_id
            continue
        # find a manager-titled employee in the same department, else an exec
        candidates = [
            other.employee_id for other in employees
            if other.department == e.department
            and other.role_title in manager_titles
            and other.employee_id != e.employee_id
        ]
        if not candidates:
            candidates = exec_ids
        e.manager_employee_id = rng.choice(candidates)


def apply_shadow_permission_cases(employees: list[Employee], seed: int = DEFAULT_SEED) -> list[Employee]:
    """
    Picks ~18 identities with a narrow role-appropriate policy already
    attached, and quietly also drops them into platform-admins
    (AdministratorAccess) -- the group grant is never reflected in their
    day-to-day activity, so activity-log-only analysis will miss it.
    A handful of *legitimate* admins are seeded separately in activity.py
    so "never uses broad perms" isn't a perfect tell on its own.
    """
    rng = random.Random(seed + 1)
    candidates = [
        e for e in employees
        if e.aws_iam_user
        and e.role_title not in {"IAM Administrator", "Security Engineer", "SecOps Analyst", "Security Manager"}
        and e.employment_status == "active"
    ]
    shadow_targets = rng.sample(candidates, k=min(18, len(candidates)))
    for e in shadow_targets:
        e.aws_iam_groups = list(set(e.aws_iam_groups) | {"platform-admins"})
        e.case_type = "shadow_permission"
        e.case_notes = (
            f"Narrow policy {e.aws_iam_policies} looks sufficient on its own, "
            f"but membership in platform-admins (AdministratorAccess) "
            f"unconditionally supersedes it. Only detectable via effective-"
            f"permission (policy UNION group) computation, not by reading "
            f"the attached policy alone."
        )
    return employees


def apply_legit_admin_cohort(
    employees: list[Employee], seed: int = DEFAULT_SEED
) -> tuple[list[Employee], list[Employee]]:
    """
    A handful of genuinely-privileged people (IAM Administrator, Security
    Manager, CISO, VP Engineering) also carry platform-admins
    membership -- but sanctioned, and activity.py gives them a small, real,
    infrequent admin-action footprint. This exists so "zero broad-permission
    usage" isn't a perfect tell for the shadow_permission cases -- both
    cohorts show sparse usage; the difference is whether the broad grant is
    actually job-justified, which is a policy/role judgment, not something
    activity volume alone reveals.
    Returns (employees, legit_targets) -- the selected employees are
    returned so later steps can act on exactly this set without a second
    random draw.
    """
    rng = random.Random(seed + 3)
    candidates = [
        e for e in employees
        if e.role_title in {"IAM Administrator", "Security Manager", "Chief Information Security Officer", "VP Engineering"}
        and e.employment_status == "active"
        and e.case_type == "clean"
    ]
    legit_targets = rng.sample(candidates, k=min(6, len(candidates)))
    for e in legit_targets:
        e.aws_iam_groups = list(set(e.aws_iam_groups) | {"platform-admins"})
        # case_type stays "clean" -- this is sanctioned, not a finding.
    return employees, legit_targets


def apply_legit_admin_narrow_grant(
    employees: list[Employee], legit_targets: list[Employee]
) -> list[Employee]:
    """
    Gives most of the legit AWS admin cohort a narrow, non-admin grant in
    place of the admin-adjacent role policy, so ciem-engine's detector has
    a narrow grant to judge on them (see
    docs/SPEC-legit-admin-measurability.md).

    Deterministic: draws no random numbers and adds no seed offset, so no
    other generator step sees a different sequence. For each selected
    employee except BRIDGE_PINNED_EMPLOYEE_ID, the role's narrow policy
    list is replaced with the single mapped policy. Group membership
    (platform-admins), role, status, case_type and every other column are
    left alone. A selected employee whose role has no mapping is left
    unchanged.
    """
    for e in legit_targets:
        if e.employee_id == BRIDGE_PINNED_EMPLOYEE_ID:
            continue
        narrow = LEGIT_ADMIN_NARROW_GRANT_BY_ROLE.get(e.role_title)
        if narrow is None:
            continue
        e.aws_iam_policies = [narrow]
    return employees


def apply_drift_cases(employees: list[Employee], seed: int = DEFAULT_SEED) -> tuple[list[Employee], list[dict]]:
    """
    Injects the four requested drift categories directly onto Employee
    records and returns the identity_map rows separately (identity_map is
    its own reconciliation artifact, distinct from the roster).
    Returns (employees, identity_map_rows).
    """
    rng = random.Random(seed + 2)
    identity_map_rows: list[dict] = []

    active_with_okta = [e for e in employees if e.okta_username and e.employment_status == "active"]
    active_with_aws = [e for e in employees if e.aws_iam_user and e.employment_status == "active"]

    # 1. orphaned_no_okta: active employee, has AWS access, but no Okta link
    #    at all -- mirrors real-world ORPHANED_ACCOUNT findings.
    orphan_pool = [e for e in active_with_aws if e.case_type == "clean"]
    orphan_targets = rng.sample(orphan_pool, k=min(14, len(orphan_pool)))
    for e in orphan_targets:
        e.okta_username = None
        e.okta_status = None
        e.case_type = "orphaned_no_okta"
        e.case_notes = "Active AWS IAM identity with no corresponding Okta account -- never linked, or link was removed without removing AWS access."

    # 2. naming_drift: same person, inconsistent name formatting across
    #    systems (HR full name vs okta_username vs aws_iam_user vs
    #    identity_map display name).
    drift_pool = [e for e in employees if e.case_type == "clean" and e.okta_username and e.aws_iam_user]
    drift_targets = rng.sample(drift_pool, k=min(20, len(drift_pool)))
    for e in drift_targets:
        e.case_type = "naming_drift"
        drifted_okta = f"{e.preferred_name[0].lower()}.{_slug(e.last_name)}"
        drifted_aws = f"{_slug(e.last_name)}_{e.preferred_name.lower()}"
        e.okta_username = drifted_okta
        e.aws_iam_user = drifted_aws
        e.case_notes = (
            f"Same person, inconsistent identity strings across systems: "
            f"HR='{e.full_name}', Okta='{drifted_okta}', AWS='{drifted_aws}'. "
            f"Fuzzy/deterministic reconciliation required -- exact-match "
            f"joins will treat these as three different people."
        )

    # 3. unmapped_live_user: fully live, active identity (Okta + AWS) that
    #    simply never got an identity_map row at all.
    unmapped_pool = [
        e for e in employees
        if e.case_type == "clean" and e.okta_username and e.aws_iam_user
    ]
    unmapped_targets = rng.sample(unmapped_pool, k=min(12, len(unmapped_pool)))
    for e in unmapped_targets:
        e.case_type = "unmapped_live_user"
        e.case_notes = "Live, active Okta + AWS identity with genuine activity, but was never added to identity_map -- distinct from a stale mapping, this identity has NO map entry at all."

    # Build identity_map rows for everyone else who's a normal mapped case,
    # PLUS deliberately stale entries. Stale candidates are drawn only from
    # still-"clean" employees so this pass never silently overwrites a
    # naming_drift/orphaned/unmapped case already assigned above.
    mapped_pool = [
        e for e in employees
        if e.okta_username and e.employment_status == "active"
        and e not in unmapped_targets
    ]
    stale_eligible = [e for e in mapped_pool if e.case_type == "clean"]
    stale_targets = set(rng.sample(stale_eligible, k=min(16, len(stale_eligible))))

    map_counter = 1
    for e in mapped_pool:
        is_stale = e in stale_targets
        if is_stale:
            e.case_type = "stale_identity_map"
            # stale: map references an OLD okta_username/aws_iam_user that
            # no longer matches what's live today (e.g. after a rename, or
            # the mapping was never updated after an offboarding-and-rehire).
            stale_okta = e.okta_username + "_old"
            stale_aws = (e.aws_iam_user + "_legacy") if e.aws_iam_user else None
            last_verified = DATA_ASOF_DATE - timedelta(days=rng.randint(400, 900))
            e.case_notes = (
                f"identity_map row still points at '{stale_okta}' / "
                f"'{stale_aws}', last verified {last_verified.isoformat()} -- "
                f"doesn't match the live okta_username/aws_iam_user in the "
                f"roster today."
            )
            identity_map_rows.append({
                "map_id": f"MAP{map_counter:04d}",
                "employee_id_ref": e.employee_id,
                "mapped_display_name": e.full_name,
                "mapped_okta_username": stale_okta,
                "mapped_aws_iam_user": stale_aws or "",
                "last_verified_date": last_verified.isoformat(),
            })
        else:
            # naming_drift rows get their OWN independently-formatted
            # display name here (e.g. "Last, F.") -- genuinely inconsistent
            # from both roster.full_name and the drifted okta/aws strings,
            # not just a copy of whichever value the roster settled on.
            if e.case_type == "naming_drift":
                display_name = f"{e.last_name}, {e.preferred_name[0]}."
            else:
                display_name = e.full_name
            identity_map_rows.append({
                "map_id": f"MAP{map_counter:04d}",
                "employee_id_ref": e.employee_id,
                "mapped_display_name": display_name,
                "mapped_okta_username": e.okta_username,
                "mapped_aws_iam_user": e.aws_iam_user or "",
                "last_verified_date": (DATA_ASOF_DATE - timedelta(days=rng.randint(0, 60))).isoformat(),
            })
        map_counter += 1

    return employees, identity_map_rows


def build_roster(seed: int = DEFAULT_SEED) -> tuple[list[Employee], list[dict]]:
    employees = generate_employees(seed)
    employees = apply_shadow_permission_cases(employees, seed)
    employees, legit_targets = apply_legit_admin_cohort(employees, seed)
    employees = apply_legit_admin_narrow_grant(employees, legit_targets)
    employees, identity_map_rows = apply_drift_cases(employees, seed)
    return employees, identity_map_rows
