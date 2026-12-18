'use strict';

const CHECK = 'SUSTech contribution eligibility';
const LIVE = 'I confirm the affected behavior stays stable with my authorized SUSTech account logged in.';
const NA = 'This change affects documentation or CI only; logged-in behavior is not applicable.';
const LABELS = ['triage:campus', 'triage:unverified', 'triage:external'];
const ROLES = ['student', 'staff', 'visitor', 'alumnus'];
const BASES = ['github-affiliation', 'private-verification'];
const REF = /^[a-zA-Z][a-zA-Z0-9_-]{2,63}$/;

function registry(value) {
  const data = JSON.parse(value || '{}');
  if (!data || Array.isArray(data) || typeof data !== 'object') {
    throw new Error('Policy records must be JSON objects; do not include identity documents.');
  }
  return data;
}

function member(login, records) {
  const key = login.toLowerCase();
  const entry = Object.hasOwn(records, key) && records[key];
  return entry && ROLES.includes(entry.role) && BASES.includes(entry.basis)
    && REF.test(entry.reference || '') ? entry : null;
}

function checked(body, statement) {
  return body.split(/\r?\n/).some(line => /^\s*- \[[xX]\] /.test(line)
    && line.replace(/^\s*- \[[xX]\] /, '').trim() === statement);
}

// GitHub.com official account, verified through the users API. A display name is insufficient.
function officialDependabot(pr) {
  return pr.user?.login === 'dependabot[bot]' && pr.user?.id === 49699333
    && pr.user?.type === 'Bot' && pr.head?.ref?.startsWith('dependabot/')
    && typeof pr.base?.repo?.full_name === 'string'
    && pr.head?.repo?.full_name === pr.base.repo.full_name;
}

// Only trusted workflow configuration can waive the affiliation reference.
function exemptIds(env) {
  const ids = new Set();
  const add = list => {
    if (Array.isArray(list)) for (const id of list) {
      if (Number.isSafeInteger(id) && id > 0) ids.add(id);
    }
  };
  try { add(JSON.parse(env.SUSTECH_TRUSTED_USER_IDS || '[]')); } catch {}
  try {
    const snapshot = JSON.parse(env.SUSTECH_VIBECODING_MEMBERS || '{}');
    const age = Math.floor(Date.now() / 1000) - snapshot.issued;
    if (snapshot.org === 347401844 && Number.isSafeInteger(snapshot.issued)
        && age >= 0 && age < 72 * 3600) add(snapshot.ids);
  } catch {}
  return ids;
}

function exempt(user, ids) {
  return user.type === 'User' && ids.has(user.id);
}

function eligibility(pr, owner, contributors, validations, ids = new Set()) {
  if (pr.user.login.toLowerCase() === owner.toLowerCase()) {
    return { ok: true, reason: 'Repository owner exception; no claim of logged-in testing.' };
  }
  if (officialDependabot(pr)) {
    const record = Object.hasOwn(validations, String(pr.number)) && validations[String(pr.number)];
    const reviewed = record && record.head_sha === pr.head.sha && record.mode === 'not-applicable'
      && REF.test(record.reference || '') && typeof record.reason === 'string' && record.reason.trim();
    return reviewed
      ? { ok: true, reason: 'Official Dependabot identity and exact-head dependency-only review recorded; CI and code review remain required.' }
      : { ok: false, reason: 'Official Dependabot needs an exact-head dependency-only maintainer review; human campus identity is not applicable.' };
  }
  const author = member(pr.user.login, contributors);
  const waived = exempt(pr.user, ids);
  if (!waived && !author) return { ok: false, reason: 'First-contribution SUSTech affiliation review is required.' };
  const body = pr.body || '';
  if (!waived && !body.split(/\r?\n/).some(line => line.trim() === `Verification reference: ${author.reference}`)) {
    return { ok: false, reason: 'PR must include the accepted opaque affiliation reference.' };
  }
  const record = Object.hasOwn(validations, String(pr.number)) && validations[String(pr.number)];
  if (!record || record.head_sha !== pr.head.sha || !REF.test(record.reference || '')) {
    return { ok: false, reason: 'Maintainer validation of this exact PR head is required.' };
  }
  if (record.mode === 'logged-in' && checked(body, LIVE) && !checked(body, NA)) {
    return { ok: true, reason: 'Accepted affiliation and current-head logged-in validation recorded.' };
  }
  if (record.mode === 'not-applicable' && typeof record.reason === 'string'
      && record.reason.trim() && checked(body, NA) && !checked(body, LIVE)) {
    return { ok: true, reason: 'Maintainer recorded documentation/CI-only validation for this head.' };
  }
  return { ok: false, reason: 'An applicable explicit stability declaration and maintainer validation are required.' };
}

function issueLabel(issue, owner, contributors, ids = new Set()) {
  if (issue.user.login.toLowerCase() === owner.toLowerCase() || exempt(issue.user, ids) || member(issue.user.login, contributors)) {
    return LABELS[0];
  }
  return /^### SUSTech relationship\r?\n\s*Unaffiliated\s*(?:\r?\n|$)/m.test(issue.body || '')
    ? LABELS[2] : LABELS[1];
}

async function triage(github, repo, issue, contributors, ids) {
  const desired = issueLabel(issue, repo.owner, contributors, ids);
  const labels = await github.paginate(github.rest.issues.listLabelsForRepo, { ...repo, per_page: 100 });
  if (!labels.some(label => label.name === desired)) {
    await github.rest.issues.createLabel({ ...repo, name: desired,
      color: desired === LABELS[0] ? '007f5f' : 'c5def5',
      description: 'Affiliation-based default priority; severity and reproducibility can override.' });
  }
  const existing = issue.labels.map(label => typeof label === 'string' ? label : label.name);
  if (!existing.includes(desired)) {
    await github.rest.issues.addLabels({ ...repo, issue_number: issue.number, labels: [desired] });
  }
  for (const name of existing.filter(label => LABELS.includes(label) && label !== desired)) {
    await github.rest.issues.removeLabel({ ...repo, issue_number: issue.number, name });
  }
}

async function checkPR(github, repo, pr, contributors, validations, forcedFailure, ids) {
  if (pr.state !== 'open') return;
  const result = forcedFailure ? { ok: false, reason: forcedFailure }
    : eligibility(pr, repo.owner, contributors, validations, ids);
  const external_id = `sustech-affiliation:${pr.number}:${pr.head.sha}`;
  const checks = await github.paginate(github.rest.checks.listForRef, {
    ...repo, ref: pr.head.sha, check_name: CHECK, per_page: 100,
  });
  const existing = checks.find(check => check.external_id === external_id && check.app?.slug === 'github-actions');
  const payload = { ...repo, status: 'completed', conclusion: result.ok ? 'success' : 'failure',
    output: { title: CHECK, summary: result.reason + '\n\nSee CONTRIBUTING.md and .github/MAINTAINER-REVIEW.md. Do not publish IDs or account credentials.' } };
  if (existing) await github.rest.checks.update({ ...payload, check_run_id: existing.id });
  else await github.rest.checks.create({ ...payload, name: CHECK, head_sha: pr.head.sha, external_id });
}

async function run({ github, context, core, env }) {
  const repo = context.repo;
  let kind;
  let numbers;
  if (context.eventName === 'workflow_run') {
    const run = context.payload.workflow_run;
    if (run.event !== 'pull_request') return;
    let prs = run.pull_requests || [];
    if (!prs.length) prs = await github.paginate(github.rest.repos.listPullRequestsAssociatedWithCommit, {
      ...repo, commit_sha: run.head_sha, per_page: 100,
    });
    if (!prs.length) {
      // Fork PRs can be absent from both association APIs. Match current heads
      // using trusted repository metadata; never check out or execute fork code.
      const open = await github.paginate(github.rest.pulls.list, { ...repo, state: 'open', per_page: 100 });
      const target = `${repo.owner}/${repo.repo}`.toLowerCase();
      prs = open.filter(pr => pr.state === 'open' && pr.head?.sha === run.head_sha
        && pr.base?.repo?.full_name?.toLowerCase() === target);
    }
    kind = 'pull_request';
    numbers = prs.map(pr => pr.number);
  } else if (context.eventName === 'issues') {
    kind = 'issue';
    numbers = [context.payload.issue.number];
  } else if (context.eventName === 'workflow_dispatch') {
    kind = context.payload.inputs.kind;
    const number = context.payload.inputs.number;
    if (!['pull_request', 'issue'].includes(kind) || !/^[1-9][0-9]*$/.test(number || '')
        || !Number.isSafeInteger(Number(number))) throw new Error('Invalid item type or number.');
    numbers = [Number(number)];
  } else throw new Error('Unsupported event.');
  const ids = exemptIds(env);
  let contributors;
  let validations;
  let forcedFailure;
  try {
    contributors = registry(env.SUSTECH_VERIFIED_CONTRIBUTORS);
    validations = registry(env.SUSTECH_VALIDATED_PRS);
  } catch {
    forcedFailure = 'Contribution policy registry is invalid; maintainer configuration review is required.';
  }
  for (const number of [...new Set(numbers)]) {
    if (kind === 'pull_request') {
      const { data: pr } = await github.rest.pulls.get({ ...repo, pull_number: number });
      if (pr.base.repo.full_name.toLowerCase() !== `${repo.owner}/${repo.repo}`.toLowerCase()) continue;
      if (context.eventName === 'workflow_run' && pr.head.sha !== context.payload.workflow_run.head_sha) continue;
      await checkPR(github, repo, pr, contributors, validations, forcedFailure, ids);
    } else {
      if (forcedFailure) throw new Error(forcedFailure);
      const { data: issue } = await github.rest.issues.get({ ...repo, issue_number: number });
      if (issue.pull_request) throw new Error('Use kind=pull_request for a pull request.');
      await triage(github, repo, issue, contributors, ids);
    }
  }
  if (forcedFailure) throw new Error(forcedFailure);
  if (!numbers.length) {
    core.info('No current open pull request matches this completed run; no unrelated head was changed.');
    return;
  }
  core.info('Contribution policy evaluation completed; no identity documents processed.');
}

module.exports = { CHECK, LIVE, NA, registry, member, checked, eligibility, issueLabel, checkPR, run };
