# Security Review Record

Copy this to `secure-build/reviews/YYYY-MM-DD-release-name.md` for each release, fill it in, and commit it. For P1 static sites, sections 1, 2, 4 and 7 are enough.

This is your evidence. It is what shows a client, an auditor or yourself in a year why a release was judged fit to ship.

## 1. What was reviewed

| Field | Entry |
| --- | --- |
| Project | |
| Client (if any) | |
| Base profile | P1 / P2 / P3 / P4 |
| Client overlay | Yes / No |
| Release or version | |
| Commit reviewed | |
| Environment tested (never production unless authorised) | |
| Date | |
| Reviewed by | |
| AI tools used during build | |

## 2. Automated checks

Link the CI run for the commit above. All five should be green, or every failure explained in section 5.

| Check | Result | Link or note |
| --- | --- | --- |
| Secrets scan | Pass / Fail | |
| Dependency scan | Pass / Fail | |
| Code scan | Pass / Fail | |
| Borrowed code check | Pass / Fail | |
| SBOM produced | Yes / No | |
| Baseline scan of running site | Pass / Findings / Not run | |
| Full active scan | Pass / Findings / Not run | Scope entry: |

## 3. Supporting documents

| Document | Status | Location |
| --- | --- | --- |
| Field trust map | Done / Not needed / Missing | |
| Threat model | Done / Not needed / Missing | |
| Negative tests | Passing / Not needed / Missing | |
| Client testing authorisation | Signed / Not needed | |
| Borrowed code register, with an intake report for each item | Up to date / Nothing borrowed | `secure-build/third-party.toml` |

## 4. Checklist results

Use only the items your profile requires (see profiles). Status is one of: **Pass**, **Finding** (listed in section 5), **Accepted** (listed in section 6), **Not applicable** (say why).

| Item | Status | Evidence or note |
| --- | --- | --- |
| AC01 Getting in without an account | | |
| AC02 Becoming someone else | | |
| AC03 Giving yourself more power | | |
| AC04 Making the server run or fetch things | | |
| AC05 Attacking your other users | | |
| AC06 Getting data out | | |
| AC07 Abusing the business flow | | |
| AC08 Finding the keys | | |
| AC09 Coming in through a dependency | | |
| AC10 Running up the bill | | |
| AC11 Making it fail badly | | |
| AC12 Doing it without anyone noticing | | |
| AC13 Turning the AI against you | | |

## 5. Findings

Severity: **Critical** an outsider can take over accounts, become admin, or read or change other people's data without any special access. **High** the same but needs an ordinary account, or secrets or personal data exposed. **Medium** a missing defence that makes attacks easier. **Low** tidying and defence in depth.

Rule: Critical and High are fixed before release. Medium is fixed or moved to section 6. Low is tracked.

| ID | Item | Severity | What an attacker could do | Status | Fixed in commit |
| --- | --- | --- | --- | --- | --- |
| F1 | | | | | |

## 6. Accepted risks

A risk can only be accepted by someone with the authority to accept it. For client work that is a named person at the client, not you.

| Finding | Why accepted | Compensating control | Accepted by | Review by date |
| --- | --- | --- | --- | --- |
| | | | | |

## 7. Decision

| Field | Entry |
| --- | --- |
| Decision | Release / Release with accepted risks / Do not release |
| Signed off by | |
| Date | |
| Next review | |

## Standards this record evidences

ISO 27001:2022 A.8.25, A.8.26, A.8.29 and A.8.32. NIST SSDF PW.7, PW.8 and RV.1. For client work, keep alongside the contract and the testing authorisation.
