# Public-repository security checklist

This repository is already **public**. The previous checklist asserted cleanup and
public-readiness that the 2026-11-27 scan did not support. Use
[the scan findings](pii-phi-secrets-scan.md) and
[the rotation/deployment runbook](security-remediation.md), not historical checkboxes,
as evidence.

## Source cleanup on the remediation branch

- [x] Remove Broadcastify credential literals and credential-bearing logs.
- [x] Remove hardcoded Cesium token fallback and credential-bearing README link.
- [x] Require explicit database URLs and a non-placeholder signing secret.
- [x] Replace operational Compose database/signing defaults with required variables.
- [x] Keep `.env`, hashes, private replacements, backups and virtual environments ignored.
- [x] Preserve original personal-location reports privately with a verified manifest;
  label public redacted derivatives and keep raw flight evidence unchanged.
- [x] Add isolated security regression tests and a redacted secret-scanning gate.

These checkboxes describe **local source changes**, not a deployed fix or revoked token.

## Provider and deployment verification

- [ ] Revoke/replace exposed Broadcastify password; review prior credential-bearing logs.
- [ ] Revoke/replace Cesium token and verify scopes, quotas and URL restrictions.
- [ ] Verify/revoke historical Google key and restrict any replacement.
- [ ] Rotate deployed basic-auth credential; verify intended proxy authentication.
- [ ] Back up/verify evidence, coordinate database role-password and all client updates.
- [ ] Install fresh signing secret consistently; handle invalidated sessions.
- [ ] Deploy reviewed changes and verify API, radio, 3D and authentication behavior.
- [ ] Record completion evidence without including secret values.

No real FR24 key exposure was confirmed by this scan. Rotate it if further evidence
shows exposure, not merely because an old checklist prescribed blanket rotation.

## Publication/history

- [ ] Independent review has no unresolved actionable findings.
- [ ] Tests, secret gate and hosted branch protections pass.
- [ ] PR targets `dev`; reviewed head matches the final review evidence.
- [ ] Decide coordinated history strategy after rotation. Normal source cleanup does
  not remove public historical versions, forks or caches.

Never delete evidence or PostgreSQL volumes as security “cleanup.” Never claim a
repository is secret-free or PHI-free based solely on automated detection.
