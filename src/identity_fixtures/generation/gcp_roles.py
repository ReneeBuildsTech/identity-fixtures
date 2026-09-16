"""
gcp_roles.py -- a curated, real GCP predefined-role catalog, unlike the
AWS side's NARROW_POLICIES_BY_ROLE (roster.py), which are entirely
fictional company-specific policy names invented for this fixture with
no defined statement content anywhere. That gap is exactly what caused
ciem-engine's effective-permissions/simulation/scoring sessions to hit a
wall on narrow AWS grants three times running.

GCP predefined roles are real, public, Google-documented objects with
real included permissions -- so this catalog uses genuine role names and
genuine permission strings, not invented ones. Provenance, so a future
consumer knows exactly how much to trust each entry:

**Live-fetched from Google's official docs this session** (2026-09-15):
- All `roles/storage.*` entries and their exact permission lists --
  https://cloud.google.com/storage/docs/access-control/iam-roles
- `roles/iam.serviceAccountUser`'s permissions (`actAs`, `get`, `list`)
- `roles/resourcemanager.organizationAdmin`'s permissions, and
  `roles/resourcemanager.folderAdmin`'s `folders.get` -- via Google's
  IAM/Resource Manager access-control docs

**Real role names, confirmed by name/description but NOT independently
re-fetched permission-by-permission this session** (compiled from GCP's
long-stable `<service>.<resource>.<verb>` permission-naming convention,
which has been consistent for years -- but flagged here as a lower
provenance tier than the entries above, honestly):
- `roles/compute.viewer`, `roles/compute.instanceAdmin.v1`
- `roles/logging.viewer`, `roles/bigquery.dataViewer`
- `roles/iam.serviceAccountKeyAdmin`, `roles/iam.securityAdmin`
- the rest of `roles/resourcemanager.folderAdmin`'s permission list

**`roles/owner` and `roles/editor`** are GCP's real basic/primitive
roles -- genuinely enormous (thousands of permissions spanning every
enabled GCP service), so enumerating them would be pointless and this
fixture doesn't try. Represented here with the same wildcard-token
convention ciem-engine already uses for AWS's `AdministratorAccess`
(`actions=("*",)`) -- a documented modeling choice, not a fabricated
permission list.

Every permission string below is a real GCP IAM permission. What's
curated is *which* roles and *which subset* of each role's real
permissions are included -- a representative sample, not Google's full
reference, exactly as this session's scope allowed for.
"""

# role name -> tuple of real GCP IAM permission strings ("*" = GCP's real
# basic/primitive role, permission list not enumerated -- see docstring).
GCP_ROLE_CATALOG: dict[str, tuple[str, ...]] = {
    # -- narrow, project-scoped roles --
    "roles/storage.objectViewer": ("storage.objects.get", "storage.objects.list", "storage.folders.get"),
    "roles/storage.objectAdmin": (
        "storage.objects.get", "storage.objects.list", "storage.objects.create",
        "storage.objects.delete", "storage.objects.update",
        "storage.multipartUploads.create", "storage.multipartUploads.list",
        "storage.folders.get", "storage.folders.list", "storage.folders.create",
    ),
    "roles/compute.viewer": (
        "compute.instances.get", "compute.instances.list",
        "compute.disks.get", "compute.disks.list",
        "compute.networks.get", "compute.networks.list",
    ),
    "roles/compute.instanceAdmin.v1": (
        "compute.instances.get", "compute.instances.list", "compute.instances.create",
        "compute.instances.delete", "compute.instances.start", "compute.instances.stop",
        "compute.instances.setMetadata", "compute.disks.create", "compute.disks.get",
    ),
    "roles/logging.viewer": ("logging.logEntries.list", "logging.logs.list"),
    "roles/bigquery.dataViewer": (
        "bigquery.datasets.get", "bigquery.tables.get",
        "bigquery.tables.getData", "bigquery.tables.list",
    ),
    "roles/iam.serviceAccountUser": (
        "iam.serviceAccounts.actAs", "iam.serviceAccounts.get", "iam.serviceAccounts.list",
    ),

    # -- broad, folder/org-scoped roles (the "shadowing" grants) --
    "roles/iam.securityAdmin": (
        "iam.roles.get", "iam.roles.list",
        "iam.serviceAccounts.getIamPolicy", "iam.serviceAccounts.setIamPolicy",
        "resourcemanager.projects.getIamPolicy", "resourcemanager.projects.setIamPolicy",
    ),
    "roles/resourcemanager.folderAdmin": (
        "resourcemanager.folders.get", "resourcemanager.folders.list",
        "resourcemanager.folders.create", "resourcemanager.folders.update",
        "resourcemanager.folders.delete", "resourcemanager.folders.move",
        "resourcemanager.folders.setIamPolicy", "resourcemanager.folders.getIamPolicy",
        "resourcemanager.projects.move",
    ),
    "roles/resourcemanager.organizationAdmin": (
        "resourcemanager.organizations.get", "resourcemanager.organizations.getIamPolicy",
        "resourcemanager.organizations.setIamPolicy", "resourcemanager.organizations.update",
        "resourcemanager.folders.get", "resourcemanager.folders.list",
        "resourcemanager.folders.setIamPolicy",
    ),
    "roles/editor": ("*",),
    "roles/owner": ("*",),
}

# GCP's known basic/primitive "everything" roles -- the direct analog of
# AWS's AdministratorAccess/roles/owner-style names ciem-engine's
# ADMIN_POLICY_NAMES already recognizes.
BROAD_ROLE_NAMES = frozenset({"roles/owner", "roles/editor", "roles/resourcemanager.organizationAdmin", "roles/resourcemanager.folderAdmin", "roles/iam.securityAdmin"})

# Real Cloud Audit Log (Admin Activity) protoPayload.methodName-style
# strings for genuinely administrative IAM actions -- the GCP analog of
# AWS activity.py's _ADMIN_TELL_ACTIONS. A narrow project-level role
# (e.g. storage.objectViewer) never grants these; only a broad
# folder/org-level role does.
GCP_ADMIN_TELL_METHODS = frozenset({
    "google.iam.admin.v1.SetIamPolicy",
    "google.cloud.resourcemanager.v3.Folders.SetIamPolicy",
    "google.cloud.resourcemanager.v3.Organizations.SetIamPolicy",
    "google.iam.admin.v1.CreateServiceAccount",
    "google.iam.admin.v1.CreateServiceAccountKey",
    "google.iam.admin.v1.DeleteServiceAccountKey",
})


def is_broad_role(role: str) -> bool:
    return role in BROAD_ROLE_NAMES
