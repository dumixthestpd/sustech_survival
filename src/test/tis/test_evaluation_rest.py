import json
from copy import deepcopy
from pathlib import Path
import pytest
from sustech_survival.tis.eval.rest import EvaluationForm, EvaluationClient

@pytest.fixture
def pages():
    result = json.loads((Path(__file__).parent/'fixtures/evaluation-pages.json').read_text(encoding='utf-8'))
    # The captured metadata was null; the sanitized fixture hid the default bug.
    for page in result:
        page['pjxtPjjgPjjgckb'][0]['sfnm'] = None
    return result

def test_quick_scores_leave_non_rating_questions_and_manual_answers(pages):
    form=EvaluationForm(pages)
    q=form.questions[0]
    form.answer(q.key, 6)
    form.quick_score(9)
    assert form.questions[0].answer == 6
    assert all(q.answer is None for q in form.questions if q.kind != 'rating')
    assert sum(q.answer == 9 for q in form.questions) == 15

def test_weighted_draft_uses_server_metadata_and_does_not_submit(pages):
    form=EvaluationForm(pages)
    form.quick_score(10)
    body=form.draft_body(0)
    assert body['pjzt']=='2'
    assert body['pjjglist'][0]['pjdf']==70
    assert body['pjjglist'][0]['bprdm']=='subject-0'
    assert body['pjjglist'][0]['pjxxlist'][0]['xxdalist']==[10]
    assert 'dalx' not in body['pjjglist'][0]['pjxxlist'][0]

def test_zero_and_text_choice_answers_round_trip(pages):
    form=EvaluationForm(pages)
    rating=form.questions[0];form.answer(rating.key,0)
    choice=next(q for q in form.questions if q.kind=='choice')
    text=next(q for q in form.questions if q.kind=='text')
    form.answer(choice.key,choice.options[1]['tmxxid']);form.answer(text.key,'Specific feedback')
    assert form.draft_body(0)['pjjglist'][0]['pjxxlist'][0]['xxdalist']==[0]
    answers=form.draft_body(2)['pjjglist'][0]['pjxxlist']
    assert next(a for a in answers if a['wjstid']==choice.id)['xxdalist']==[choice.options[1]['tmxxid']]
    assert next(a for a in answers if a['wjstid']==text.id)['wjstctid']==text.option_id
    with pytest.raises(ValueError): form.answer(rating.key,11)
    with pytest.raises(ValueError): form.answer(choice.key,'not-an-option')

def test_submitted_forms_cannot_be_saved(pages):
    with pytest.raises(ValueError): EvaluationForm(pages,status='2').draft_body(0)


class Response:
    def __init__(self, data): self.data=data
    def json(self): return self.data
    def raise_for_status(self): pass

class Session:
    def __init__(self, pages, fail_save=0):
        self.pages=pages;self.calls=[];self.saves=0;self.fail_save=fail_save;self.uid='fixture-student'
    def get(self, url, **kwargs): return Response({'content':{'yhdm':self.uid}})
    def request(self, method, url, **kwargs):
        self.calls.append((method,url,deepcopy(kwargs)))
        path=url.split('.cn')[-1]
        if path.endswith('listObtainPersonnelEvaluationTasks'):
            return Response({'code':200,'result':{'list':[{'rwid':'fixture-task','firstwjid':'form-0','rwxnxq':'2026-20271','rwmc':'Fixture','rwjssj':'2026-12-26'}],'total':1}})
        if path.endswith('listEcaluationRalationshipEnriry'):
            assert kwargs['params']['pjrdm']==self.uid
            return Response({'code':'200','result':{'list':[{'rwid':'fixture-task','wjid':'form-0','xnxq':'2026-20271','pjrdm':self.uid,'lsjgzt':'0','kcmc':'Fixture'}],'total':1}})
        if path.endswith('getQuestionnaireTopic'):
            return Response({'code':200,'result':[self.pages[0]]})
        if path.endswith('stepUpAndDownEvaluationMessage'):
            n=int(kwargs['json']['wjid'].split('-')[-1])
            return Response({'code':'200','result':[self.pages[n]]})
        if path.endswith('submitSaveEvaluation'):
            self.saves+=1
            if self.saves==self.fail_save: raise TimeoutError('unconfirmed')
            assert kwargs['json']['pjzt']=='2'
            assert kwargs['json']['pjidlist']==([] if self.saves==1 else [{'pjid':f'receipt-{self.saves-1}', 'sfnm':'1'}])
            return Response({'code':200,'result':[{'pjid':f'receipt-{self.saves}'}]})
        raise AssertionError(path)

def test_real_identity_and_all_pages_are_read_without_saving(pages):
    session=Session(pages);client=EvaluationClient(session=session)
    rows=client.evaluations('2026-2027-1');assert len(rows)==1
    form=client.open_form(rows[0]);assert len(form.pages)==3
    client.save_draft(form)
    assert session.saves==0

def test_explicit_draft_save_chains_receipts_without_submitting(pages):
    session=Session(pages);client=EvaluationClient(session=session)
    form=EvaluationForm(pages,owner=session.uid);form.quick_score(8)
    assert client.save_draft(form,dry_run=False)==[{'pjid':'receipt-3'}]
    assert session.saves==3

def test_failed_save_is_not_retried_or_followed_by_more_writes(pages):
    session=Session(pages,fail_save=2);client=EvaluationClient(session=session)
    form=EvaluationForm(pages,owner=session.uid)
    with pytest.raises(TimeoutError): client.save_draft(form,dry_run=False)
    assert session.saves==2
    assert form.receipts==[{'pjid':'receipt-1'}]

def test_account_change_blocks_write(pages):
    session=Session(pages);client=EvaluationClient(session=session)
    form=EvaluationForm(pages,owner=session.uid)
    session.uid='someone-else'
    with pytest.raises(ValueError,match='Account changed'): client.save_draft(form,dry_run=False)
    assert session.saves==0


def test_server_anonymous_companion_does_not_become_another_target(pages):
    from copy import deepcopy
    for page in pages:
        companion=deepcopy(page['pjxtPjjgPjjgckb'][0]);companion['bprdm']='anonymous-companion'
        page['pjxtPjjgPjjgckb'].append(companion)
    form=EvaluationForm(pages)
    assert form.draft_body(1)['pjjglist'][0]['bprdm']=='subject-1'


@pytest.mark.parametrize('anonymous', [None, '0', 0, '1'])
def test_anonymous_policy_is_explicit_without_inventing_names(pages, anonymous):
    meta = pages[0]['pjxtPjjgPjjgckb'][0]
    meta.update(sfnm=anonymous, pjrxm=None, bprmc='')
    prior = [{'pjid': 'confirmed', 'sfnm': None}]
    form = EvaluationForm(pages)
    body = form.draft_body(0, prior)
    assert body['pjjglist'][0]['sfnm'] == '1'
    assert body['pjjglist'][0]['pjrxm'] is None
    assert body['pjjglist'][0]['bprmc'] == ''
    assert body['pjidlist'] == [{'pjid': 'confirmed', 'sfnm': '1'}]
    assert prior == [{'pjid': 'confirmed', 'sfnm': None}]
    assert form.pages[0]['pjxtPjjgPjjgckb'][0]['sfnm'] == anonymous


@pytest.mark.parametrize('page_index', [0, 1, 2])
def test_foreign_returned_page_is_rejected_before_navigation_or_save(pages, page_index):
    pages[page_index]['pjxtPjjgPjjgckb'][0]['pjrdm'] = 'foreign-account'
    session = Session(pages)
    client = EvaluationClient(session=session)
    with pytest.raises(ValueError, match='another account'):
        client.open_form({'pjrdm': session.uid, 'lsjgzt': '0'})
    navigation = [c for c in session.calls if c[1].endswith('stepUpAndDownEvaluationMessage')]
    assert len(navigation) == page_index
    assert session.saves == 0


def test_every_page_in_a_returned_batch_is_owner_checked(pages, monkeypatch):
    pages[-1]['pjxtPjjgPjjgckb'][0]['pjrdm'] = 'foreign-account'
    session = Session(pages)
    client = EvaluationClient(session=session)
    monkeypatch.setattr(client, '_request', lambda *args, **kwargs: deepcopy(pages))
    with pytest.raises(ValueError, match='another account'):
        client.open_form({'pjrdm': session.uid})


@pytest.mark.parametrize('page_index', [0, 1, 2])
def test_mutated_page_owner_blocks_all_writes(pages, page_index):
    session = Session(pages)
    client = EvaluationClient(session=session)
    form = EvaluationForm(pages, owner=session.uid)
    form.pages[page_index]['pjxtPjjgPjjgckb'][0]['pjrdm'] = 'foreign-account'
    with pytest.raises(ValueError, match='another account'):
        client.save_draft(form, dry_run=False)
    assert session.saves == 0


def test_outgoing_payload_owner_is_checked_before_first_write(pages, monkeypatch):
    session = Session(pages)
    client = EvaluationClient(session=session)
    form = EvaluationForm(pages, owner=session.uid)
    draft_body = form.draft_body

    def altered_body(index, *args, **kwargs):
        body = draft_body(index, *args, **kwargs)
        if index == 2:
            body['pjjglist'][0]['pjrdm'] = 'foreign-account'
        return body

    monkeypatch.setattr(form, 'draft_body', altered_body)
    with pytest.raises(ValueError, match='another account'):
        client.save_draft(form, dry_run=False)
    assert session.saves == 0


@pytest.mark.parametrize('flag', ['1', 1])
@pytest.mark.parametrize('wrapped', [False, True])
def test_proxy_task_is_rejected_without_loading_or_writing(pages, flag, wrapped):
    session = Session(pages)
    course = {'pjrdm': session.uid, 'lsjgzt': '0', 'proxyFlag': flag}
    if wrapped:
        course = {'raw': course}
    with pytest.raises(ValueError, match='[Pp]roxy|delegated'):
        EvaluationClient(session=session).open_form(course)
    assert session.calls == []


@pytest.mark.parametrize('state', ['1', '2', '4', '5'])
def test_noneditable_course_never_becomes_a_draft(pages, state):
    session = Session(pages)
    client = EvaluationClient(session=session)
    with pytest.raises(ValueError, match='not editable'):
        client.open_form({'pjrdm': session.uid, 'lsjgzt': state})
    with pytest.raises(ValueError, match='not editable'):
        client.save_draft(EvaluationForm(pages, owner=session.uid, status=state), dry_run=False)
    assert session.calls == []


def test_confirmed_receipts_survive_reused_form_and_are_copied_anonymously(pages):
    session = Session(pages)
    client = EvaluationClient(session=session)
    form = EvaluationForm(pages, owner=session.uid)
    first_result = client.save_draft(form, dry_run=False)
    assert first_result == [{'pjid': 'receipt-3'}]
    assert client.save_draft(form, dry_run=False) == [{'pjid': 'receipt-6'}]
    saves = [c[2]['json'] for c in session.calls if c[1].endswith('submitSaveEvaluation')]
    assert saves[3]['pjidlist'] == [{'pjid': 'receipt-3', 'sfnm': '1'}]
    assert all(body['pjjglist'][0]['sfnm'] == '1' for body in saves)
    assert first_result == [{'pjid': 'receipt-3'}]
    assert form.receipts == [{'pjid': 'receipt-6'}]
    assert form.uncertain is False


def test_uncertain_save_blocks_reuse_until_fresh_load(pages):
    session = Session(pages, fail_save=2)
    client = EvaluationClient(session=session)
    form = EvaluationForm(pages, owner=session.uid)
    with pytest.raises(TimeoutError):
        client.save_draft(form, dry_run=False)
    assert form.receipts == [{'pjid': 'receipt-1'}]
    assert form.uncertain is True
    with pytest.raises(RuntimeError, match='reload'):
        client.save_draft(form, dry_run=False)
    assert session.saves == 2
    fresh = client.open_form({'pjrdm': session.uid})
    assert fresh.uncertain is False
    session.saves = 0  # New fake server sequence for the freshly loaded form.
    session.fail_save = 0
    client.save_draft(fresh, dry_run=False)
    assert session.saves == 3


@pytest.mark.parametrize('failure', [TimeoutError, ValueError, RuntimeError, KeyboardInterrupt])
def test_any_write_error_locks_form_and_preserves_confirmed_receipts(pages, monkeypatch, failure):
    session = Session(pages)
    client = EvaluationClient(session=session)
    form = EvaluationForm(pages, owner=session.uid)
    client.save_draft(form, dry_run=False)

    def fail(*args, **kwargs):
        raise failure('unconfirmed')

    monkeypatch.setattr(client, '_request', fail)
    with pytest.raises(failure):
        client.save_draft(form, dry_run=False)
    assert form.uncertain is True
    assert form.receipts == [{'pjid': 'receipt-3'}]
    with pytest.raises(RuntimeError, match='reload'):
        client.save_draft(form, dry_run=False)


@pytest.mark.parametrize('result', [None, {}, [], [None], [{}], [{'pjid': None}],
                                  [{'pjid': ''}], [{'pjid': 'ok'}, {}],
                                  [{'pjid': 'ok', 'pjrdm': 'foreign-account'}]])
def test_invalid_receipt_response_locks_form(pages, monkeypatch, result):
    session = Session(pages)
    client = EvaluationClient(session=session)
    form = EvaluationForm(pages, owner=session.uid)
    form.receipts = [{'pjid': 'last-confirmed'}]
    calls = []

    def respond(*args, **kwargs):
        calls.append(deepcopy(kwargs))
        return deepcopy(result)

    monkeypatch.setattr(client, '_request', respond)
    with pytest.raises(RuntimeError, match='reload'):
        client.save_draft(form, dry_run=False)
    assert form.receipts == [{'pjid': 'last-confirmed'}]
    assert form.uncertain is True
    with pytest.raises(RuntimeError, match='reload'):
        client.save_draft(form, dry_run=False)
    assert len(calls) == 1


def test_dry_run_labels_partial_receipt_chain_without_inventing_receipts(pages):
    session = Session(pages)
    client = EvaluationClient(session=session)
    form = EvaluationForm(pages, owner=session.uid)
    form.receipts = [{'pjid': 'confirmed', 'sfnm': None}]
    preview = client.save_draft(form)
    assert preview[0]['pjidlist'] == [{'pjid': 'confirmed', 'sfnm': '1'}]
    for index, body in enumerate(preview):
        assert body['_dry_run']['receipt_chain'] == 'partial; not a real save chain'
        assert body['_dry_run']['awaiting_receipt_from_page'] == (index - 1 if index else None)
        if index:
            assert body['pjidlist'] is None
    assert form.receipts == [{'pjid': 'confirmed', 'sfnm': None}]
    assert session.calls == []


def test_lab_teacher_group_context_is_preserved_on_the_wire(pages):
    meta=pages[1]['pjxtPjjgPjjgckb'][0]
    meta['kcdm']='TEST101,TEST101,TEST101,TEST101'
    meta['rwh']='section-1,fixture-section,section-2,section-3'
    form=EvaluationForm(pages,owner='fixture-student')
    form.quick_score(9)
    row=form.draft_body(1)['pjjglist'][0]
    assert row['kcdm']==meta['kcdm']
    assert row['rwh']==meta['rwh']
    assert row['pjrdm']=='fixture-student'
    assert row['sfnm']=='1'
