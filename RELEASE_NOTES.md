# 2026.11.29 — context timing, booking and Blackboard fixes

Distribution status (2026-11-30): the owner withdrew the GitHub release and tag.
The existing PyPI version and files are unchanged. Active branch ancestry was
rewritten to remove the original PR #44 authored commit, while retaining the
working implementation and its source attribution below. Do not recreate the
withdrawn GitHub tag or replace the published PyPI files.

## Fixes and additions

- Resolve issue #43: next-exam and next-course queries skip entries that have ended and order
  same-day exams by start time. Explicit exam clocks override class periods; malformed or unknown
  times are handled conservatively, including campus-time-zone and exact-end boundaries.
- Resolve issue #40: recognize PMS's 200/403 HTML campus-only notice before JSON parsing or CAS
  login, while retaining legacy 403 support. Ordinary login HTML/JSON is not misclassified;
  IC library booking remains usable without a hardcoded campus-network requirement.
- Reuse an ensured TIS session for evaluation-status and slot-time reads instead of silently
  dropping evaluation status or forcing another login.
- Apply the library's two-day advance check by campus calendar date, including mixed aware/naive
  clocks. Keep duration, co-applicant and cancellation checks.
- Submit BB files, optional submission text and comments together in one attempt. Recognize the
  `student_commentstext` editor and expose `--text` in CLI preview/apply; reject missing editors,
  escape text and retain reviewed-file hashes and single-POST/no-replay safeguards.
- Include previously local improvements: complete WS catalog search/filtering; date-specific
  library and research-room calendars with whole-interval future availability; own submitted BB
  grades/feedback; validated and time-qualified modeled AQI; explicit exam-clock placement.
- Update GitHub Actions. Emergency functionality remains Mobile-only and is absent from Survival.

## Contributors

- @Xiao-La: shared TIS sessions (#42), calendar-day advance limit and BB text/comment editor support (#45).
- @Muhtasim-Munif-Fahim: time-of-day selection for next exams and course sessions (#44).
- @dependabot: GitHub Actions updates (#41).
- Maintainer integration adds restriction detection, edge-case regressions, CLI text forwarding,
  campus-clock normalization and the previously local improvements listed above.

## Upgrade

```bash
python -m pip install --upgrade "sustech_survival[webui]==2026.11.29"
```

Use `[all]` instead of `[webui]` if all optional campus integrations are needed.
This release is published as a wheel and source archive on GitHub and through the existing PyPI workflow.

## Verification and limits

The final non-live Python suite passes 1,410 tests (3 environment-specific skips, 21 live tests
deselected). All 7 Electron protocol tests, the undefined-name guard, strict multilingual docs
build and installed-wheel CLI/metadata checks are verified for this release.
Regression tests cover the actual PMS auth path and a single escaped BB multipart POST.
No real assignment was submitted, reservation created/cancelled, evaluation submitted or printing
job uploaded/deleted for verification. A live TIS probe did not obtain an authenticated session on the build machine, so personalized
TIS reads/session reuse are verified by mocked regressions, not claimed as a live-account result.
Public PMS probes returned a normal page and valid JSON on this network; the restriction-page
fixture represents the reported shape, not a fresh capture here.
Future room availability remains unknown if the official calendar does not cover the full interval.
