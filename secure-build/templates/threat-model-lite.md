# Threat Model, Lite

Copy to `secure-build/threat-model.md`. Required for P3 and P4, and for client P2 work. Aim for one page and under an hour. A short model that exists beats a thorough one that never gets written.

## 1. What is it

| Question | Answer |
| --- | --- |
| What does it do, in two sentences? | |
| Who uses it? (public, members, staff, admins, other systems) | |
| Where does it run? (hosting, region, accounts) | |
| What does it connect to? (payment provider, email, AI model, databases, other APIs) | |

## 2. What is worth stealing or breaking

Tick what applies and add detail.

- [ ] Personal data (whose, roughly how much, any special category data)
- [ ] Money or anything convertible to money (payments, credits, vouchers)
- [ ] Credentials or keys to other systems
- [ ] The ability to send messages as you or your client (email, SMS, social)
- [ ] The service staying up (who is hurt if it goes down, and how quickly)
- [ ] Reputation (what would a headline look like)

## 3. Ways in

List every way data or instructions enter the system. These are where attacks start.

| Entry point | Who can reach it | Signed in? |
| --- | --- | --- |
| Example: public sign up form | Anyone on the internet | No |
| | | |

Include the ones people forget: file uploads, webhooks from other services, admin pages, scheduled jobs reading external data, documents or web pages an AI feature reads, email inboxes it processes.

## 4. Walk the checklist

For each item your profile requires, ask: how would this happen here, specifically? One line each. Skip any that genuinely cannot happen and say why.

| Item | How it could happen here | What stops it |
| --- | --- | --- |
| AC01 | | |
| AC02 | | |
| AC03 | | |
| AC04 | | |
| AC05 | | |
| AC06 | | |
| AC07 | | |
| AC08 | | |
| AC09 | | |
| AC10 | | |
| AC11 | | |
| AC12 | | |
| AC13 | | |

## 5. Top five risks

From section 4, the five that would hurt most. These get tested first and named in the review record.

| Rank | Risk in one sentence | Likelihood (H/M/L) | Impact (H/M/L) | Decision |
| --- | --- | --- | --- | --- |
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |
| 5 | | | | |

## 6. Sign off

| Field | Entry |
| --- | --- |
| Written by | |
| Date | |
| Reviewed with (client, if client work) | |
| Revisit when | Any new entry point, new data type, new AI feature, or new integration |

If you want a deeper method later, this maps onto STRIDE, and OWASP's threat modeling guidance covers it. For most builds this page is enough.
