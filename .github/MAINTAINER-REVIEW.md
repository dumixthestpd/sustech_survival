# Contribution review records

The first-contribution affiliation policy is in [CONTRIBUTING.md](../CONTRIBUTING.md).
The `SUSTech contribution eligibility` check runs trusted default-branch code after
`Test Suite` completes. It never checks out a fork, executes PR code, or consumes
workflow artifacts. Issue events only classify reports; they do not close them.

## Owner releases

For owner-authorized work in this personal repository, the owner may push
directly to `main` or merge their own PR without a second reviewer. Verify
the authenticated owner, inspect the full diff and commit history for external
contributions, and run the applicable tests and signed-in checks. An owner
branch cannot be used to skip external review, including for Dependabot.

Fetch and reconcile `origin/main` first. Prefer a normal fast-forward push
for owner releases. Verify the tested commit is on remote `main` before
tagging it, then check that the published tag is reachable from `main`.
If a push is rejected, check for concurrent changes and repository rules.
Never force-push or relax shared protections to complete a release.

## Official Dependabot

The GitHub.com account `dependabot[bot]` (ID49699333, type `Bot`) on a
same-repository `dependabot/` branch uses an automation exception, not a human
campus-affiliation record. Inspect the diff and compatibility first, then add its
current head to `SUSTECH_VALIDATED_PRS` with `mode: "not-applicable"`, an opaque
`reference` and a non-empty dependency-only review `reason`. It does not need a
human identity reference or an author checkbox. Updated heads invalidate this record.
CI and the independent code-review requirement are unchanged. Other bots do not qualify.

If a completed PR workflow has no PR association, the gate also checks the current
open PR heads in this repository. Stale, closed and foreign heads remain excluded.
An unmatched obsolete run is logged explicitly instead of implying a current PR passed.

## Affiliation exceptions

SUSTECH_TRUSTED_USER_IDS is a repository Actions variable containing a JSON
array of numeric GitHub user IDs explicitly approved by the owner. This does
not assert student status. Remove an ID to revoke its exception.

The maintainer machine refreshes the SUSTECH_VIBECODING_MEMBERS Actions
secret daily with the organization ID, Unix timestamp and numeric member IDs
from an authenticated member account. Never publish the roster or store a
personal access token in the repository. After a membership change, run
Sync-VibeCoding.ps1 and re-evaluate affected PRs and issues. Snapshots
expire after 72 hours. The manual registry remains available independently.

Both paths waive only affiliation and its reference for human accounts.
Keep current-head validation, the applicable declaration, review and CI.
The same accounts receive campus issue priority.

## Accept a contributor once

Review the public GitHub SUSTech statement or privately supplied campus identity.
For visitors/alumni, verify supporting evidence and the relevant visit/current
SUSTech relationship. Public statements are a maintainer-reviewed affiliation
route, not an automated authentication service. Keep actual IDs/documents out of
GitHub, Actions variables, logs, and this repository.

Set repository Actions variable `SUSTECH_VERIFIED_CONTRIBUTORS` to a JSON object.
Keys are lowercase GitHub handles; values contain only non-sensitive metadata:

```json
{
  "example-handle": {
    "role": "student",
    "basis": "github-affiliation",
    "reference": "affiliation-001"
  }
}
```

Roles: `student`, `staff`, `visitor`, `alumnus`. Bases: `github-affiliation`,
`private-verification`. Reference is an opaque identifier, never a campus ID.
Record visitors/alumni only after checking their supporting evidence. Acceptance
persists across PRs; remove the record when revoked. A historical contributor
badge is not an automatic exemption. The repository owner has an explicit owner
exception, without a fabricated identity or live-test claim.

## Validate each PR head

Read the diff, test results, explicit logged-in stability declaration, and actual
authorized-account evidence. Privately clarify sensitive details. Record only
non-sensitive metadata in `SUSTECH_VALIDATED_PRS`, keyed by PR number:

```json
{
  "123": {
    "head_sha": "0123456789abcdef0123456789abcdef01234567",
    "mode": "logged-in",
    "reference": "validation-001"
  }
}
```

For a documentation/CI-only change, use `mode: "not-applicable"` and add a
non-empty `reason`. Confirm the diff really has no functional changes. Do not
use this mode for a feature that needs an account you cannot access. New commits
invalidate the PR validation record, but do not invalidate contributor acceptance.
The gate checks records/declarations, not the truth of affiliation or test claims;
the maintainer is responsible for the actual review.

Read existing variables before editing and merge records. Pipe a reviewed UTF-8
JSON file to `gh variable set NAME` (the value is read from standard input):
`gh variable set NAME < reviewed-records.json` in a POSIX shell, or
`Get-Content -Raw reviewed-records.json | gh variable set NAME` in PowerShell.
Never store identity proof in that file. After recording validation, or after a PR description change,
rerun the trusted gate:

```bash
gh workflow run contribution-policy.yml -f kind=pull_request -f number=123
```

It also runs automatically after every PR test run. Old workflow completions
cannot validate a different current head. CI and the existing required review
remain separate from the eligibility check. Do not use admin bypass to merge an
unaccepted external author. Owner administrative changes and the narrowly reviewed
official Dependabot case above are separate exceptions. Owner functional changes
still require appropriate live verification.

## Issues and priority

The gate manages only `triage:campus`, `triage:unverified`, `triage:external`.
It preserves other labels and does not send comments or close reports. Accepted
contributors/owner get `triage:campus`. A report explicitly declaring no affiliation
gets `triage:external`; other unverified authors get `triage:unverified`.
These labels express default priority, not severity. Investigate reproducible
security/data-loss defects regardless of affiliation. After accepting a reporter,
reclassify an existing issue with:

```bash
gh workflow run contribution-policy.yml -f kind=issue -f number=123
```

No records are seeded for unverified people. Initialize both variables to `{}`.
Neither the policy nor GitHub blocking erases historical commits/PRs. Keep
technically meaningful fixes and truthful attribution when following a maintainer's
merit-based exception.
