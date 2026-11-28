# Credential cleanup and rotation runbook

## Verified status

- GitHub repository `chenders/phx-helicopter-tracker` is **PUBLIC** (checked using authenticated `gh repo view`). Assume source/history credentials have been disclosed; source removal does not revoke them.
- Work is on `security/remove-exposed-credentials`, based on `dev`. Local changes are **not deployed or published** until explicitly recorded below.
- `.env` and `.htpasswd` were already ignored. The earlier statement implying `.env` was not necessarily ignored was incorrect. Ignore rules now additionally cover local virtual environments, `.env.*` (except templates), and password hashes.
- Current source no longer supplies a Broadcastify password/email fallback or logs the login payload. Backend configuration requires `DATABASE_URL` and a non-placeholder signing secret of at least 32 characters.
- Compose requires `POSTGRES_PASSWORD`, `DOCKER_DATABASE_URL`, and `SECRET_KEY`. Cesium's token is optional during Compose interpolation so database backups are not blocked; the 3D view rejects missing tokens at runtime. Existing PostgreSQL data/volumes are unchanged. **Changing POSTGRES_PASSWORD in Compose does not rotate an existing database role.**
- Cesium fallback removed. The static demo is a Vite HTML entry so its token comes from the configured build environment. Build output is regenerated; source maps are no longer published by default.
- The README no longer embeds basic-auth credentials.
- Personal target details are withheld in public report derivatives and supplied privately to the analysis script through `TARGET_LAT`/`TARGET_LON`. Original reports, analysis script and narrative are preserved under ignored `.security-private/originals-2026-11-27/`, with a verified SHA-256 manifest. Raw flight/import data is untouched.

## Prepared, not activated

`python3 scripts/security_bootstrap.py` is a dry run. `--write` creates a **new**, private bundle under ignored `.security-private/replacements/` and refuses overwrite. This work prepared that bundle with:

- Fresh database password and URL-encoded local/container connection URLs.
- Fresh signing secret.
- Fresh basic-auth password and bcrypt `.htpasswd` entry.

Files are owner-only (directory mode 0700; files 0600), outside the PostgreSQL-mounted backup tree. Existing originals and replacement candidates were moved there and the original manifest reverified intact. Values are never printed. These are **replacement candidates, not proof of rotation**. The bundle is not injected into existing `.env` files, containers or live accounts. Do not paste its contents into chat, Git, screenshots or public tickets.

## Account rotations — still require account/session access

No authenticated account-management tool was available for the services below. GitHub access is available; it does not grant access to these provider accounts. Do not use a leaked application token as account-management authority.

| Item | Required action | Completion evidence |
| --- | --- | --- |
| Broadcastify | Change exposed password; revoke sessions if supported; update worker environments. Review retained application logs because prior code printed credentials. If password was reused, rotate those accounts too. | Provider change confirmation and worker authentication using the new secret, without logging it |
| Cesium Ion | Revoke exposed token; issue restricted replacement with only needed assets/scopes and allowed URLs where supported. Supply `VITE_CESIUM_API_KEY` to every build/development environment and rebuild. | Old token revoked; new restricted token deployed; 3D view verified |
| Google Maps/Tiles historical key | Locate historical key in the provider console; revoke if still active. Configure replacement with API and HTTP-referrer/IP restrictions appropriate to frontend/backend usage; check quota/billing history. | Provider restrictions/revocation and replacement deployment verified |
| README/basic auth | Replace the deployed hash with the prepared bcrypt entry (or an equivalent fresh credential); ensure the actual active proxy config enforces auth if intended. Do not assume the ignored local hash equals the live one. | Active proxy configuration and new login verified; old credential rejected |
| Database | Back up and verify first. Coordinate role-password rotation and update every client/worker URI together. Never recreate/delete a volume to change a password. Use an interactive password-change mechanism that does not expose the password in argv/logs. | Role changed, clients reconnected and evidence still intact |
| Signing secret | Install prepared signing secret consistently across API/workers. Rotation may invalidate signed sessions/tokens; schedule accordingly. | Deployment restart/config confirmed and affected sessions handled |

FR24 keys were not confirmed as real exposed keys by this scan. Do not claim they were compromised or revoke them solely because an older checklist suggested it. If owner/provider evidence establishes exposure, rotate and update the existing wrapper's configuration without making unnecessary paid API calls.

## Configuration and deployment sequence

1. Obtain service-account access and revoke/replace the actual exposed credentials. New token values stay in local/private configuration.
2. Root ignored `.env` drives Compose. `DOCKER_DATABASE_URL` must use the container hostname `db`; non-Docker `DATABASE_URL` uses the real host/port. URL-encode database passwords. Keep the **existing** DB password until the role is actually rotated.
3. `backend/.env` supplies non-Docker backend and Alembic configuration through the same validated settings; root and backend files are not interchangeable. Set a generated `SECRET_KEY`. Blank template values intentionally do not boot the service. Alembic model imports also require `SECRET_KEY`; both CI jobs generate ephemeral test-only keys.
4. Before deploy, validate with `docker compose config --quiet` (do not print expanded secrets) and run tests/secret gates. Set a restricted `VITE_CESIUM_API_KEY` for frontend builds. It is browser-visible by design, not a private administrative token.
5. Review and publish the scoped branch through a PR targeting `dev`, with independent review and hosted gates. Do not deploy unreviewed partial changes.
6. Deploy only after credentials are installed. Verify API, radio worker, 3D view and authentication. Never run volume-deleting commands. This cleanup did not restart live services.

## Backup availability

`scripts/backup_database.sh` discovers exactly one running `db` container by Compose
canonical working-directory/service labels, excludes Compose one-offs, and uses
`docker exec` without parsing application variables. An explicit `COMPOSE_PROJECT_NAME`
adds a restriction; no project-name fallback is assumed. Relative `PROJECT_DIR` overrides
are canonicalized before output paths are built. Discovery errors or multiple matches fail closed.
No backup, restore, pruning or live database command was executed during remediation.

## Git history strategy

**Chosen interim strategy: retain history, rotate credentials first, and publish source cleanup through a normal reviewed PR.** No history rewrite or force push has been performed. Public historical secrets and personal references remain retrievable.

A full rewrite is a separate coordinated destructive/shared operation: choose all affected branches/tags, preserve a private evidence/provenance copy, notify collaborators, address open PRs, and arrange GitHub cached-PR/fork cleanup where possible. Deleting a few local commits or force-pushing only `dev` cannot remove copies in `main`, other branches, forks, caches or existing clones. Do not use a fresh repository as a claim that exposed credentials are safe.

The original-preservation manifest supports local provenance; it does not remove already-published personal information. Public flight analyses can still allow inference of a private target even when the explicit address is removed.

## Verification record

See `pii-phi-secrets-scan.md` for the original scan evidence. Its line numbers and counts describe the **pre-cleanup** state; it is not a live-state checklist.

- Provider revocations: **not completed; account access required**.
- Live database/signing/basic-auth changes: **not completed; deployment access and coordination required**.
- Shared history rewrite: **not performed; strategy confirmation required**.
- Local isolated backend regressions: **46 passed**, covering completed-template loading, process-env and dotenv-only offline Alembic, blank analysis URL rejection, settings, radio credential/log behavior, bootstrap failure/interruption recovery/symlink rejection/permissions, staged-blob collision/encoding/redaction tests and mocked backup discovery. No database or provider calls.
- Frontend unit regressions: **80 passed across 6 files**. Vitest now discovers only unit tests, not Playwright suites; stale widget selectors and fake-timer cleanup corrected. Existing React/testing-library and router deprecation warnings remain.
- Frontend TypeScript and ESLint: **passed**. Vite production build: **passed**; existing chunk-size and outdated Browserslist warnings remain. Build output (including the demo) passed a redacted Gitleaks scan; no source maps generated.
- Changed Python paths: Ruff F/ASYNC, Black and Bandit medium/high checks **passed**. Ruff reports existing deprecated configuration layout. `git diff --check` **passed**.
- Secret gate defaults to exact **index blobs**, preventing unstaged edits/deletions from hiding staged secrets. CI uses `--source checkout` to scan HEAD. Snapshot reads disable Git replacement objects. Parser/read errors fail closed without source-line tracebacks. Neither mode certifies history, ignored local files or credential validity.
- Both Compose files passed `docker compose --env-file /dev/null ... config --quiet` using synthetic variables only (no secret-file access or daemon needed).
- Full database-backed backend suite, container image builds and live smoke tests: **not run**, Docker daemon unavailable and deployment/account access absent.
- Initial independent pre-PR review identified eight actionable findings (configuration wiring, backup availability, staged-byte scanning, parser redaction, template validity, private storage, bootstrap recovery and blank analysis URL). A follow-up identified five remaining edge cases (dotenv-only Alembic, backup config independence, filesystem collisions, Python encodings and interrupted bundle publication). The next review found backup deployment-identity/relative-path issues, Git replacement-ref handling, and an encoding-test defect. The latest review returned **OK with notes**; full container IDs, CDPATH isolation and synthetic Git signing/hook isolation were subsequently addressed with regressions. An adjacent Git-isolation defect was then fixed using a shared fixture; all 46 tests also passed with hostile inherited Git routing variables. **Final independent source review passed with no unresolved findings** (run `a7c52052-2594-471f-a1a5-c74b57d720ac`). The reviewer did not rerun checks or attest an exact index/head snapshot; a reviewed-head attestation is still required before merge. No live changes or shared-history rewrite.
