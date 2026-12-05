# Client Testing Authorisation

Required before any active testing of a client system, including the passive baseline scan. Get it signed, store the signed copy with the engagement records, then add the matching entry to `secure-build/scope.toml` with the reference number below.

**This is a starting template, not legal advice.** Have it reviewed against your contract terms or master services agreement before first use.

## 1. Reference

| Field | Entry |
| --- | --- |
| Authorisation reference | SXP-YYYY-NNN |
| Engagement or contract reference | |
| Date issued | |

## 2. Parties

| Field | Client | Securxpert Ltd |
| --- | --- | --- |
| Organisation legal name | | Securxpert Ltd |
| Authorised signatory name | | |
| Role | | Director |
| Email | | |

The client signatory must have authority over the systems listed. If any system is hosted or operated by a third party (a cloud provider, managed service provider, SaaS vendor or hosting company), the client confirms that it has permission to authorise testing of it, or attaches that third party's permission. Check the hosting provider's own testing policy: most large cloud providers allow testing of your own resources without asking, but not all services are covered.

## 3. What may be tested

| System | Exact URL or address | Environment (test, staging, production) | Whole host or path only |
| --- | --- | --- | --- |
| | | | |

**Out of scope**, and must not be tested:

| System or path | Reason |
| --- | --- |
| | |

## 4. What kind of testing

Tick each permitted activity.

- [ ] **Baseline scan**: crawls the site and observes responses. Sends no attack payloads
- [ ] **Exposure check**: checks for known exposed files and misconfigurations. Non intrusive. Requires the whole host to be in scope
- [ ] **Full active scan**: sends attack payloads such as injection attempts. May create junk data, trigger alerts and slow the service. Test or staging environments only unless explicitly agreed below
- [ ] **Authenticated testing** with test accounts provided by the client
- [ ] **Manual testing** of access control and business logic

Not permitted under any circumstances: denial of service, social engineering, physical access, testing of systems not listed in section 3, and any action intended to access, change or remove real personal data.

Full active scanning of production agreed: Yes / No. If yes, conditions:

## 5. When

| Field | Entry |
| --- | --- |
| Start date | |
| End date | |
| Permitted hours (and time zone) | |
| Blackout periods | |

## 6. Where testing comes from

Scans run from GitHub hosted servers whose IP addresses change and cannot be listed in advance. If the client needs to allowlist or identify fixed source addresses, testing will run from a fixed host instead, and its addresses are:

| Source | Addresses |
| --- | --- |
| | |

## 7. Contacts and stopping

| Role | Name | Phone | Email |
| --- | --- | --- | --- |
| Client technical contact | | | |
| Client out of hours contact | | | |
| Securxpert tester | | | |

Testing stops immediately if: the client asks, the service degrades, real personal data is encountered, or anything outside section 3 is reached. The client is told within one hour.

## 8. Data handling

- Findings and reports are confidential to the client and Securxpert.
- Any personal data encountered is not copied or kept, beyond what is strictly needed to evidence a finding, and is deleted at the end of the engagement.
- Scan reports are kept for the engagement retention period: ____ months.
- Dependency names and versions from the client's code are checked against Google's public OSV vulnerability service. No source code leaves GitHub. The client may ask for offline checking instead.

## 9. Signatures

| | Client | Securxpert Ltd |
| --- | --- | --- |
| Name | | |
| Signature | | |
| Date | | |
