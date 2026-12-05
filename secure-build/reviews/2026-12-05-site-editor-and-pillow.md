# Security Review Record

## 1\. What was reviewed

|Field|Entry|
|-|-|
|Project|KICC Romford welcome site|
|Client (if any)|None (church volunteer work)|
|Base profile|P3|
|Client overlay|No|
|Release or version|Site editor, Pillow 13.0.0, type scale, design check target|
|Commit reviewed|The commit that adds this file|
|Environment tested (never production unless authorised)|Local build and tests; no scan of the live site|
|Date|5 December 2026|
|Reviewed by|Claude (prepared), Zuby (sign off below)|
|AI tools used during build|Claude|

## 2\. Automated checks

|Check|Result|Link or note|
|-|-|-|
|Secrets scan|Fail before this change|Two matches, both the same false positive (F1). Passes once F1's exception is approved|
|Dependency scan|Fail before this change|Pillow 12.3.0 had critical advisories (F2). Fixed by pinning Pillow 13.0.0|
|Code scan|Pass|2 warnings inside the third party editor's React code, nothing to fix|
|Borrowed code check|Pass|Register holds the two Sveltia components only|
|SBOM produced|Yes||
|Baseline scan of running site|Not run||
|Full active scan|Not run|Scope entry: none|

## 3\. Supporting documents

|Document|Status|Location|
|-|-|-|
|Field trust map|Not needed|The site takes no visitor input; the editor writes only content files checked by the build|
|Threat model|Missing|Recommended before the editor goes live|
|Negative tests|Passing|tests/test\_build.py: over long words, broken files, bad months, picture paths leaving their folder, non Cloudflare helpers|
|Client testing authorisation|Not needed||
|Borrowed code register, with an intake report for each item|Up to date|`secure-build/third-party.toml`|

## 5\. Findings

|ID|Item|Severity|What an attacker could do|Status|Fixed in commit|
|-|-|-|-|-|-|
|F1|AC08|None (false positive)|Nothing. gitleaks rule generic-api-key matched `strKey:`slug\_i18n\_ineffective`` on line 525 of the Sveltia CMS file, which is the name of an error message, not a key|Exception for the two exact matches in `.gitleaksignore`, pending owner approval||
|F2|AC09|Critical|A crafted picture could exploit known flaws in Pillow 12.3.0 while the build processes it. This matters more now that pictures can come in through the site editor|Fixed: Pillow 13.0.0, released 16 October 2026, pinned by hash|This commit|

## 6\. Accepted risks

|Finding|Why accepted|Compensating control|Accepted by|Review by date|
|-|-|-|-|-|
|Tier 3 sandbox first run skipped for Sveltia CMS and its authenticator|Owner's decision on 5 December 2026|Self hosted pinned files with fingerprints checked by tests, strict CSP on /admin, public\_repo scope, build validation of everything the editor saves|Zuby|5 June 2027|
|Bible version copyright notice removed from the site|Owner's decision on 5 December 2026|None; the NIV licence normally asks for the notice|Zuby|5 June 2027|

## 7\. Decision

|Field|Entry|
|-|-|
|Decision|Release with accepted risks (once F1 is approved)|
|Signed off by|Zuby Ani|
|Date|5 December 2026|
|Next review|5 June 2027|



