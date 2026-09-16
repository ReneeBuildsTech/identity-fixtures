"""
gcp_hierarchy.py -- a small, static GCP resource hierarchy (organization
-> folders -> projects) for "FinTech Fictional Corp", same fictional-data
disclaimer as roster.py's names. IDs follow real GCP ID shapes
(numeric `organizations/<id>` and `folders/<id>`, lowercase-hyphenated
project IDs) but are entirely made up -- no real GCP org/folder/project
these numbers.
"""

from dataclasses import dataclass

ORG_ID = "organizations/778899221100"
ORG_DISPLAY_NAME = "fintech-fictional-corp"


@dataclass(frozen=True)
class Folder:
    hierarchy_id: str
    display_name: str


@dataclass(frozen=True)
class Project:
    hierarchy_id: str
    display_name: str
    folder_id: str


FOLDERS: tuple[Folder, ...] = (
    Folder("folders/445566110022", "Engineering"),
    Folder("folders/445566110033", "Finance Ops"),
    Folder("folders/445566110044", "Shared Services"),
)

PROJECTS: tuple[Project, ...] = (
    Project("eng-prod-5f2a1", "Engineering Prod", "folders/445566110022"),
    Project("eng-staging-9c3d2", "Engineering Staging", "folders/445566110022"),
    Project("finance-reporting-7b1e4", "Finance Reporting", "folders/445566110033"),
    Project("shared-logging-2d9f8", "Shared Logging", "folders/445566110044"),
    Project("shared-security-4a6c1", "Shared Security", "folders/445566110044"),
)

PROJECTS_BY_ID = {p.hierarchy_id: p for p in PROJECTS}
FOLDERS_BY_ID = {f.hierarchy_id: f for f in FOLDERS}
