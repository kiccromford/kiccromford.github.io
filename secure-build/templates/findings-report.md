# Findings Report Format

The format every AI tool and the review skill use to report security findings, so findings read the same whichever tool found them. Plain language first, technical detail second.

## Severity

| Severity | Meaning | Release rule |
| --- | --- | --- |
| Critical | Anyone on the internet can take over accounts, become admin, or read or change other people's data, with no special access | Fix before release |
| High | The same, but needs an ordinary account. Or secrets or personal data exposed | Fix before release |
| Medium | A missing defence that makes attacks easier, such as no rate limit, missing headers or detailed error messages | Fix, or accept in the review record with an owner and a date |
| Low | Tidying and defence in depth | Track |

When unsure between two levels, pick the higher and say why.

## Each finding

```
### F1. [Short title in plain words]

Severity: High
Checklist item: AC03 Giving yourself more power
Where: src/routes/profile.js line 42 (PATCH /api/profile)

What an attacker could do:
One or two sentences, no jargon. For example: any signed in user can make
themselves an administrator by adding one extra value to their profile update.

Why it happens:
One or two sentences. For example: the code saves every field it receives
instead of only the fields a user is allowed to change.

Fix:
Plain description, then the technical change. For example: only accept
display name and email on this route. Replace User.update(req.body) with an
explicit list of allowed fields, and reject requests with anything else.

Test to prove it is fixed:
For example: signed in as an ordinary user, send role=admin to this route and
confirm the stored role is unchanged.

Status: Open / Fixed in commit abc123 / Accepted (see review record)
```

## Summary at the top of a report

```
Security review: [project], [date], profile P3, commit abc123

Critical 0 · High 1 · Medium 2 · Low 3

Must fix before release: F1
Checklist items reviewed: AC01 to AC12 (AC13 not applicable, no AI features)
Not checked and why: [anything skipped]
```
