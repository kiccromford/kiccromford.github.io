# Profiles

Securxpert secure build framework · Version 0.1 draft · Nov 25, 2026

## Why profiles

Holding a one page brochure site to the same list as a payments app wastes time and, worse, teaches you to tick boxes without reading them. A profile says which checklist items apply to a given kind of build and how deep the check goes.

Every project gets **one base profile**, set in `secure-build/config.toml`. Client work also gets the **client overlay** on top, whatever the base profile is.

## Choosing the base profile

Answer these in order and stop at the first yes.

1. Does it use an AI model, chatbot, agent or retrieval feature, or let a model take actions? **P4 App with AI features**
2. Do people sign in, or does it store data people submit? **P3 App with logins**
3. Is it a script, scheduled job, integration or automation that holds credentials or calls other systems? **P2 Automation or script**
4. Otherwise, a site that only serves pages. **P1 Static site**

If in doubt, go one profile up. An automation that uses a model to decide what to do is P4, not P2.

| Profile | Typical examples | ASVS target |
| --- | --- | --- |
| P1 Static site | Company site, landing page, documentation site, portfolio | Not applicable |
| P2 Automation or script | Scheduled job, n8n or Zapier style flow, data sync between two services, a command line tool | Not applicable |
| P3 App with logins | Booking system, member portal, internal admin tool, church or club app with accounts | Level 1, Level 2 where personal data is stored |
| P4 App with AI features | Chatbot, assistant inside an app, document Q&A, an agent with tools | Level 2 |

## Which items apply

**R** required. **C** conditional: required if the build has that feature (noted underneath). **N** not needed.

| Item | P1 Static | P2 Automation | P3 Logins | P4 AI |
| --- | --- | --- | --- | --- |
| AC01 Getting in without an account | R | C1 | R | R |
| AC02 Becoming someone else | N | N | R | R |
| AC03 Giving yourself more power | N | C2 | R | R |
| AC04 Making the server run or fetch things | C3 | R | R | R |
| AC05 Attacking your other users | R | N | R | R |
| AC06 Getting data out | R | R | R | R |
| AC07 Abusing the business flow | N | C4 | R | R |
| AC08 Finding the keys | R | R | R | R |
| AC09 Coming in through a dependency | R | R | R | R |
| AC10 Running up the bill | C3 | R | R | R |
| AC11 Making it fail badly | N | R | R | R |
| AC12 Doing it without anyone noticing | C5 | R | R | R |
| AC13 Turning the AI against you | N | C6 | C6 | R |

**Conditions**

- **C1** The accounts the automation runs under: least privilege, no shared personal logins, tokens that expire.
- **C2** Where the automation takes input from people or other systems and uses it to decide what to do or whose data to touch.
- **C3** Where the site has a contact form, serverless function, search or anything else that runs on a server.
- **C4** Where the automation moves money, stock, bookings or anything else where the order of steps matters.
- **C5** Hosting and DNS account activity, and form submissions if there are any.
- **C6** Where any AI feature is added. If it is, the project should really be P4.

For P1, AC01 means the accounts around the site: hosting, DNS, domain registrar, GitHub and any CMS. These need multi factor authentication and should not be shared.

## Depth of check by profile

| Activity | P1 | P2 | P3 | P4 |
| --- | --- | --- | --- | --- |
| Automated checks on every change (secrets, dependencies, code scan, SBOM) | Yes | Yes | Yes | Yes |
| AI review against the checklist before each release | Yes | Yes | Yes | Yes |
| Field trust map | No | If C2 applies | Yes | Yes |
| Negative tests for access and business flow | No | If C2 or C4 applies | Yes | Yes |
| Threat model (lite template) | No | Recommended | Yes | Yes |
| Baseline scan of the running site (passive) | Yes | Not applicable | Yes | Yes |
| Full active scan | No | Not applicable | Before first release | Before first release |
| Review record kept | Short form | Yes | Yes | Yes |

## The client overlay

Set `client = true` in `secure-build/config.toml` for anything built for or deployed into a client's environment. It adds the following on top of the base profile.

1. **Written authorisation before any active testing.** The client testing authorisation form completed and signed, and the matching entry in `secure-build/scope.toml`. The active scan workflow will not run without it.
2. **Threat model** for P2 to P4, using the lite template at minimum, shared with the client.
3. **Signed review record** for every release that goes to the client, with accepted risks named and owned by someone at the client, not just by you.
4. **Second review for high risk builds.** Anything handling payments, authentication for others, regulated data or unattended agents gets a second review by a peer or an isolated reviewer agent, as in the vetting workflow's Tier 4.
5. **Independent penetration test recommended** before go live for anything handling money, personal data at scale or regulated activity. Recommend it in writing even if the client declines, and record the decision.
6. **Evidence retained**: review records, scan outputs and SBOMs kept for the contract term plus the period your contract or the client's regulator requires.
7. **Semgrep maintained rules off by default.** See the approved tools register for why. Only your own rules run unless you have checked the licence position for that engagement.
8. **No client credentials in AI sessions.** Separate environment per client, test accounts only, nothing from production.

## Standards hooks

| Framework | Where this document helps |
| --- | --- |
| ISO 27001:2022 | A.8.25 secure development life cycle, A.8.26 application security requirements, A.8.27 secure system architecture, A.8.29 security testing in development and acceptance |
| NIST SSDF | PO.1 define security requirements, PW.1 design to meet them, PW.7 and PW.8 review and test |
| OWASP ASVS 5.0 | Target level per profile, above |
| EU AI Act | P4 builds that fall into scope: Article 15 accuracy, robustness and cybersecurity |
