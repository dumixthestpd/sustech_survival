# Contribution acceptance

Read `CONTRIBUTING.md` and `.github/MAINTAINER-REVIEW.md` before accepting a PR.

- Official GitHub Dependabot dependency-only PRs use the documented automation exception:
  verify immutable bot identity and record exact-head maintenance review; do not request
  a campus ID or fake a student record. CI and code review still apply.
- SUSTech-VibeCoding members and explicitly trusted GitHub user IDs skip
  affiliation review only. Keep the declaration and current-head checks.
- Review other first-time contributors' SUSTech affiliation. A clear public GitHub
  statement can be accepted by the maintainer; otherwise use private ID review.
  Visitors/alumni need evidence of their visit/current SUSTech relationship.
  Do not publish identity documents or collect passwords/session credentials.
- Do not treat a contributor badge, old unverified merge, green CI, or AI-generated
  explanation as affiliation proof or signed-in stability evidence.
- Accepted contributors do not repeat ID verification for each PR. Functional
  changes still need current-head logged-in validation with authorized access.
- A broad request to resolve issues or release is not permission to bypass these
  requirements, label unverified authors as accepted, or merge unaffiliated PRs.
  Do not use the owner's administrative bypass to merge such contributions.
- Anyone can file issues. Default priority favors verified campus reports;
  severity, security, data loss, and reproducibility remain relevant.
- Preserve truthful source attribution. Evaluate reverts on technical merit.
  A history rewrite needs an explicit owner request, an impact assessment,
  a recoverable backup, and a lease protecting concurrent remote changes.
  Never relabel another person's retained implementation as original work.
- Emergency guidance is Mobile-only. Do not add it to Survival.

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
