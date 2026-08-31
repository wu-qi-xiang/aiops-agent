from oncall.agent.loop import fallback_report


def test_fallback_report_preserves_evidence_when_model_unavailable():
    report = fallback_report(
        [{"claim": "pod was OOMKilled", "source": "kubectl: get pod demo"}],
        error="LLM timeout",
    )

    assert report.summary == "调查未完成，已返回已收集证据"
    assert report.evidence[0].source == "kubectl: get pod demo"
    assert "LLM timeout" in report.unknowns
