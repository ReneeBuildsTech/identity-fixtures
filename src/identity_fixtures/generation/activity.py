"""
activity.py -- generates a synthetic CloudTrail-style activity time series
for every AWS-eligible identity in the roster, with genuine periodicity
(daily/weekly/monthly/rare usage patterns per permission) so a
confidence-scoring model has real signal, not a flat/random log.

Shadow-permission identities (see roster.py) intentionally never emit
"admin" actions here -- their activity is indistinguishable from a normal
peer in the same role. That's the point: the shadow risk is only visible
by computing effective permissions (policy UNION group grants), not by
watching what people actually do.
"""

import random
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from .roster import Employee, DATA_ASOF_DATE

ACTIVITY_WINDOW_DAYS = 180
ACTIVITY_START_DATE = DATA_ASOF_DATE - timedelta(days=ACTIVITY_WINDOW_DAYS)

AWS_REGIONS = ["us-east-1", "us-east-1", "us-east-1", "us-west-2", "eu-west-1"]


@dataclass
class EventTemplate:
    permission_used: str
    event_name: str
    event_source: str
    frequency: str  # "daily" | "weekly" | "monthly" | "rare"


ROLE_PROFILES: dict[str, list[EventTemplate]] = {
    "Software Engineer": [
        EventTemplate("s3:GetObject", "GetObject", "s3.amazonaws.com", "daily"),
        EventTemplate("s3:PutObject", "PutObject", "s3.amazonaws.com", "daily"),
        EventTemplate("logs:FilterLogEvents", "FilterLogEvents", "logs.amazonaws.com", "daily"),
        EventTemplate("sts:AssumeRole", "AssumeRole", "sts.amazonaws.com", "weekly"),
    ],
    "Senior Software Engineer": [
        EventTemplate("s3:GetObject", "GetObject", "s3.amazonaws.com", "daily"),
        EventTemplate("s3:PutObject", "PutObject", "s3.amazonaws.com", "daily"),
        EventTemplate("logs:FilterLogEvents", "FilterLogEvents", "logs.amazonaws.com", "daily"),
        EventTemplate("lambda:InvokeFunction", "Invoke", "lambda.amazonaws.com", "weekly"),
        EventTemplate("sts:AssumeRole", "AssumeRole", "sts.amazonaws.com", "weekly"),
    ],
    "Staff Software Engineer": [
        EventTemplate("s3:GetObject", "GetObject", "s3.amazonaws.com", "daily"),
        EventTemplate("logs:FilterLogEvents", "FilterLogEvents", "logs.amazonaws.com", "daily"),
        EventTemplate("lambda:UpdateFunctionCode", "UpdateFunctionCode20150331v2", "lambda.amazonaws.com", "weekly"),
        EventTemplate("lambda:InvokeFunction", "Invoke", "lambda.amazonaws.com", "weekly"),
        EventTemplate("sts:AssumeRole", "AssumeRole", "sts.amazonaws.com", "weekly"),
    ],
    "Engineering Manager": [
        EventTemplate("s3:GetObject", "GetObject", "s3.amazonaws.com", "daily"),
        EventTemplate("logs:FilterLogEvents", "FilterLogEvents", "logs.amazonaws.com", "weekly"),
        EventTemplate("cloudwatch:GetMetricData", "GetMetricData", "monitoring.amazonaws.com", "weekly"),
    ],
    "Site Reliability Engineer": [
        EventTemplate("ec2:DescribeInstances", "DescribeInstances", "ec2.amazonaws.com", "daily"),
        EventTemplate("ec2:DescribeSnapshots", "DescribeSnapshots", "ec2.amazonaws.com", "weekly"),
        EventTemplate("cloudwatch:GetMetricData", "GetMetricData", "monitoring.amazonaws.com", "daily"),
        EventTemplate("cloudwatch:PutMetricAlarm", "PutMetricAlarm", "monitoring.amazonaws.com", "weekly"),
        EventTemplate("lambda:UpdateFunctionCode", "UpdateFunctionCode20150331v2", "lambda.amazonaws.com", "weekly"),
    ],
    "DevOps Engineer": [
        EventTemplate("ec2:DescribeInstances", "DescribeInstances", "ec2.amazonaws.com", "daily"),
        EventTemplate("cloudwatch:GetMetricData", "GetMetricData", "monitoring.amazonaws.com", "daily"),
        EventTemplate("lambda:CreateFunction", "CreateFunction20150331", "lambda.amazonaws.com", "weekly"),
        EventTemplate("lambda:UpdateFunctionCode", "UpdateFunctionCode20150331v2", "lambda.amazonaws.com", "weekly"),
    ],
    "QA Engineer": [
        EventTemplate("s3:GetObject", "GetObject", "s3.amazonaws.com", "daily"),
        EventTemplate("logs:FilterLogEvents", "FilterLogEvents", "logs.amazonaws.com", "weekly"),
    ],
    "Financial Analyst": [
        EventTemplate("s3:GetObject", "GetObject", "s3.amazonaws.com", "monthly"),
        EventTemplate("athena:StartQueryExecution", "StartQueryExecution", "athena.amazonaws.com", "monthly"),
        EventTemplate("athena:GetQueryResults", "GetQueryResults", "athena.amazonaws.com", "monthly"),
    ],
    "Controller": [
        EventTemplate("s3:GetObject", "GetObject", "s3.amazonaws.com", "monthly"),
        EventTemplate("s3:PutObject", "PutObject", "s3.amazonaws.com", "monthly"),
        EventTemplate("athena:StartQueryExecution", "StartQueryExecution", "athena.amazonaws.com", "monthly"),
        EventTemplate("glue:GetTable", "GetTable", "glue.amazonaws.com", "monthly"),
    ],
    "Accountant": [
        EventTemplate("s3:GetObject", "GetObject", "s3.amazonaws.com", "monthly"),
        EventTemplate("athena:GetQueryResults", "GetQueryResults", "athena.amazonaws.com", "monthly"),
    ],
    "Compliance Analyst": [
        EventTemplate("config:DescribeConfigRules", "DescribeConfigRules", "config.amazonaws.com", "weekly"),
        EventTemplate("config:GetComplianceDetailsByConfigRule", "GetComplianceDetailsByConfigRule", "config.amazonaws.com", "weekly"),
        EventTemplate("s3:GetObject", "GetObject", "s3.amazonaws.com", "monthly"),
    ],
    "Risk Analyst": [
        EventTemplate("config:DescribeConfigRules", "DescribeConfigRules", "config.amazonaws.com", "weekly"),
        EventTemplate("cloudtrail:LookupEvents", "LookupEvents", "cloudtrail.amazonaws.com", "weekly"),
    ],
    "AML Analyst": [
        EventTemplate("cloudtrail:LookupEvents", "LookupEvents", "cloudtrail.amazonaws.com", "weekly"),
        EventTemplate("s3:GetObject", "GetObject", "s3.amazonaws.com", "monthly"),
    ],
    "Internal Auditor": [
        EventTemplate("cloudtrail:LookupEvents", "LookupEvents", "cloudtrail.amazonaws.com", "monthly"),
        EventTemplate("config:GetComplianceDetailsByConfigRule", "GetComplianceDetailsByConfigRule", "config.amazonaws.com", "monthly"),
    ],
    "Compliance Officer": [
        EventTemplate("config:DescribeConfigRules", "DescribeConfigRules", "config.amazonaws.com", "monthly"),
        EventTemplate("s3:GetObject", "GetObject", "s3.amazonaws.com", "monthly"),
    ],
    "IT Support Specialist": [
        EventTemplate("iam:ListUsers", "ListUsers", "iam.amazonaws.com", "daily"),
        EventTemplate("iam:GetUser", "GetUser", "iam.amazonaws.com", "daily"),
        EventTemplate("iam:ListAttachedUserPolicies", "ListAttachedUserPolicies", "iam.amazonaws.com", "weekly"),
    ],
    "Security Engineer": [
        EventTemplate("guardduty:GetFindings", "GetFindings", "guardduty.amazonaws.com", "daily"),
        EventTemplate("securityhub:GetFindings", "GetFindings", "securityhub.amazonaws.com", "daily"),
        EventTemplate("sts:AssumeRole", "AssumeRole", "sts.amazonaws.com", "weekly"),
    ],
    "SecOps Analyst": [
        EventTemplate("guardduty:GetFindings", "GetFindings", "guardduty.amazonaws.com", "daily"),
        EventTemplate("cloudtrail:LookupEvents", "LookupEvents", "cloudtrail.amazonaws.com", "weekly"),
    ],
    "IAM Administrator": [
        EventTemplate("iam:ListUsers", "ListUsers", "iam.amazonaws.com", "daily"),
        EventTemplate("iam:GetUser", "GetUser", "iam.amazonaws.com", "daily"),
        EventTemplate("iam:CreateRole", "CreateRole", "iam.amazonaws.com", "weekly"),
        EventTemplate("iam:AttachRolePolicy", "AttachRolePolicy", "iam.amazonaws.com", "weekly"),
        EventTemplate("iam:PutUserPolicy", "PutUserPolicy", "iam.amazonaws.com", "monthly"),
    ],
    "Security Manager": [
        EventTemplate("securityhub:GetFindings", "GetFindings", "securityhub.amazonaws.com", "weekly"),
        EventTemplate("iam:ListAttachedUserPolicies", "ListAttachedUserPolicies", "iam.amazonaws.com", "monthly"),
    ],
    "Product Manager": [
        EventTemplate("s3:GetObject", "GetObject", "s3.amazonaws.com", "weekly"),
    ],
    "Chief Technology Officer": [
        EventTemplate("s3:GetObject", "GetObject", "s3.amazonaws.com", "rare"),
    ],
    "Chief Information Security Officer": [
        EventTemplate("securityhub:GetFindings", "GetFindings", "securityhub.amazonaws.com", "rare"),
    ],
    "Chief Risk Officer": [
        EventTemplate("config:DescribeConfigRules", "DescribeConfigRules", "config.amazonaws.com", "rare"),
    ],
    "VP Engineering": [
        EventTemplate("s3:GetObject", "GetObject", "s3.amazonaws.com", "rare"),
        EventTemplate("logs:FilterLogEvents", "FilterLogEvents", "logs.amazonaws.com", "rare"),
    ],
}

# The narrow, sanctioned admin-adjacent footprint for the legit_admin
# cohort (people in platform-admins who actually use it, sparingly).
LEGIT_ADMIN_EXTRA_TEMPLATES = [
    EventTemplate("iam:CreateRole", "CreateRole", "iam.amazonaws.com", "rare"),
    EventTemplate("ec2:TerminateInstances", "TerminateInstances", "ec2.amazonaws.com", "rare"),
]

# Actions that would reveal a shadow_permission grant if they ever appeared
# for that identity -- deliberately never emitted for shadow-case identities.
_ADMIN_TELL_ACTIONS = {t.event_name for t in LEGIT_ADMIN_EXTRA_TEMPLATES} | {
    "CreateRole", "AttachRolePolicy", "PutUserPolicy", "DeleteRole", "CreateUser",
}

_FREQ_DAILY_P = {"weekday": 0.72, "weekend": 0.06}
_FREQ_WEEKLY_P = {"weekday": 0.16, "weekend": 0.01}
_FREQ_MONTHLY_BASE_P = {"weekday": 0.03, "weekend": 0.0}
_FREQ_MONTHLY_SPIKE_P = {"weekday": 0.55, "weekend": 0.05}
_FREQ_RARE_P = {"weekday": 0.006, "weekend": 0.0}

_BUSINESS_HOUR_START = 7
_BUSINESS_HOUR_END = 19


def _is_month_end_window(d: date) -> bool:
    return d.day == 1 or d.day >= 26


def _fire_probability(freq: str, d: date) -> float:
    is_weekend = d.weekday() >= 5
    key = "weekend" if is_weekend else "weekday"
    if freq == "daily":
        return _FREQ_DAILY_P[key]
    if freq == "weekly":
        return _FREQ_WEEKLY_P[key]
    if freq == "monthly":
        return _FREQ_MONTHLY_SPIKE_P[key] if _is_month_end_window(d) else _FREQ_MONTHLY_BASE_P[key]
    if freq == "rare":
        return _FREQ_RARE_P[key]
    raise ValueError(f"unknown frequency class: {freq}")


def _random_timestamp(rng: random.Random, d: date, on_call_flavor: bool) -> datetime:
    if on_call_flavor and rng.random() < 0.08:
        hour = rng.choice([0, 1, 2, 3, 22, 23])
    else:
        hour = rng.randint(_BUSINESS_HOUR_START, _BUSINESS_HOUR_END)
    minute = rng.randint(0, 59)
    second = rng.randint(0, 59)
    return datetime.combine(d, time(hour, minute, second))


def generate_activity_for_employee(
    emp: Employee, rng: random.Random, event_counter: list[int]
) -> list[dict]:
    if not emp.aws_iam_user:
        return []

    templates = list(ROLE_PROFILES.get(emp.role_title, []))
    is_legit_admin = "platform-admins" in emp.aws_iam_groups and emp.case_type == "clean"
    is_shadow = emp.case_type == "shadow_permission"

    if is_legit_admin:
        templates = templates + LEGIT_ADMIN_EXTRA_TEMPLATES
    if is_shadow:
        # never emit anything from the admin-tell set for shadow identities
        templates = [t for t in templates if t.event_name not in _ADMIN_TELL_ACTIONS]

    on_call_flavor = emp.role_title in {"Site Reliability Engineer", "DevOps Engineer", "Security Engineer", "SecOps Analyst"}

    events: list[dict] = []
    d = ACTIVITY_START_DATE
    while d <= DATA_ASOF_DATE:
        for template in templates:
            p = _fire_probability(template.frequency, d)
            if rng.random() < p:
                n_events = 1
                if template.frequency == "daily":
                    n_events = rng.choices([1, 2, 3], weights=[50, 35, 15])[0]
                elif template.frequency in ("weekly", "monthly"):
                    n_events = rng.choices([1, 2], weights=[75, 25])[0]

                for _ in range(n_events):
                    event_counter[0] += 1
                    ts = _random_timestamp(rng, d, on_call_flavor)
                    success = rng.random() > 0.03
                    events.append({
                        "event_id": f"EVT{event_counter[0]:07d}",
                        "employee_id": emp.employee_id,
                        "actor_identity": emp.aws_iam_user,
                        "event_time": ts.isoformat() + "Z",
                        "event_name": template.event_name,
                        "event_source": template.event_source,
                        "permission_used": template.permission_used,
                        "aws_region": rng.choice(AWS_REGIONS),
                        "source_ip": f"10.{rng.randint(0,255)}.{rng.randint(0,255)}.{rng.randint(1,254)}",
                        "success": success,
                        "error_code": None if success else "AccessDenied",
                    })
        d += timedelta(days=1)

    return events


def build_activity(employees: list[Employee], seed: int) -> list[dict]:
    rng = random.Random(seed + 4)
    event_counter = [0]
    all_events: list[dict] = []
    for emp in employees:
        all_events.extend(generate_activity_for_employee(emp, rng, event_counter))
    all_events.sort(key=lambda e: e["event_time"])
    return all_events
