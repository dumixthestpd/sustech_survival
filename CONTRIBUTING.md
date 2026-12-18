# Contributing to sustech_survival

Mostly maintained by one person. Pull requests are accepted from SUSTech-related
contributors after a first-contribution affiliation review. Unaffiliated users
can report issues, but their requests have lower default triage priority.

## Trusted dependency automation

GitHub's official Dependabot account is exempt from human campus-affiliation and
login declarations for dependency-only changes. Its immutable account ID, bot type,
same-repository head and Dependabot branch are checked. A maintainer must still review
and record the exact head as dependency-only; normal CI and code review remain required.
Other bots and human contributors do not inherit this exception.

## First contribution: affiliation review

SUSTech-VibeCoding members and contributors explicitly exempted by the owner
can leave the verification reference blank. This includes private memberships
after the next roster sync. The validation checklist still applies.


Before your first PR, identify your relationship to SUSTech. There are two routes:

- **Public GitHub statement:** your profile clearly states your SUSTech identity
  and role. Ask the maintainer to review that statement; a GitHub contributor
  badge or a previous unverified merge does not establish campus affiliation.
- **Private verification:** if you do not want your identity public, contact
  [the maintainer](mailto:dumixthestpd@hotmail.com) with your GitHub handle and
  campus ID or other affiliation evidence. Do not publish your student/staff ID,
  ID card, admission/visit documents, or personal contact details in a PR or issue.

Current students and staff should state their role. Visitors should give their
host/department, visit dates, purpose, and relevant services; alumni should state
their graduation affiliation and current connection to SUSTech. Visitors/alumni
must supply supporting evidence privately or link suitable public evidence.
Being a visitor or alumnus does not itself authorize use of a campus account.

The maintainer records an opaque verification reference after review. Put only
that reference in your PR. Accepted contributors do not repeat identity proof
for each PR; report a change in affiliation or authorized service access. A
maintainer can revoke acceptance if the relationship or account scope changes.
No passwords, cookies, tokens, or account access are ever requested as proof.

## Logged-in stability

For each functional PR, explicitly confirm that the affected behavior stays
stable while signed in to your own authorized SUSTech account. State the tested
commit, date, services, steps, repeated results, and adjacent behavior checked.
Do not describe mocked tests, public-only requests, or an expired session as
logged-in verification. Never perform real bookings, submissions, or other
account mutations solely to satisfy this requirement without authorization.

The maintainer reviews the evidence and records validation against the exact PR
head. A new commit needs renewed behavioral validation, not renewed identity
proof. Documentation/CI-only changes can receive an explicit maintainer-recorded
`not-applicable` validation with a reason; they must not claim a live test.
Owner-authored administrative changes use the owner exception in the gate.
Functional changes still need the appropriate account verification before release.

Unaffiliated PRs are not accepted. Issues remain open to everyone. Verified campus
reports are normally prioritized, followed by unverified reports and unaffiliated
requests. Security, data loss, severity, and reproducibility can override that
default. Authentication bugs should describe the failed state honestly; reporters
are not required to claim successful sign-in to report a broken login.

AI assistance must be disclosed, and the author remains responsible for the
change, its tests, and its evidence. Affiliation review is separate from code
review: both are required. These rules govern future acceptance, not historical
authorship. See [.github/MAINTAINER-REVIEW.md](.github/MAINTAINER-REVIEW.md)
for the gate and private-record procedure.

## Where to ask first

- **Bugs and small fixes** → open an issue; eligible contributors can then open a PR. The template asks which subsystem (`tis` / `bb` / `lib` / …).
- **Larger changes** → open a Discussion (or an issue tagged `proposal`) so the design lands before code does.
- **Usage questions** → Discussions, not issues.

## Languages

- **Issues, PRs, Discussions, commit messages** — English or 中文.
- **`README.md` and `docs/en/*.md`** are the canonical English sources.
  `README_cn.md` and `docs/zh/*.md` are Chinese translations maintained
  alongside.
- **Code (identifiers, comments, docstrings)** — English, ASCII
  identifiers. Chinese domain names get a one-time docstring comment;
  the variable stays English.

To translate a doc page: copy `docs/en/<page>.md` to
`docs/zh/<page>.md`, translate the body, keep the link structure
identical. The first-contribution affiliation review also applies to translations.

## Development setup

```bash
git clone https://github.com/dumixthestpd/sustech_survival.git
cd sustech_survival
pip install -e ".[all]"       # or specific extras: [webui] [papers] [nces] …
pytest -m "not live"          # skip tests that need real SUSTech credentials
```

## Code style

- `black` + `isort`, line-length 100 (in `pyproject.toml`).
- Python 3.10+.
- Type hints on new public APIs — the package ships `py.typed`.

## Subsystem-specific docs

Start at `docs/en/index.md` (or `docs/zh/index.md`). It maps each module to a per-subsystem doc. Most non-obvious decisions (CAS auth flow, TIS endpoint quirks, calendar compensatory-day logic, …) live in the relevant `docs/en/<subsystem>.md`. Read that one before changing the corresponding code.

## Pull requests

- One logical change per PR.
- Link the issue or discussion in the description.
- Tests added or updated for any user-visible change.
- User-visible changes get a clear commit-message body and a summary line in
  the working `CHANGELOG.md` (see [Releasing](#releasing)). Shipped release
  notes are written to GitHub Releases at tag time.
- Include the affiliation reference and explicit logged-in stability statement
  from the PR template. Automated `@pytest.mark.live` tests are optional; the
  applicable real-account verification is required and reviewed separately.

## Releasing

The version lives in exactly one place — `src/sustech_survival/_version.py`
(`__version__ = "YYYY.M.D"`, CST; dev builds may use `YYYY.M.D.devHHMM`).
Hatchling reads it through `[tool.hatch.version]`, so `pip show
sustech_survival` and `sustech_survival.__version__` always agree.

1. Land the work: `git status -sb` for the working tree and
   `git log --oneline origin/main..main` for commits that are not pushed yet.
2. Bump `_version.py` to today's date.
3. Update the working changelog: turn `## [Unreleased]` in `CHANGELOG.md` into
   `## [YYYY.M.D]`, group entries by module (`bb` / `tis` / `ehall` / …), and
   credit anything adopted from another project (`(approach adopted from
   sustech-cli v0.11.x)`). `CHANGELOG.md` is **gitignored** (`.gitignore` line
   147) — it is a local working file, not shipped. The published notes are the
   body of the GitHub Release for the tag.
4. `git push origin main`
5. Create and push the new version tag — tags are the **bare version**, no `v`
   prefix. Never reuse the withdrawn `2026.11.29` GitHub tag or an existing PyPI version.

CI (`.github/workflows/deploy.yml`) runs on **any** tag push. The `build` job
always produces the sdist + wheel; the `pypi` job only runs when the repository
variable `PUBLISH_TO_PYPI` is exactly `true` (OIDC trusted publishing, no
token). The documentation site is a separate `docs.yml` workflow.

Install reality (checked 2026-11-30): the package **is on PyPI**
(`https://pypi.org/project/sustech-survival/`). The `2026.11.29` PyPI files remain
available; its GitHub release and tag are withdrawn at the owner's request.
For future releases, CI builds and publishes from the new tag through the existing
trusted publisher. Wait for main-branch tests/docs to pass before
pushing the tag, and verify both GitHub assets and PyPI afterwards. Users install from
PyPI; git remains the path for tracking `main`:

```bash
# released version
pip install "sustech_survival[webui]"
# update
pip install -U "sustech_survival[webui]"
# unreleased HEAD of main
pip install -U --force-reinstall --no-cache-dir "sustech_survival[webui] @ git+https://github.com/dumixthestpd/sustech_survival.git"
```

A tag reaches PyPI users only when `PUBLISH_TO_PYPI` is `true`; with it unset,
tagging only proves that the release builds.

## Commit messages

English or 中文. Multi-line messages with a body are encouraged for non-trivial changes.

## Security

Auth bypass, credential leak, XSS in the web UI — do not file a public issue.
Contact [the maintainer privately](mailto:dumixthestpd@hotmail.com), without
including passwords or reusable session material.
