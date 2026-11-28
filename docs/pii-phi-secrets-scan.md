# Secrets, PII and PHI scan findings

> **Redacted report.** Passwords, tokens, hashes, personal email addresses, street addresses and precise personal-location coordinates are intentionally omitted. File/line references identify where to inspect them locally. Credential validity was **not** tested. No remediation, credential rotation, database changes, commits or pushes were performed.

## Scope and tools

- Scan date: 2026-11-27 (local system date).
- Repository: `phx-helicopter-tracker`; branch `dev`; HEAD `8e0d877f357800c3b0c5e631514d6527167b6b03`.
- **[Gitleaks](https://github.com/gitleaks/gitleaks) 8.30.1**, using default rules and full redaction: current working files and reachable Git history across all local refs (`--all --full-history`). Gitleaks reported 331 commits scanned; `git rev-list --all --count` returned 335 reachable commits. A scan count does not mean every commit contained a scannable patch.
- **[Microsoft Presidio Analyzer](https://github.com/microsoft/presidio) 2.2.366**, installed in an isolated temporary Python 3.12 environment. Used its local email, US phone, SSN, credit-card, bank-number, IP-address and medical-license recognizers directly, without an NLP model. Added street-address and health-keyword pattern recognizers, plus password/secret assignment and credential-in-URL heuristics.
- Current-file coverage: **546 UTF-8 text files, 162,073,033 bytes** (469 tracked files and 77 local/untracked/ignored files). Includes local configuration, IDE metadata, agent notes, imports and frontend build output. Dependencies and caches were excluded.
- Detection ran locally. Web requests researched the tools and downloaded packages; repository content was not sent to an external scanner. No live service or database was queried.
- An existing untracked `PROJECT_APPLICATION_OVERVIEW.md` was left unchanged.

## Summary

| Result | Count / assessment |
| --- | --- |
| Gitleaks current-file matches | **6 occurrences**, principally a Broadcastify password and Cesium token copies |
| Gitleaks history matches | **35 occurrences**: 19 generic-key, 12 JWT, 4 Google-key matches; includes one prose false positive |
| Additional credential concerns | Basic-auth password in README, password hash, database password literals, predictable application signing-secret defaults |
| Personal data | Residential target address/coordinates, account email identifier, and personal lawsuit narrative |
| PHI | **No confirmed PHI identified in scanned text**; this is not a PHI-free certification |

Counts are detector occurrences, **not unique credentials, people, confirmed exposures or active accounts**. Repeated versions, build artifacts and source maps multiply matches.

## Credential and secret findings

### S1 — Broadcastify account password in tracked source

**Priority: High. Classification: confirmed credential literal; activity unknown.**

- `backend/app/workers/radio_tasks.py:26–27`: account email and literal password. Gitleaks flags the password at line 27.
- `backend/app/core/config.py:14–15`: account email and password default also present. Presidio detects the email; supplemental assignment scanning catches the password that Gitleaks did not report at this location.
- History contains password occurrences in the worker and multiple now-removed Broadcastify diagnostic/test scripts (see history appendix).

The worker's fallback contains a literal even when an environment variable may override it. Existence in history remains relevant regardless of current deployment configuration. Do not infer that the account still works.

### S2 — Cesium Ion token embedded in frontend source and generated output

**Priority: High, subject to actual token permissions. Classification: token-shaped credential; permissions and activity unverified.**

Current matches:

| File | Line | Role |
| --- | ---: | --- |
| `frontend/src/components/FlightVisualization3DCesiumFixed.tsx` | 427 | Hardcoded fallback token |
| `frontend/public/3dtest.html` | 15 | Static test-page token |
| `frontend/dist/3dtest.html` | 15 | Built copy of static test page |
| `frontend/dist/assets/index-b01c7300.js` | 436 | Built application token |
| `frontend/dist/assets/index-b01c7300.js.map` | 1 | Source-map copy |

The JWT payloads inspected locally contain issuance/identifier fields but no `exp` field; absence of that field does **not** prove the token is active or cannot expire server-side. Frontend tokens are visible to browser users by design; appropriate public-token scopes, quotas and restrictions determine the practical impact.

This is already documented in `docs/plans/backlog/rotate-cesium-ion-token.md`. That document is historical context, not evidence that rotation has happened.

### S3 — Basic-auth password embedded in the README URL

**Priority: High if reused or active. Classification: confirmed URL credential literal.**

- `README.md:5`: live-demo link includes a username and password in URL userinfo. Supplemental URL scanning catches this; Gitleaks did not report it.
- `frontend/.htpasswd:1`: one non-empty Apache MD5 (`$apr1$`) password-hash entry is present. The hash is not reproduced and was not cracked.
- `frontend/nginx.conf:12–13`: basic-auth directives are commented out in this checked-in configuration. This does not establish the live site's authentication state or whether the README password matches the hash.

### S4 — Database passwords embedded in operational configuration and scripts

**Priority: Medium; deployment exposure and reuse unknown. Classification: literal/default credentials, not verified production secrets.**

Representative operational locations:

| File | Lines | Evidence |
| --- | --- | --- |
| `docker-compose.yml` | 7, 57, 84, 114, 142 | Database password and credential-bearing connection URLs |
| `transcription-worker/docker-compose.yml` | 9, 57, 84, 111, 139 | Database password and credential-bearing connection URLs |
| `backend/app/core/config.py` | 19 | Default connection URL containing a password |
| `backend/alembic.ini` | 63 | Migration connection URL containing a password |
| `analyze_pre_entry_behavior.py` | 19 | Literal database password argument |
| `backend/scripts/update_ground_elevation.py` | 23 | Default connection URL containing a password |

Related values also appear in examples, setup instructions and test configuration. These include `.env.example:11`, `backend/.env.example:14`, `backend/setup.sh:44`, `backend/README.md:160`, `backend/docs/MIGRATIONS.md:212`, `transcription-worker/.env.example:9`, `transcription-worker/README.md:57`, and `transcription-worker/NETWORK_SHARE_SETUP.md:221`. CI/test credentials are lower-risk fixtures unless reused outside tests.

### S5 — Predictable application signing-secret defaults

**Priority: Medium; whether defaults are used at runtime is unknown. Classification: public default/placeholder secret.**

- `backend/app/core/config.py:10`: literal default for `SECRET_KEY` with recognizable default/placeholder wording.
- `.env.example:17`, `backend/.env.example:20`, `backend/setup.sh:41`: signing-secret literals/defaults.
- Initial local-file scan also recorded `backend/.env:20` as a signing-secret literal candidate and `backend/.env:14` as a password-bearing connection URL. The API-key and Broadcastify fields were classified as placeholders during the initial inspection, not confirmed active keys.

**Inspection limitation:** a safety guard subsequently blocked a follow-up comparison involving `.env` with `secret.basename.env`. The blocked access was not retried or bypassed. No claim is made that the local signing secret equals any source default or that the environment is fully verified.

### S6 — Google API key in Git history

**Priority: Medium; actual scopes, restrictions, revocation and billing exposure unknown. Classification: provider-format key candidate in historical build output.**

- `frontend/dist/assets/index-f2e1282c.js:121,193` in commits `5e540ca1d32e` and `2cb4ac60fcc2`.
- Four Gitleaks `gcp-api-key` occurrences; repeated occurrences may represent the same key.
- No `gcp-api-key` match was reported in the current snapshot. That does not establish revocation or prove absence of all Google credentials.

## PII and PHI findings

### P1 — Residential target address and precise coordinates

**Classification: personal-location information; high confidence for explicitly labeled target locations.**

- `analyze_pre_entry_behavior.py:3–4,22–23`: street address and target coordinates.
- `comprehensive_surveillance_report.md:2,4,1319`: residential target address/coordinates tied to surveillance analysis.
- `suspicious_flights_report.md:1,4`: target address and coordinates.

The address and coordinates are not repeated here. Raw flight/import files and public map geometry also contain nearby numeric coordinates; matching a coordinate fragment alone does **not** establish that those files identify a resident. Preserve original evidence rather than silently editing exports.

### P2 — Personal account email identifier

**Classification: account-identifying PII.**

- `backend/app/core/config.py:14`.
- `backend/app/workers/radio_tasks.py:26`.

These identifiers are associated with the credential literals in S1. Email values are redacted from this report.

### P3 — Personal lawsuit narrative

**Classification: potentially sensitive personal/legal context; manual finding, not automated name recognition.**

- `docs/lawsuit-research.md:10–18`: family relationship, residence-related account, occupation and described surveillance incident.
- Public professional names and organizational contacts appear elsewhere in the same document. Their presence is not by itself a confidential-data leak.

### P4 — Public contacts and technical identifiers: informational / false-positive triage

- `docs/lawsuit-research.md:88,170,179,187,198` and `.claude/commands/foia-request.md:22–23` contain public organizational phone/email contacts. Detected PII syntax, but not established private identifiers.
- Example email values in templates are placeholders.
- `README.md:5` and `.idea/workspace.xml:34` produced email-shaped matches from URL/SSH syntax; they are not ordinary personal email findings.
- Private/local IPs in worker setup documents are infrastructure metadata, not automatically personal information. Some IP matches instead come from version strings or CSS values.

### PHI assessment

The health-keyword scan returned nine occurrences. Reviewed contexts were software troubleshooting terms such as “diagnosed” and generic health-program text (`frontend/src/pages/CostAnalysisPage.tsx:318`), including build/source-map duplicates. No reviewed hit linked an identifiable person to a diagnosis, treatment or medical record.

Medical-license detector hits were dependency hash fragments. SSN and credit-card candidates occurred in generated code or geographic coordinate data, without corroborating personal/financial context. These are not reported as confirmed SSNs, financial records or PHI.

## Automated PII candidate counts before triage

| Entity / pattern | Raw occurrences | Interpretation |
| --- | ---: | --- |
| Email address | 16 | Mix of account identifier, public contacts, templates and URL syntax |
| US phone number | 39 | Public contacts plus numeric/metadata false positives |
| US SSN | 53 | Generated JS/source-map numeric matches; no confirmed SSN |
| Credit card | 1,830 | Geographic coordinate fragments; no confirmed card data |
| US bank number | 41,213 | Broad numeric matching across coordinates, timestamps, code and hashes; no confirmed bank data |
| Medical license | 148 | Dependency-lockfile hash fragments |
| IP address | 135 | Infrastructure addresses plus version/CSS false positives |
| Street-address pattern | 10 | True residential target references plus comments such as “secondary street” |
| Health-context pattern | 9 | Troubleshooting language and generic health-program text |

Supplemental credential heuristics produced 185 occurrences: 105 literal candidates, 78 placeholders/references and two empty values. Literal candidates also include type annotations, variable references, dependency extra names and generated-library constants; **105 is not a confirmed-secret count**. These raw candidates were triaged into the findings above rather than copied into a misleading leak list.

## Gitleaks history appendix

Commit IDs and line numbers below refer to the historical file version, not current HEAD. Values, author details and commit messages are omitted.

| Rule | Historical file | Matches | Representative commit(s) |
| --- | --- | ---: | --- |
| `generic-api-key` | `backend/app/workers/radio_tasks.py` | 4 | `62d417044cc1`, `d76e2b2ee8b2`, `81614e235e48`, `80019793f240` |
| `generic-api-key` | `backend/check_archive_structure.py:11` | 2 | `81614e235e48`, `80019793f240` |
| `generic-api-key` | `backend/test_broadcastify_ajax.py:11` | 2 | `81614e235e48`, `80019793f240` |
| `generic-api-key` | `backend/test_broadcastify_advanced.py:10` | 2 | `81614e235e48`, `80019793f240` |
| `generic-api-key` | `backend/test_broadcastify_detailed.py:12` | 2 | `81614e235e48`, `80019793f240` |
| `generic-api-key` | `backend/test_download_final.py:11` | 2 | `81614e235e48`, `80019793f240` |
| `generic-api-key` | `backend/test_premium_download.py:11` | 2 | `81614e235e48`, `80019793f240` |
| `generic-api-key` | `backend/test_premium_verify.py:12` | 2 | `81614e235e48`, `80019793f240` |
| `jwt` | `frontend/src/components/FlightVisualization3DCesiumFixed.tsx` | 5 | `8aa0b1026aaf`, `b836452bbd7a`, `c318ed7adb48`, `8eef60a39457`, `b02db734f190` |
| `jwt` | `frontend/public/3dtest.html:15` | 1 | `8aa0b1026aaf` |
| `jwt` | `frontend/src/components/FlightVisualization3DCesium.tsx:86` | 2 | `8eef60a39457`, `b02db734f190` |
| `jwt` | `frontend/src/components/FlightVisualization3DCesiumNative.tsx:5` | 2 | `8eef60a39457`, `b02db734f190` |
| `jwt` | `frontend/src/components/FlightVisualization3DCesiumNPM.tsx:54` | 2 | `8eef60a39457`, `b02db734f190` |
| `gcp-api-key` | `frontend/dist/assets/index-f2e1282c.js:121,193` | 4 | `5e540ca1d32e`, `2cb4ac60fcc2` |
| `generic-api-key` | `.claude/agents/security-reviewer.md:3` | 1 | `1726d14d31f5` — false positive in descriptive prose about reviewing credentials |

## Reproducibility and limitations

Artifacts were generated in `/tmp/phx-sensitive-scan.8FYp1w/` using a private temporary workspace. The temporary `snapshot/` contains copies of scanned source/config files and is **sensitive**, unlike this redacted report; it was not added to Git. Temporary artifacts are not durable and should not be shared indiscriminately.

- `scan.py`: local inventory/Presidio/heuristic scan; writes candidate metadata without detected values.
- `local-findings.json`: candidate locations/types, inventory and skipped-file list.
- `gitleaks-dir.json`, `gitleaks-git.json`: Gitleaks reports generated with `--redact`.

Commands used for Gitleaks:

```sh
gitleaks dir --redact --no-banner --report-format json \
  --report-path /tmp/phx-sensitive-scan.8FYp1w/gitleaks-dir.json \
  /tmp/phx-sensitive-scan.8FYp1w/snapshot

gitleaks git --log-opts='--all --full-history' --redact --no-banner \
  --report-format json \
  --report-path /tmp/phx-sensitive-scan.8FYp1w/gitleaks-git.json .
```

Both Gitleaks commands returned exit status **1 because matches were found**; scanning completed.

Coverage limitations:

1. Excluded directories: `.git` from current-file scanning (history scanned separately), `node_modules`, `.venv`, `venv`, `__pycache__`, `.ruff_cache`, `.pytest_cache`, `.mypy_cache`, `.cache`. No symlink traversal. Text files over 10 MiB would be skipped; none were skipped for that reason.
2. Nine binary/non-text files were skipped: four `.DS_Store` files; an IDE schema ZIP; `.remember/logs/logs-2026-11.tar.gz`; two test screenshots; and one test video. No archive extraction, OCR, audio transcription or video inspection was performed.
3. No database, Docker volume, external backup, running-service environment, remote-only ref, dangling Git object or files outside the repository were scanned. PII/PHI detection covered current files, **not Git history**; history scanning was for secrets only.
4. No NLP name recognition, comprehensive date-of-birth recognition or clinical PHI model was used. Names and free-form medical narrative can be missed; raw heuristic scores are not calibrated probabilities.
5. Default Gitleaks rule allowlists and ignore behavior remain applicable. A clean provider-rule result is not proof that all passwords or tokens are absent; supplemental checks found examples it missed.
6. Deployment state, credential permissions, revocation, password reuse and public accessibility were not verified. Priorities reflect the kind of data found, not proof of exploitation.
7. Follow-up `.env` comparison was blocked as described in S5. Source/configuration/evidence files were otherwise left unchanged.
