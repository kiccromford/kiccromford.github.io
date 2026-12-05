# Field Trust Map

Copy to `secure-build/field-trust-map.md` and fill it in for each kind of record your app stores. Required for P3 and P4. Ten minutes per record type.

## What this is for

The most common serious flaw in web apps, and the one AI written code produces most often, is the server accepting a value it should have decided itself. A user sends `role = admin` along with their profile update, the code saves everything it was sent, and they are now an admin. Nothing in the code looks wrong. What is missing is a decision nobody wrote down: who is allowed to set this field?

This map is where that decision gets written down. It answers checklist items AC02 and AC03, and every "No" in the second column becomes a test.

## How to fill it in

For each field, answer three questions.

1. **Can the user set this themselves?** If the answer is anything other than a plain yes, write No and say who sets it.
2. **Who can read it?** Only the owner, other users, staff, nobody outside the server.
3. **Anything special?** Validation, a confirmation step, a change that must be logged.

If you are not sure what fields exist, ask your AI coding assistant: "List every field on every database model in this project, and for each one tell me where in the code it can be set from a request." Then fill this in from its answer and check it.

## Worked example: user account

| Field | User can set it? | Who can read it | Notes |
| --- | --- | --- | --- |
| display name | Yes | Owner, other members | Length limit, no markup |
| email | Yes, with confirmation | Owner, staff | Change sends a confirmation to the old and new address |
| password | Yes, via change password only | Nobody, stored hashed | Requires current password |
| role | **No**, set by an admin action | Owner, staff | Change is logged |
| email verified | **No**, set by the verification flow | Owner, staff | |
| account owner or organisation | **No**, taken from the signed in session | Staff | |
| created at, updated at | **No**, set by the server | Owner, staff | |
| credit balance | **No**, set by payment processing only | Owner, staff | Every change logged |

## Your records

### Record type:

| Field | User can set it? | Who can read it | Notes |
| --- | --- | --- | --- |
| | | | |

### Record type:

| Field | User can set it? | Who can read it | Notes |
| --- | --- | --- | --- |
| | | | |

## Turning it into tests

For every **No** in the second column, one test:

> Signed in as an ordinary user, send an update that includes this field with a different value. The request should be refused or the field ignored, and the stored value must not change.

For every record type, three more:

> Signed in as user A, try to read, change and delete a record that belongs to user B. Each must be refused.

The negative tests guide in the framework shows how to have your AI assistant write these for you.
