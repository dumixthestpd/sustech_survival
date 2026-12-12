"""Current TIS evaluation REST protocol, observed 2026-12-12.

Reads never save. Draft writes are explicit, sequential and never retried.
Formal submission is deliberately not part of this client.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from ... import _net
from ...semester import Semester
from ...sso import TISAuth


def _reject_proxy(*sources):
    if any(str(source.get("proxyFlag")) == "1" for source in sources):
        raise ValueError("Proxy/delegated evaluations require the official page")


def _validate_page_owner(page, owner):
    meta = page["pjxtPjjgPjjgckb"][0]
    _reject_proxy(page, page["pjxtWjWjbReturnEntity"], meta)
    if not owner or str(meta.get("pjrdm")) != owner:
        raise ValueError("Evaluation belongs to another account; reload the evaluation")


def _anonymous_receipts(receipts):
    result = deepcopy(receipts)
    for receipt in result:
        receipt["sfnm"] = "1"
    return result


@dataclass
class EvaluationQuestion:
    key: str
    id: str
    text: str
    kind: str
    page: int
    raw: dict
    option_id: str = ""
    options: list[dict] = field(default_factory=list)
    answer: Any = None

    @property
    def maximum(self):
        return {"2": 5, "3": 100, "4": 10}.get(str(self.raw.get("txlx")), self.raw.get("tmfz", 0))


class EvaluationForm:
    def __init__(self, pages: list[dict], *, status="0", owner=""):
        self.pages = deepcopy(pages)
        self.status, self.owner = str(status), owner
        self.questions: list[EvaluationQuestion] = []
        self.receipts: list = []
        self.uncertain = False
        for index, page in enumerate(self.pages):
            entity = page["pjxtWjWjbReturnEntity"]
            if entity.get("yxwjzblist") or str(entity.get("wjfs")) != "1":
                raise ValueError("Unsupported evaluation form; use the official page")
            if not page.get("pjxtPjjgPjjgckb"):
                raise ValueError("Unsupported evaluation target layout")
            _reject_proxy(page, entity, page["pjxtPjjgPjjgckb"][0])
            if self.owner:
                _validate_page_owner(page, self.owner)
            for section in entity.get("wjzblist", []):
                for raw in section.get("tklist", []):
                    if str(raw.get("sfyct")) == "2" or str(raw.get("sfzjt")) == "1":
                        raise ValueError("Conditional evaluation questions require the official page")
                    kind = {"5": "rating", "1": "choice", "6": "text"}.get(str(raw["tmlx"]))
                    if kind is None:
                        raise ValueError(f"Unsupported evaluation question type {raw['tmlx']}")
                    options = raw.get("tmxxlist") or []
                    for option in options if kind == "text" else [{}]:
                        q = EvaluationQuestion(
                            key=f"{index}:{raw['tmid']}:{option.get('tmxxid', '')}",
                            id=str(raw["tmid"]), text=raw.get("tgmc", ""), kind=kind,
                            page=index, raw=raw, option_id=str(option.get("tmxxid", "")), options=options,
                        )
                        saved = option.get("xxda") if kind == "text" else raw.get("tmxxda")
                        if isinstance(saved, list) and saved:
                            q.answer = saved[0]
                        self.questions.append(q)

    def answer(self, key: str, value):
        q = next(q for q in self.questions if q.key == key)
        if value is not None:
            if q.kind == "rating" and (isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= q.maximum):
                raise ValueError("Rating outside the questionnaire's scale")
            if q.kind == "choice" and value not in [str(o["tmxxid"]) for o in q.options]:
                raise ValueError("Unknown questionnaire option")
            if q.kind == "text" and not isinstance(value, str):
                raise ValueError("Text answer must be a string")
        q.answer = value

    def quick_score(self, score: int, *, replace=False):
        """Fill rating questions only; preserve manual answers by default."""
        for q in self.questions:
            if q.kind == "rating" and (replace or q.answer is None):
                self.answer(q.key, score)

    def draft_body(self, page_index: int, prior_ids=None) -> dict:
        if self.status not in ("0", "3"):
            raise ValueError("This evaluation is not editable")
        page = self.pages[page_index]
        entity = page["pjxtWjWjbReturnEntity"]
        meta = page["pjxtPjjgPjjgckb"][0]
        fields = "bprdm bprmc kcdm kcmc pjfs pjid pjlx pjrdm pjrjsdm pjrxm rwh stzjid wjid wjssrwid wtjjy xhgs xnxq sqzt yxfz sdrs skjc sfnm".split()
        row = {k: deepcopy(meta.get(k)) for k in fields}
        row.update(pjmap=deepcopy(page["pjmap"]), pjsx=1, sfxxpj="1", zsxz=meta.get("pjrjsdm"), sfnm="1")
        answers, score = [], 0.0
        for q in self.questions:
            if q.page != page_index:
                continue
            self.answer(q.key, q.answer)
            values = [] if q.answer is None or q.answer == "" else [q.answer]
            answers.append(dict(sjly="1", stlx=q.raw["tmlx"], wjid=entity["wjid"],
                                wjssrwid=entity["rwid"], wjstctid=q.option_id,
                                wjstid=q.id, xxdalist=values))
            if values and q.kind == "rating":
                score += float(q.answer) / float(q.maximum) * float(q.raw.get("tmfz", 0))
            elif values and q.kind == "choice":
                score += float(next(o.get("xxfz", 0) for o in q.options if str(o["tmxxid"]) == q.answer) or 0)
        row.update(pjxxlist=answers, pjdf=round(score, 8))
        prior = self.receipts if prior_ids is None else prior_ids
        return {"pjidlist": _anonymous_receipts(prior), "pjjglist": [row], "pjzt": "2"}


class EvaluationClient:
    def __init__(self, *, auth=None, session=None):
        if session is None:
            auth = auth or TISAuth()
            if not auth.ensure()[0]:
                raise RuntimeError("TIS authentication unavailable")
            session = auth.session
        self.session = session

    def _request(self, method, path, **kwargs):
        response = self.session.request(method, TISAuth.BASE_URL + path,
                                        timeout=_net.service_timeout("tis"), **kwargs)
        response.raise_for_status()
        data = response.json()
        if str(data.get("code")) != "200":
            raise RuntimeError(f"TIS evaluation request failed: {path}")
        return data.get("result")

    def user_id(self):
        response = self.session.get(TISAuth.BASE_URL + "/user/me", timeout=_net.service_timeout("tis"))
        response.raise_for_status()
        data = response.json()
        uid = data.get("content", data).get("yhdm")
        if not uid:
            raise RuntimeError("TIS did not identify the signed-in user")
        return str(uid)

    def _list(self, path, params):
        rows = []
        for number in range(1, 101):
            result = self._request("GET", path, params={**params, "pageNum": number, "pageSize": 50})
            batch = result["list"]
            rows.extend(batch)
            if not batch or len(rows) >= int(result.get("total", len(rows))):
                return rows
        raise RuntimeError("Evaluation list exceeded pagination limit")

    def evaluations(self, xnxq=None, status="all"):
        term = Semester(xnxq).tis if xnxq else Semester.current().tis
        uid = self.user_id()
        tasks = self._list("/personnelEvaluation/listObtainPersonnelEvaluationTasks",
                           {"yhdm": uid, "rwmc": "", "sfyp": "0"})
        courses = []
        for task in tasks:
            if task.get("rwxnxq") != term:
                continue
            _reject_proxy(task)
            rows = self._list("/personnelEvaluation/listEcaluationRalationshipEnriry", {
                "pjrdm": uid, "wjid": task["firstwjid"], "rwid": task["rwid"],
                "sfyp": "0", "xnxq": term, "bpmc": "", "lsjgzt": "", "sfcxqbwj": "0",
            })
            for raw in rows:
                state = str(raw.get("lsjgzt", "0"))
                if status in ("draft", "saved") and state != "3" or status == "pending" and state != "0" or status == "submitted" and state not in ("2", "5"):
                    continue
                courses.append(dict(
                    course_name=raw.get("kcmc", ""), course_code=raw.get("kcdm", ""),
                    teacher=raw.get("skjsmc", ""), task_type=task.get("rwmc", ""),
                    lsjgzt=state, status_text={"0": "待评价", "1": "已放弃", "2": "已评价", "3": "已保存", "4": "未结课", "5": "已评价"}.get(state, "未知"),
                    deadline=task.get("rwjssj", ""), xnxq=term, wjid=raw.get("wjid", ""),
                    rwh=raw.get("rwh", ""), task_rwid=task["rwid"], raw=raw,
                ))
        return courses

    def open_form(self, course):
        raw = course.get("raw", course)
        _reject_proxy(course, raw)
        uid = self.user_id()
        if str(raw.get("pjrdm")) != uid:
            raise ValueError("Evaluation belongs to another account")
        if str(raw.get("lsjgzt", "0")) not in ("0", "3"):
            raise ValueError("This evaluation is not editable")
        keys = "id rwid wjid zdmc ypjcs xypjcs sxz pjrdm pjrmc bpdm bpmc kcdm kcmc rwh xn xq xnxq pjlxid sfksqbpj sfscjrwj pjfs yxsfktjst".split()
        params = {k: raw[k] for k in keys if raw.get(k) is not None}
        params["yxdm"] = raw.get("ctyxdm", "")
        pages = self._request("GET", "/personnelEvaluation/getQuestionnaireTopic", params=params)
        all_pages, seen = [], set()
        while pages:
            for page in pages:
                _validate_page_owner(page, uid)
            all_pages.extend(pages)
            current = pages[0]
            entity = current["pjxtWjWjbReturnEntity"]
            next_id = entity.get("nextid")
            if not next_id:
                return EvaluationForm(all_pages, status=raw.get("lsjgzt", "0"), owner=uid)
            if next_id in seen or len(seen) >= 12:
                raise RuntimeError("Evaluation page cycle")
            seen.add(next_id)
            meta = current["pjxtPjjgPjjgckb"][0]
            pages = self._request("POST", "/personnelEvaluation/stepUpAndDownEvaluationMessage", json={
                "onesjmap": current["onesjmap"], "pjmap": current["pjmap"],
                "pjrdm": meta["pjrdm"], "rwid": entity["rwid"], "wjid": next_id, "xnxq": meta["xnxq"],
            })
        raise RuntimeError("TIS returned an empty evaluation form")

    def save_draft(self, form: EvaluationForm, *, dry_run=True):
        # Every preview and write uses explicit anonymity, including receipt copies.
        if dry_run:
            bodies = [form.draft_body(i) for i in range(len(form.pages))]
            for i, body in enumerate(bodies):
                body["_dry_run"] = {
                    "receipt_chain": "partial; not a real save chain",
                    "awaiting_receipt_from_page": i - 1 if i else None,
                    "uncertain": form.uncertain,
                }
                if i:
                    body["pjidlist"] = None
            return bodies
        if form.uncertain:
            raise RuntimeError("Draft save result unconfirmed; reload before retrying")
        if self.user_id() != form.owner:
            raise ValueError("Account changed; reload the evaluation")
        # Construct/validate every page before the first write. No automatic retry.
        for page in form.pages:
            _validate_page_owner(page, form.owner)
        bodies = [form.draft_body(i) for i in range(len(form.pages))]
        for body in bodies:
            for row in body["pjjglist"]:
                if str(row.get("pjrdm")) != form.owner:
                    raise ValueError("Evaluation belongs to another account; reload the evaluation")
            for receipt in body["pjidlist"]:
                if "pjrdm" in receipt and str(receipt["pjrdm"]) != form.owner:
                    raise ValueError("Evaluation belongs to another account; reload the evaluation")
        receipts = deepcopy(form.receipts)
        for body in bodies:
            body["pjidlist"] = _anonymous_receipts(receipts)
            # Lock before the request: transport, decoding and validation failures
            # (including an interrupted call) all leave the outcome uncertain.
            form.uncertain = True
            result = self._request("POST", "/personnelEvaluation/submitSaveEvaluation", json=body)
            if not isinstance(result, list) or not result or any(
                not isinstance(receipt, dict)
                or not isinstance(receipt.get("pjid"), str)
                or not receipt["pjid"].strip()
                or ("pjrdm" in receipt and str(receipt["pjrdm"]) != form.owner)
                for receipt in result
            ):
                raise RuntimeError("Draft save result unconfirmed; reload before retrying")
            form.receipts = deepcopy(result)
            receipts = deepcopy(result)
            form.uncertain = False
        return receipts
