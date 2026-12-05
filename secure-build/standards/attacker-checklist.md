# Attacker Checklist for Secure Builds

Securxpert secure build framework · Version 0.3 draft · Nov 25, 2026

## Purpose

This is the core document of the framework. It lists what someone would actually try against a website, an application, an API or an automation, in roughly the order a tester works through them. Everything else in the framework is built from this list: the profiles, the AI coding instructions, the automated checks and the review record.

It is written in attacker terms on purpose. The standards mapping sits under each item so it can be cited to a client, but the list itself should make sense to anyone, not just a developer.

**Companion document**: the Third Party Code and AI Security Vetting Workflow covers what comes into a project from outside. This document covers what you build.

## Scope and permission

**Build checks** (reading code, static analysis, dependency and secret scanning) run on any project that has the framework installed.

**Active checks** (anything that probes a running site: ZAP, Nuclei, manual testing, authorisation testing against live endpoints) only ever run against:

- A project owned by Securxpert, or
- A client system with express written permission, recorded in the project's scope file before the run, naming the target, the permitted activity and the dates

No exceptions and no verbal authorisation. Scanning anything outside that is an offence under the Computer Misuse Act 1990. The active scan workflow in this framework refuses to run unless the scope file authorises the exact target, activity and date.

## How to read each item

- **ID**: AC01 to AC13, used everywhere else in the framework so findings trace back here
- **What they try**: the attack in plain language
- **What stops it**: the control, stated as something you can check
- **Caught by**: Tools, Human, or Both. "Tools" means an automated scan finds it reliably. "Human" means someone has to understand what the application is supposed to allow, and no scanner can do that
- **Automated coverage**: which part of the framework's automation helps, if any
- **Maps to**: standards references for client reporting

Which items apply to which kind of build is set in the profiles document, not here.

---

## AC01. Getting in without an account

**What they try.** Guess or reuse passwords against the login page with unlimited attempts. Find a default or test account still enabled. Type an admin address directly rather than going through the menu. Abuse the password reset flow to take over someone else's account. For a static site, the "login" is your hosting, DNS, domain registrar and GitHub accounts: take over any of those and they own the site without touching its code.

**What stops it.** Rate limiting and lockout on sign in, sign up and reset. No default, test or seeded accounts in production. Every page and endpoint protected by a check on the server, never just a hidden link. Reset tokens that are single use, time limited, and sent only to the address already on file. Multi factor authentication on anything administrative, including the hosting, DNS, registrar and code repository accounts.

**Caught by.** Both. Tools find reachable admin paths and some missing limits. A human checks the reset flow and the accounts around the site.

**Automated coverage.** Active scan (partial). Code scan (partial).

**Maps to.** OWASP Top 10:2025 A07 Authentication Failures and A01 Broken Access Control. API Security Top 10 2023 API2 Broken Authentication. ASVS 5.0 chapters on Authentication and Session Management.

---

## AC02. Becoming someone else

**What they try.** Change a reference in the address bar or in a request from their own record to someone else's, and see whether the data comes back. Steal, forge or replay a session token. Keep using a session after logging out.

**What stops it.** Every request that touches a record checks that the logged in user is allowed that specific record, not just that they are logged in. Session tokens are random and long, held in cookies marked HttpOnly, Secure and SameSite, replaced on login and cancelled on logout. Signed tokens are verified with the algorithm fixed by the server, never read from the token itself.

**Caught by.** Human. This is the most common serious finding in penetration testing and scanners are poor at it, because only a person knows which records a given user should see. It needs a deliberate test: user A tries to read, change and delete user B's records and must be refused every time.

**Automated coverage.** Code scan (cookie and token settings only). Negative tests (the real control).

**Maps to.** OWASP Top 10:2025 A01 Broken Access Control. API Security Top 10 2023 API1 Broken Object Level Authorization. ASVS 5.0 chapters on Authorization, Session Management and Self Contained Tokens.

---

## AC03. Giving yourself more power

**What they try.** Send extra data with an ordinary request, such as a field that sets their own account to administrator, and see whether the server accepts it. Call an admin function as a normal user because the only thing hiding it was the menu. Edit a value in the page before submitting it, such as a price, a quantity or an account reference.

**What stops it.** The server decides what a user is and may do by looking it up itself. Nothing in the incoming request influences a user's role, permissions, ownership or tenancy. Each endpoint accepts a named list of fields and rejects anything else rather than quietly saving it. Prices, totals and entitlements are recalculated on the server and never trusted from the browser.

**Caught by.** Both, but mostly Human. Some coding patterns are detectable automatically. Whether a particular field should be writable by a customer is a question about your data, settled at design time in the field trust map and then tested.

**Automated coverage.** Code scan (common patterns such as saving a whole request body). Negative tests (the real control).

**Maps to.** OWASP Top 10:2025 A01 Broken Access Control and A06 Insecure Design. API Security Top 10 2023 API3 Broken Object Property Level Authorization and API5 Broken Function Level Authorization. ASVS 5.0 chapters on Authorization and on Validation and Business Logic.

---

## AC04. Making the server run or fetch things

**What they try.** Put database commands, system commands or template code into a field and get the server to run them. Give the server a web address and have it fetch something for them, typically an internal system or a cloud metadata service that is not reachable from outside.

**What stops it.** Database queries are parameterised, never assembled from user input as text. No user input reaches a system command. Where the server fetches an address supplied by a user, the destination is checked against an allowlist and internal addresses are blocked. Uploaded files are checked by their content, stored outside the public web folder and never executed.

**Caught by.** Both. Static analysis and active scanning find these well, which is why they are largely solved in well built applications.

**Automated coverage.** Code scan. Active scan.

**Maps to.** OWASP Top 10:2025 A05 Injection and A01 Broken Access Control (which now includes server side request forgery). API Security Top 10 2023 API7 Server Side Request Forgery. ASVS 5.0 chapters on Encoding and Sanitization and on File Handling.

---

## AC05. Attacking your other users through the site

**What they try.** Plant content that runs in another user's browser when they view a page, stealing their session or acting as them. Trick a logged in user's browser into sending a request they never meant to send. Load the site invisibly inside another page to capture clicks.

**What stops it.** Everything displayed is encoded for where it appears. A content security policy is set and tested. Requests that change something need a token an attacker cannot guess, or an equivalent protection. Framing by other sites is blocked. Rich text from users is cleaned by a maintained library, never a homemade filter.

**Caught by.** Both. Tools find missing headers and many injection points. A human checks the places where content is deliberately shown as formatted markup.

**Automated coverage.** Code scan. Active scan.

**Maps to.** OWASP Top 10:2025 A05 Injection and A02 Security Misconfiguration. ASVS 5.0 chapters on Web Frontend Security and on Encoding and Sanitization.

---

## AC06. Getting data out

**What they try.** Read error messages for database details, file paths and version numbers. Browse open folders. Find configuration files, backups, exports or source maps left reachable. Call the API directly and collect fields the page never shows, such as password hashes, internal notes or other customers' details. Find cloud storage left public.

**What stops it.** Users see plain errors with no internal detail, and the detail goes to the logs. Folder listing is off. No configuration, backup or export files are reachable over the web. API responses are built from an explicit list of fields rather than by returning whole database records. Storage defaults to private and is checked.

**Caught by.** Both. Tools find exposed files, open folders and public storage. A human compares what the API returns with what the page needs.

**Automated coverage.** Active scan. Code scan (debug mode and stack traces).

**Maps to.** OWASP Top 10:2025 A02 Security Misconfiguration and A01 Broken Access Control. API Security Top 10 2023 API3. ASVS 5.0 chapters on Configuration and Data Protection.

---

## AC07. Abusing the business flow

**What they try.** Nothing technically broken, just the order of steps not enforced. Skip the payment step and land on the confirmation page. Reuse a one time code or a discount. Order a negative quantity and get money back. Submit the last step of a form without the earlier ones. Repeat a legitimate action thousands of times to drain stock, scrape data or use up a free allowance.

**What stops it.** The state of each flow is held on the server, and each step checks the previous one genuinely completed. Quantities, amounts and totals are checked for sign and range. One time values are marked used the first time. Sensitive flows are rate limited per account as well as per address.

**Caught by.** Human, entirely. A scanner has no idea what your business is supposed to allow. This is where a penetration test earns its fee.

**Automated coverage.** Negative tests, once someone has written down what must not be possible.

**Maps to.** OWASP Top 10:2025 A06 Insecure Design and A01 Broken Access Control. API Security Top 10 2023 API6 Unrestricted Access to Sensitive Business Flows. ASVS 5.0 chapter on Validation and Business Logic.

---

## AC08. Finding the keys

**What they try.** Read the repository for passwords, API keys and tokens. Read the repository history, where a key removed in a later change is still sitting in an earlier one. Read what the browser downloads, where keys are often embedded in frontend code by mistake. Read environment files left on the server. Or sit in the middle of a connection where the code has switched off certificate checks.

**What stops it.** No secrets in source, ever, including history. Secrets kept in a secret store or the hosting platform's settings. Separate credentials for each environment, and production credentials never present on a development machine or in an AI coding session. Any key that has been exposed is replaced, not just deleted. Certificate checks are never switched off. Secret scanning runs on every change.

**Caught by.** Tools, reliably. This one should never reach production.

**Automated coverage.** Secrets scan. Code scan (hardcoded signing keys, certificate checks off).

**Maps to.** OWASP Top 10:2025 A02 Security Misconfiguration and A04 Cryptographic Failures. ASVS 5.0 chapters on Configuration, Cryptography and Secure Communication.

---

## AC09. Coming in through something you depend on

**What they try.** Find an old library in the application with a published flaw and use the published exploit. Compromise a package the project installs, or publish a package with a name close to a real one and wait for a typing mistake, or for an AI assistant to suggest a package that does not exist.

**What stops it.** Every dependency pinned to a fixed version with a committed lockfile. Dependency scanning with alerts dealt with rather than ignored. Any package an AI assistant suggests is confirmed on the official registry under exactly that name before installing. New releases are left for a cooling off period before adoption. A software bill of materials for each release. The full vetting workflow for anything new. Code borrowed from other repositories, including themes, components and skills, goes through the intake check, is pinned to the exact version reviewed, fingerprinted, and watched for updates, so the owner cannot change it under you.

**Caught by.** Tools for known flaws. Human for judging whether a dependency deserves trust in the first place.

**Automated coverage.** Dependency scan. SBOM. Dependabot with a cooling off period. Borrowed code check on every change, and a weekly watch for updates to borrowed code.

**Maps to.** OWASP Top 10:2025 A03 Software Supply Chain Failures and A08 Software or Data Integrity Failures. NIST SSDF. SLSA.

---

## AC10. Running up the bill or knocking it over

**What they try.** Hammer an expensive endpoint until the service falls over or the hosting bill climbs. Upload very large files or deeply nested data to exhaust memory. Call anything that uses a paid AI model in a loop.

**What stops it.** Rate limits on every public endpoint, tighter on expensive ones. Size limits on uploads and requests. Hard spending caps and budget alerts on every paid service, especially AI model calls. Timeouts on outgoing calls.

**Caught by.** Both. Tools confirm limits exist. A human decides what the limits should be.

**Automated coverage.** Minimal. Mostly a design and configuration check.

**Maps to.** OWASP Top 10:2025 A06 Insecure Design and A02 Security Misconfiguration. API Security Top 10 2023 API4 Unrestricted Resource Consumption.

---

## AC11. Making it fail badly

**What they try.** Send broken, empty, oversized or unexpected input and watch what happens when something goes wrong. The prize is a failure that opens rather than closes: a permission check that errors and lets the request through, a payment that fails but still delivers, a half finished update that leaves data inconsistent.

**What stops it.** Errors are handled deliberately, not caught and ignored. Anything that cannot be completed is refused rather than allowed. Changes touching several records either all complete or all roll back. Failures are logged with enough detail to investigate.

**Caught by.** Both. Tools find crashes. A human decides whether the behaviour on failure was safe.

**Automated coverage.** Minimal.

**Maps to.** OWASP Top 10:2025 A10 Mishandling of Exceptional Conditions (new in 2025) and A09 Security Logging and Alerting Failures.

---

## AC12. Doing it all without anyone noticing

**What they try.** Everything above, repeatedly, over weeks, relying on nothing being recorded and nobody being alerted. A failed attack that was never logged is a free rehearsal for the one that works.

**What stops it.** Sign ins, permission failures, admin actions and payments are logged with who, what and when. Logs are kept somewhere the application cannot edit, for long enough to investigate. Alerts on the patterns that matter, such as repeated permission failures from one account. No secrets, and no more personal data than needed, written to logs.

**Caught by.** Human. Easy to check and almost always missing from AI generated code, because no feature request ever mentions it.

**Automated coverage.** None.

**Maps to.** OWASP Top 10:2025 A09 Security Logging and Alerting Failures. ASVS 5.0 chapter on Security Logging and Error Handling. UK GDPR accountability.

---

## AC13. Turning the AI against you

Applies to any build with a model, chatbot, agent or retrieval feature in it, and to any automation that lets a model take actions.

**What they try.** Hide instructions in content the model will read, such as a web page, an uploaded document, an email or a database field, so the model follows the attacker instead of the user. Get the model to reveal its instructions or other users' data. Get the model to use its tools against the system, such as calling an internal API, writing to a database or sending a message. Poison the data the model retrieves.

**What stops it.** Model output is treated as untrusted and checked before it reaches a database, a command, a browser or another service. Retrieved content is kept clearly separate from instructions. The model has the fewest tools possible, read only wherever possible, and anything irreversible needs a person to approve it. No secrets in the system prompt, on the assumption it can be extracted. Spending limits per user and per session. Prompts, tool calls and outputs logged for audit within data protection rules.

**Caught by.** Human. Automated tooling here is immature. It is also the part most worth your attention commercially.

**Automated coverage.** None reliable.

**Maps to.** OWASP Top 10 for LLM Applications 2026, especially prompt injection, sensitive information disclosure, excessive agency and supply chain. OWASP Top 10 for Agentic Applications. NIST SP 800-218A. ISO/IEC 42001. EU AI Act Article 15.

---

## What only a human penetration test finds

AC02, AC03, AC07 and AC13 are logic problems. A scanner does not know what your application is supposed to allow, so it cannot tell a working feature from an abuse of one. Automated checks, a careful AI review and deliberate negative tests will cover most of this cheaply. For a client system handling money, personal data or anything regulated, an independent test before go live is still the right call. The value of this framework is that the test then finds very little.

## Standards editions used

Check each before quoting it to a client.

| Reference | Edition used | Recheck |
| --- | --- | --- |
| OWASP Top 10 | 2025 (eighth edition) | Nov 2027 |
| OWASP API Security Top 10 | 2023 | Nov 2027 |
| OWASP Top 10 for LLM Applications | 2026 (published August 2026) | May 2027 |
| OWASP ASVS | 5.0.0 (May 2025) | Nov 2027 |
| NIST SSDF | SP 800-218, with AI profile SP 800-218A | Nov 2027 |

ASVS chapters are referenced by name rather than number. Confirm identifiers against 5.0.0 before putting them in a client report, since numbering changed in the 5.0 restructure.

## Change log

| Version | Date | Change |
| --- | --- | --- |
| 0.1 | Nov 25, 2026 | First draft, thirteen items |
| 0.2 | Nov 25, 2026 | Added IDs AC01 to AC13, automated coverage lines, hosting and DNS accounts under AC01, certificate checks under AC08, API Top 10 references, profiles moved to their own document |
| 0.3 | Nov 25, 2026 | AC09 now covers borrowed code: intake check, pinning, fingerprints and the weekly watch |
