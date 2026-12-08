"""Pure readiness derived from state and active exact-version approvals."""

from collections.abc import Iterable, Mapping
from .schemas import (
    ApprovalRecord,
    BlockerCode as B,
    QuestionWorkflow,
    RoundWorkflow,
    ReadinessBlocker,
    QuestionReadinessReport,
    RoundReadinessReport,
)
from .states import (
    ApprovalStatus as S,
    ApprovalType as A,
    QuestionWorkflowState as Q,
    RoundWorkflowState as R,
)


def has_approval(
    approvals: Iterable[ApprovalRecord],
    kind: A,
    round_number: int,
    question_id: str | None,
    version: str | None,
) -> bool:
    return version is not None and any(
        a.status == S.ACTIVE
        and a.approval_type == kind
        and a.round_number == round_number
        and a.question_id == question_id
        and a.subject_version == version
        for a in approvals
    )


def question_readiness(
    question: QuestionWorkflow, approvals: Iterable[ApprovalRecord]
) -> QuestionReadinessReport:
    approvals = tuple(approvals)
    codes = []
    if question.state != Q.READY_FOR_ALLOCATION:
        codes.append(B.WRONG_STATE)
    for kind, version, missing_version, missing_approval, stale in (
        (
            A.RESEARCH,
            question.current_research_version,
            B.MISSING_RESEARCH_VERSION,
            B.MISSING_RESEARCH_APPROVAL,
            B.STALE_RESEARCH_APPROVAL,
        ),
        (
            A.IMPLEMENTATION,
            question.current_implementation_version,
            B.MISSING_IMPLEMENTATION_VERSION,
            B.MISSING_IMPLEMENTATION_APPROVAL,
            B.STALE_IMPLEMENTATION_APPROVAL,
        ),
    ):
        if version is None:
            codes.append(missing_version)
        relevant = tuple(
            a
            for a in approvals
            if a.round_number == question.round_number
            and a.question_id == question.question_id
            and a.approval_type == kind
        )
        if not has_approval(
            relevant, kind, question.round_number, question.question_id, version
        ):
            codes.append(
                stale
                if any(a.status == S.ACTIVE for a in relevant)
                else missing_approval
            )
    blockers = tuple(
        ReadinessBlocker(code=c, question_id=question.question_id) for c in codes
    )
    return QuestionReadinessReport(
        question_id=question.question_id, ready=not blockers, blockers=blockers
    )


def round_readiness(
    round_: RoundWorkflow,
    questions: Mapping[str, QuestionWorkflow],
    approvals: Iterable[ApprovalRecord],
) -> RoundReadinessReport:
    approvals = tuple(approvals)
    blockers = []
    reports = []
    if round_.triage_version is None or round_.state in {
        R.CREATED,
        R.TRIAGE_IN_PROGRESS,
    }:
        blockers.append(ReadinessBlocker(code=B.TRIAGE_INCOMPLETE))
    for qid in round_.required_question_ids:
        q = questions.get(qid)
        if q is None or q.round_number != round_.round_number or q.question_id != qid:
            blocker = ReadinessBlocker(
                code=B.MISSING_REQUIRED_QUESTION, question_id=qid
            )
            blockers.append(blocker)
            reports.append(
                QuestionReadinessReport(
                    question_id=qid, ready=False, blockers=(blocker,)
                )
            )
        else:
            report = question_readiness(q, approvals)
            reports.append(report)
            if not report.ready:
                blockers.append(
                    ReadinessBlocker(code=B.QUESTION_NOT_READY, question_id=qid)
                )
    return RoundReadinessReport(
        round_number=round_.round_number,
        ready=not blockers,
        blockers=tuple(blockers),
        per_question=tuple(reports),
    )
