# identity-fixtures

A shared, reusable synthetic identity/activity dataset for the IAM/CIEM
portfolio projects (`ciem-engine`, `multicloud-identity-governance`, and
others) — a realistic identity dataset with deliberately planted drift and
shadow-permission cases, rather than each project hand-rolling its own toy
fixtures. Everything in it is fictional. See `README.md` for the full
dataset description and `docs/SCHEMA.md` for the real field-level schema.

## Operating norms

- **Every session that changes code must update `BUILD_LOG.md`,
  `docs/SCHEMA.md`, and `README.md` together before being considered
  closed — not `BUILD_LOG.md` alone.** This is corrective, responding to
  two real recurrences across this portfolio, not a generic best-practice
  reminder: `zero-trust-mcp`'s `README.md` read "`docs/ARCHITECTURE.md`
  (once it exists)" for 6 consecutive sessions despite that file being a
  real, 708-line doc since session 1 — never caught until a dedicated
  status-review session flagged it on 2026-09-17. Separately,
  `multicloud-identity-governance`'s ADR-008 was referenced by name
  across that codebase (`shared_lake_export.tf`, `s3_ingest.py`,
  `config.py`, `BUILD_LOG.md`) starting 2026-08-22 but was never actually
  written until a commit in multicloud-identity-governance reconstructed it retroactively three
  days later, from git history and Terraform rather than from memory of
  the decision at the time it was made. A code change with an
  out-of-sync `README.md` or `docs/SCHEMA.md` is not a closed session.
