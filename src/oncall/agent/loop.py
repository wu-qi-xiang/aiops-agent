from collections.abc import Mapping, Sequence

from oncall.schemas.reports import Evidence, InvestigationReport


def fallback_report(
    raw_evidence: Sequence[Mapping[str, str]], *, error: str
) -> InvestigationReport:
    evidence = [Evidence(claim=item["claim"], source=item["source"]) for item in raw_evidence]
    return InvestigationReport(
        summary="调查未完成，已返回已收集证据",
        evidence=evidence,
        root_cause_hypotheses=[],
        recommended_actions=[],
        unknowns=[error],
    )
