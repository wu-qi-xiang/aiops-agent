import asyncio

import pytest

from oncall.security import RateLimitExceeded, call_readonly_tool


def test_tool_result_is_truncated_with_explicit_hint():
    result = asyncio.run(call_readonly_tool(lambda: "x" * 200, max_bytes=64))

    assert result.truncated is True
    assert "已截断" in result.output
    assert len(result.output.encode()) <= 64


def test_tool_rate_limit_rejects_second_call():
    async def run():
        limiter = {"demo": 1}
        await call_readonly_tool(lambda: "ok", name="demo", limits=limiter)
        with pytest.raises(RateLimitExceeded):
            await call_readonly_tool(lambda: "ok", name="demo", limits=limiter)

    asyncio.run(run())
