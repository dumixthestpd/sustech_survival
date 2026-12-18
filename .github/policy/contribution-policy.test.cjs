'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { CHECK, LIVE, NA, registry, eligibility, issueLabel, run } = require('./contribution-policy.cjs');

const sha = 'a'.repeat(40);
const owner = 'maintainer';
const contributors = { student: { role: 'student', basis: 'github-affiliation', reference: 'campus-one' } };
const validations = { 7: { head_sha: sha, mode: 'logged-in', reference: 'validated-one' } };
function pr(overrides = {}) {
  return { number: 7, state: 'open', user: { login: 'Student' }, head: { sha },
    base: { repo: { full_name: 'maintainer/project' } }, labels: [],
    body: `Verification reference: campus-one\n- [x] ${LIVE}`, ...overrides };
}

test('first-time contributors fail without acceptance; an old contributor badge is insufficient', () => {
  assert.equal(eligibility(pr({ author_association: 'CONTRIBUTOR' }), owner, {}, validations).ok, false);
  assert.equal(eligibility(pr(), owner, contributors, validations).ok, true);
});

test('public affiliation and private verification both work for accepted campus roles', () => {
  for (const role of ['student', 'staff', 'visitor', 'alumnus']) {
    for (const basis of ['github-affiliation', 'private-verification']) {
      const records = { student: { ...contributors.student, role, basis } };
      assert.equal(eligibility(pr(), owner, records, validations).ok, true);
    }
  }
});

test('accepted contributors reuse affiliation proof but need validation for every PR head', () => {
  assert.equal(eligibility(pr(), owner, contributors, {}).ok, false);
  assert.equal(eligibility(pr({ head: { sha: 'b'.repeat(40) } }), owner, contributors, validations).ok, false);
  assert.equal(eligibility(pr({ body: `Verification reference: wrong\n- [x] ${LIVE}` }), owner, contributors, validations).ok, false);
  assert.equal(eligibility(pr(), owner, { student: { ...contributors.student, basis: 'unreviewed' } }, validations).ok, false);
});

test('a current-head record cannot substitute for the explicit logged-in declaration', () => {
  for (const checkbox of ['- [ ] ', '', '> - [x] ']) {
    assert.equal(eligibility(pr({ body: `Verification reference: campus-one\n${checkbox}${LIVE}` }), owner, contributors, validations).ok, false);
  }
});

test('documentation/CI exception needs explicit statement and maintainer reason', () => {
  const docPR = pr({ body: `Verification reference: campus-one\n- [x] ${NA}` });
  const record = { 7: { ...validations[7], mode: 'not-applicable', reason: 'Only contribution documentation changed.' } };
  assert.equal(eligibility(docPR, owner, contributors, record).ok, true);
  assert.equal(eligibility(docPR, owner, contributors, { 7: { ...record[7], reason: '' } }).ok, false);
  assert.equal(eligibility(pr({ body: docPR.body + `\n- [x] ${LIVE}` }), owner, contributors, record).ok, false);
});

test('only repository owner gets the owner exception', () => {
  assert.equal(eligibility(pr({ user: { login: 'Maintainer' }, body: '' }), owner, {}, {}).ok, true);
  assert.equal(eligibility(pr({ user: { login: 'dependabot[bot]' } }), owner, {}, {}).ok, false);
});

test('malformed registry fails closed and inherited properties are not accepted', () => {
  for (const raw of ['null', '[]', '"bad"', '{']) assert.throws(() => registry(raw));
  assert.deepEqual(registry(''), {});
  assert.equal(eligibility(pr({ user: { login: 'constructor' } }), owner, {}, validations).ok, false);
});

test('issue priority respects accepted affiliation and explicit outsider declaration', () => {
  assert.equal(issueLabel(pr(), owner, contributors), 'triage:campus');
  assert.equal(issueLabel(pr(), owner, {}), 'triage:unverified');
  assert.equal(issueLabel(pr({ body: '### SUSTech relationship\r\n\r\nUnaffiliated\r\n\r\n### Problem' }), owner, {}), 'triage:external');
  assert.equal(issueLabel(pr({ body: '### SUSTech relationship\n\nPrefer private verification' }), owner, {}), 'triage:unverified');
});

function fixture(eventName, payload, currentPR = pr(), existingChecks = []) {
  const writes = [];
  const listChecks = async () => existingChecks;
  const listAssociated = async () => [{ number: 7 }];
  const listLabels = async () => [{ name: 'triage:campus' }];
  const github = {
    paginate: async (fn, args) => fn(args),
    rest: {
      pulls: { get: async () => ({ data: currentPR }) },
      repos: { listPullRequestsAssociatedWithCommit: listAssociated },
      checks: { listForRef: listChecks,
        create: async args => writes.push(['create', args]),
        update: async args => writes.push(['update', args]) },
      issues: { get: async () => ({ data: currentPR }), listLabelsForRepo: listLabels,
        addLabels: async args => writes.push(['addLabels', args]),
        removeLabel: async args => writes.push(['removeLabel', args]),
        createLabel: async args => writes.push(['createLabel', args]) },
    },
  };
  return { github, context: { eventName, payload, repo: { owner, repo: 'project' } },
    core: { info() {} }, env: { SUSTECH_VERIFIED_CONTRIBUTORS: JSON.stringify(contributors),
      SUSTECH_VALIDATED_PRS: JSON.stringify(validations) }, writes };
}

test('empty workflow PR association falls back to commit API and fails unaccepted author', async () => {
  const f = fixture('workflow_run', { workflow_run: { event: 'pull_request', head_sha: sha, pull_requests: [] } });
  f.env.SUSTECH_VERIFIED_CONTRIBUTORS = '{}';
  await run(f);
  assert.equal(f.writes[0][0], 'create');
  assert.equal(f.writes[0][1].head_sha, sha);
  assert.equal(f.writes[0][1].conclusion, 'failure');
  assert.equal(f.writes[0][1].name, CHECK);
});

test('old run, closed PR, another base repository, and main push cannot validate current PR', async () => {
  for (const [event, current] of [
    [{ event: 'pull_request', head_sha: 'old' }, pr()],
    [{ event: 'pull_request', head_sha: sha }, pr({ state: 'closed' })],
    [{ event: 'pull_request', head_sha: sha }, pr({ base: { repo: { full_name: 'another/repo' } } })],
    [{ event: 'push', head_sha: sha }, pr()],
  ]) {
    const f = fixture('workflow_run', { workflow_run: event }, current);
    await run(f);
    assert.deepEqual(f.writes, []);
  }
});

test('manual review updates only matching GitHub Actions check, not unrelated check', async () => {
  const id = `sustech-affiliation:7:${sha}`;
  const f = fixture('workflow_dispatch', { inputs: { kind: 'pull_request', number: '7' } }, pr(), [
    { id: 1, external_id: id, app: { slug: 'other-app' } },
    { id: 2, external_id: id, app: { slug: 'github-actions' } },
  ]);
  await run(f);
  assert.equal(f.writes[0][0], 'update');
  assert.equal(f.writes[0][1].check_run_id, 2);
  assert.equal(f.writes[0][1].conclusion, 'success');
});

test('invalid registries replace an existing successful check with a generic current-PR failure', async () => {
  const id = `sustech-affiliation:7:${sha}`;
  for (const [eventName, payload] of [
    ['workflow_dispatch', { inputs: { kind: 'pull_request', number: '7' } }],
    ['workflow_run', { workflow_run: { event: 'pull_request', head_sha: sha, pull_requests: [] } }],
  ]) {
    for (const key of ['SUSTECH_VERIFIED_CONTRIBUTORS', 'SUSTECH_VALIDATED_PRS']) {
      for (const raw of ['{"private-config-marker":', '["private-config-marker"]']) {
        const f = fixture(eventName, payload, pr(), [
          { id: 1, external_id: id, app: { slug: 'other-app' }, conclusion: 'success' },
          { id: 2, external_id: `sustech-affiliation:8:${sha}`, app: { slug: 'github-actions' }, conclusion: 'success' },
          { id: 3, external_id: id, app: { slug: 'github-actions' }, conclusion: 'success' },
        ]);
        f.env[key] = raw;
        await assert.rejects(run(f), error => {
          assert.match(error.message, /registry.*invalid/i);
          assert.doesNotMatch(error.message, /private-config-marker/);
          return true;
        });
        assert.equal(f.writes.length, 1);
        assert.equal(f.writes[0][0], 'update');
        assert.equal(f.writes[0][1].check_run_id, 3);
        assert.equal(f.writes[0][1].conclusion, 'failure');
        assert.match(f.writes[0][1].output.summary, /registry.*invalid/i);
        assert.doesNotMatch(JSON.stringify(f.writes), /private-config-marker/);
      }
    }
  }
});

test('invalid registry creates a failing check even for the owner exception', async () => {
  const f = fixture('workflow_dispatch', { inputs: { kind: 'pull_request', number: '7' } },
    pr({ user: { login: owner } }));
  f.env.SUSTECH_VALIDATED_PRS = 'null';
  await assert.rejects(run(f), /registry.*invalid/i);
  assert.equal(f.writes.length, 1);
  assert.equal(f.writes[0][0], 'create');
  assert.equal(f.writes[0][1].head_sha, sha);
  assert.equal(f.writes[0][1].external_id, `sustech-affiliation:7:${sha}`);
  assert.equal(f.writes[0][1].conclusion, 'failure');
});

test('invalid registry preserves current-PR targeting guards', async () => {
  for (const current of [pr({ state: 'closed' }), pr({ head: { sha: 'new' } }),
    pr({ base: { repo: { full_name: 'another/repo' } } })]) {
    const f = fixture('workflow_run', { workflow_run: { event: 'pull_request', head_sha: sha } }, current);
    f.env.SUSTECH_VERIFIED_CONTRIBUTORS = '{';
    await assert.rejects(run(f), /registry.*invalid/i);
    assert.deepEqual(f.writes, []);
  }
});

test('invalid registries fail issue jobs without changing triage labels', async () => {
  for (const [eventName, payload] of [
    ['issues', { issue: { number: 7 } }],
    ['workflow_dispatch', { inputs: { kind: 'issue', number: '7' } }],
  ]) {
    for (const key of ['SUSTECH_VERIFIED_CONTRIBUTORS', 'SUSTECH_VALIDATED_PRS']) {
      const f = fixture(eventName, payload);
      f.env[key] = '{"private-config-marker":';
      await assert.rejects(run(f), error => {
        assert.match(error.message, /registry.*invalid/i);
        assert.doesNotMatch(error.message, /private-config-marker/);
        return true;
      });
      assert.deepEqual(f.writes, []);
    }
  }
});

test('dispatch rejects injected identifiers and invalid item types before any writes', async () => {
  for (const [kind, number] of [['issue', '7; echo bad'], ['issue', '0'], ['issue', '999999999999999999999'], ['shell', '7']]) {
    const f = fixture('workflow_dispatch', { inputs: { kind, number } });
    await assert.rejects(run(f), /Invalid item/);
    assert.deepEqual(f.writes, []);
  }
});

test('issue reclassification preserves severity labels and sends no comments', async () => {
  const f = fixture('issues', { issue: { number: 7 } }, pr({ labels: ['bug', 'critical', 'triage:unverified'] }));
  await run(f);
  assert.deepEqual(f.writes.map(([method]) => method), ['addLabels', 'removeLabel']);
  assert.equal(f.writes[1][1].name, 'triage:unverified');
  const same = fixture('issues', { issue: { number: 7 } }, pr({ labels: ['bug', 'triage:campus'] }));
  await run(same);
  assert.deepEqual(same.writes, []);
});

test('privileged workflow only checks out trusted default branch and uses data-only variables', () => {
  const workflow = fs.readFileSync(path.join(__dirname, '../workflows/contribution-policy.yml'), 'utf8');
  assert.match(workflow, /ref: \$\{\{ github\.event\.repository\.default_branch \}\}/);
  assert.match(workflow, /persist-credentials: false/);
  // The roster contains numeric IDs only. No personal access token is used.
  const roster = 'SUSTECH_VIBECODING_MEMBERS: ${{ secrets.SUSTECH_VIBECODING_MEMBERS }}';
  assert.ok(workflow.includes(roster));
  assert.doesNotMatch(workflow.replace(roster, ''), /pull_request_target|download-artifact|head\.sha|github\.event\.inputs|secrets\./);
});

test('workflow concurrency serializes all events and queues pending runs without replacement', () => {
  const workflow = fs.readFileSync(path.join(__dirname, '../workflows/contribution-policy.yml'), 'utf8');
  assert.match(workflow, /^concurrency:\r?\n  group: contribution-policy\r?\n  queue: max\r?\n  cancel-in-progress: false\r?$/m);
});


function dependabot(overrides = {}) {
  return pr({ user: { login: 'dependabot[bot]', id: 49699333, type: 'Bot' }, body: '',
    head: { sha, ref: 'dependabot/github_actions/action-update', repo: { full_name: 'maintainer/project' } }, ...overrides });
}
const dependencyReview = { 7: { head_sha: sha, mode: 'not-applicable', reference: 'dependency-one',
  reason: 'Reviewed exact-head dependency-only action update; no campus service behavior changed.' } };

test('reviewed official Dependabot needs no human affiliation or author checkbox', () => {
  assert.equal(eligibility(dependabot(), owner, {}, dependencyReview).ok, true);
});

test('Dependabot still needs exact-head reviewed dependency-only evidence', () => {
  for (const records of [{}, {7:{...dependencyReview[7], head_sha:'b'.repeat(40)}},
    {7:{...dependencyReview[7], reason:''}}, {7:{...dependencyReview[7], mode:'logged-in'}},
    {7:{...dependencyReview[7], reference:''}}]) {
    assert.equal(eligibility(dependabot(), owner, {}, records).ok, false);
  }
});

test('bot exemptions reject spoofed identity, foreign repositories and non-Dependabot branches', () => {
  const real = dependabot();
  for (const candidate of [
    dependabot({user:{...real.user,id:123}}), dependabot({user:{...real.user,type:'User'}}),
    dependabot({user:{...real.user,login:'dependabot-helper'}}),
    dependabot({head:{...real.head,repo:{full_name:'fork/project'}}}),
    dependabot({head:{...real.head,ref:'main'}}), dependabot({head:{sha}}),
  ]) assert.equal(eligibility(candidate, owner, {}, dependencyReview).ok, false);
});

test('double-empty PR associations fall back to current open heads in the base repository', async () => {
  const f = fixture('workflow_run', {workflow_run:{event:'pull_request',head_sha:sha,pull_requests:[]}});
  f.github.rest.repos.listPullRequestsAssociatedWithCommit = async () => [];
  let listed;
  f.github.rest.pulls.list = async args => { listed=args; return [pr()]; };
  f.env.SUSTECH_VERIFIED_CONTRIBUTORS='{}';
  await run(f);
  assert.equal(listed.owner, owner); assert.equal(listed.repo,'project'); assert.equal(listed.state,'open');
  assert.equal(f.writes.length,1); assert.equal(f.writes[0][1].head_sha,sha);
  assert.equal(f.writes[0][1].conclusion,'failure');
});

test('double-empty association fallback never writes checks for stale, closed or foreign heads', async () => {
  const f = fixture('workflow_run', {workflow_run:{event:'pull_request',head_sha:sha,pull_requests:[]}});
  f.github.rest.repos.listPullRequestsAssociatedWithCommit=async()=>[];
  f.github.rest.pulls.list=async()=>[pr({state:'closed'}),pr({head:{sha:'old'}}),pr({base:{repo:{full_name:'other/project'}}})];
  const notes=[];f.core.info=message=>notes.push(message);
  await run(f);
  assert.deepEqual(f.writes,[]);
  assert.match(notes.join(' '),/No current open pull request/);
});

test('double-empty association fallback can validate the reviewed current head', async () => {
  const f=fixture('workflow_run',{workflow_run:{event:'pull_request',head_sha:sha,pull_requests:[]}});
  f.github.rest.repos.listPullRequestsAssociatedWithCommit=async()=>[];
  f.github.rest.pulls.list=async()=>[pr()];
  await run(f);
  assert.equal(f.writes.length,1); assert.equal(f.writes[0][1].conclusion,'success');
});

test('invalid registries cannot pass through the official Dependabot exception', async () => {
  const f=fixture('workflow_dispatch',{inputs:{kind:'pull_request',number:'7'}},dependabot());
  f.env.SUSTECH_VERIFIED_CONTRIBUTORS='null';
  await assert.rejects(run(f),/registry.*invalid/i);
  assert.equal(f.writes.length,1); assert.equal(f.writes[0][1].conclusion,'failure');
});

test('organization and maintainer exemptions waive only affiliation', async () => {
  const user = { login: 'renamed', type: 'User', id: 123 };
  const now = Math.floor(Date.now() / 1000);
  const snapshot = { org: 347401844, issued: now, ids: [123] };
  const body = '- [x] ' + LIVE;
  async function passes(data, overrides = {}, records = validations, trusted = '[]') {
    const f = fixture('workflow_dispatch', { inputs: { kind: 'pull_request', number: '7' } },
      pr({ user, body, ...overrides }));
    f.env.SUSTECH_VIBECODING_MEMBERS = JSON.stringify(data);
    f.env.SUSTECH_TRUSTED_USER_IDS = trusted;
    f.env.SUSTECH_VALIDATED_PRS = JSON.stringify(records);
    await run(f);
    return f.writes[0][1].conclusion === 'success';
  }
  assert.equal(await passes(snapshot), true);
  assert.equal(await passes({}, {}, validations, '[123]'), true);
  assert.equal(await passes(snapshot, {}, {}), false);
  assert.equal(await passes(snapshot, { body: '' }), false);
  assert.equal(await passes(snapshot, { head: { sha: 'changed' } }), false);
  assert.equal(await passes(snapshot, { user: { ...user, type: 'Bot' } }), false);
  assert.equal(await passes(snapshot, { user: { ...user, id: 124 } }), false);
  for (const bad of [{}, { ...snapshot, issued: now - 259200 }, { ...snapshot, org: 1 }, { ...snapshot, ids: ['123'] }]) {
    assert.equal(await passes(bad), false);
  }
  const f = fixture('issues', { issue: { number: 7 } }, pr({ user, labels: [] }));
  f.env.SUSTECH_VIBECODING_MEMBERS = JSON.stringify(snapshot);
  await run(f);
  assert.deepEqual(f.writes[0][1].labels, ['triage:campus']);
  const manual = fixture('workflow_dispatch', { inputs: { kind: 'pull_request', number: '7' } });
  manual.env.SUSTECH_VIBECODING_MEMBERS = 'broken';
  await run(manual);
  assert.equal(manual.writes[0][1].conclusion, 'success');
});
