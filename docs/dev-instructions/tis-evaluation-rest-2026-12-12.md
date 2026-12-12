# TIS teaching evaluation REST — observed 2026-12-12

Survival implementation: `sustech_survival/tis/eval/rest.py`.
Native UI must use its verified protocol, not legacy browser scraping.
Current signed-in account exposes4categories (theory/art/PE/lab),11course tasks.
Window reported by TIS:2026-12-10 00:00 through2026-12-26 00:00.
This is account-specific observation, not a universal promise of course counts.
No real evaluation was saved or submitted during verification.

## Read protocol

Reuse canonical TIS authentication. GET `/user/me` yields `yhdm` (at top level
or under content). Never use a hardcoded student/teacher identity or placeholder.
GET `/personnelEvaluation/listObtainPersonnelEvaluationTasks` with yhdm,rwmc='',
sfyp=0,pageNum,pageSize yields result.list+total. Filter rwxnxq to target compact
term, e.g.2026-20271; use each firstwjid/rwid. GET
`/personnelEvaluation/listEcaluationRalationshipEnriry` with pjrdm=actualuser,
wjid=firstwjid,rwid,xnxq,sfyp=0,lsjgzt='',sfcxqbwj=0,bpmc='',pagination gives course
rows. Do not swallow a failed category as an empty list. Both string/int200 exist.
Status lsjgzt:0pending,3draft,2/5completed,1withdrawn,4notfinished. Only0/3are
editable; submitted or proxy/delegated forms must never become draft writes.

GET `/personnelEvaluation/getQuestionnaireTopic` copies the course fields:
id,rwid,wjid,zdmc,ypjcs,xypjcs,sxz,pjrdm,pjrmc,bpdm,bpmc,kcdm,kcmc,rwh,xn,xq,
xnxq,pjlxid,sfksqbpj,sfscjrwj,pjfs,yxsfktjst; yxdm=ctyxdm. Omit null values.
Response result is page objects. Each page has pjxtWjWjbReturnEntity (question
sections and nextid),pjxtPjjgPjjgckb (metadata),pjmap,onesjmap. The official code
uses metadata[0]; current server also includes a second companion metadata entry.
Do not invent a second target or reject every form for having2metadata rows.

For nextid, POST `/personnelEvaluation/stepUpAndDownEvaluationMessage` with JSON
onesjmap,pjmap,pjrdm=metadata[0].pjrdm,rwid=entity.rwid,wjid=entity.nextid,
xnxq=metadata[0].xnxq. This operation reads next-page data and does not itself save.
Keep a seen-set and page limit. Current4categories each have3pages. Ratings on
course/teacher pages; final page includes workload choice and free-text feedback.
Do not skip teachers or final-page questions. Questions/identities come from server.

## Answer and draft contract

Current kinds: tmlx5 rating,1singlechoice,6text-subquestions. Rating txlx4 uses
0..10,txlx2uses0..5,txlx3uses0..100; tmfz is question weight, not rating maximum.
Existing answers live in tmxxda for rating/choice, or option.xxda for each type6
text input. Empty array means unanswered; numeric0 is a valid answer.
Quick fill touches ratings only and preserves existing/manual answers by default.
Never fabricate workload hours or free-text praise. All questions remain editable.
Conditional/unknown form types require official-page fallback rather than guessed
wire representations. Optional department sections must not silently disappear.

Draft-only POST `/personnelEvaluation/submitSaveEvaluation`, top-level:
`{pjidlist:[prior result],pjjglist:[current page row],pjzt:"2"}`.
Official Save uses submitformfn('2'); official Next also saves a draft (val3maps2).
Do not equate the envelope's pjzt2 to course-list lsjgzt2 (completed): these are
different fields. Explicit submission is val1/pjzt1 and is outside this feature.

Copy metadata[0] identity/form/context fields into each row, pjmap from page,
pjsx=1for a one-page request, sfxxpj='1',zsxz=metadata.pjrjsdm. No invented teacher
codes. Each pjxxlist item uses sjly='1',stlx=tmlx,wjid=entity.wjid,
wjssrwid=entity.rwid,wjstctid='' (or type6option.tmxxid),wjstid=question.tmid,
xxdalist=[] or [answer]. Ratings retain numeric values, choices use tmxxid strings,
text uses strings. No legacy dalx/daz fields. pjdf is weighted SUM, for txlx4:
SUM(answer/10*tmfz), not an average. Current course rating weights sum70.

Save all loaded pages sequentially, feeding each successful result array into
next pj id list. Stop on any failure. Never automatically retry a write: timeouts
can happen after the server accepted a draft. Retain edits and report unconfirmed
or partially saved outcome; read back before claiming full save. Editing another
account, closed/completed/delegated form is blocked. Tests may intercept/simulate
writes; no personal evaluation write is authorized just to test this feature.


## Verification record

Survival:1518 tests passed,3 skipped,21live tests deselected. Four category forms
read through the new client all had3pages and17/18questions; draft-only previews
at rating9 gave page scores63/27/0. Independent review's anonymity/ownership/
receipt-continuity findings were fixed and re-reviewed. Explicit anonymous
sfnm='1' goes in BOTH rows and priorreceipt copies; raw server metadata may be
null. A failed or invalid write receipt locks that form until fresh reload.
Dry-run bodies include a clearly labeled partial receipt chain, not invented IDs.
No actual save/submission was sent. Real server draft acceptance remains an
unperformed check; mocked writes cover sequential receipts, failures and ownership.


### Lab teacher groups

The current lab teacher page (pjlx2) may return a comma-separated group:
metadata.kcdm repeats the selected course code, while metadata.rwh includes
several teaching sections. Preserve this full server context in the draft.
Do not require literal equality to the one selected course/section on this page.
Require the selected course in the group, the selected section in the group,
and the returned onesjmap.KCDM/RWH/PJRDM to match the originally selected
course/section/owner. Existing task, questionnaire, term and owner checks still
apply. The captured lab example had4 repeated course codes and4 sections;
its onesjmap remained bound to the selected section. The onesjmap.RWID field
is not the category task identifier and must not be equated to entity.rwid.
