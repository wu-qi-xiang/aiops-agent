import asyncio
import inspect
from dataclasses import dataclass
from typing import Any, Callable


class RateLimitExceeded(RuntimeError):
    """Raised when a read-only tool exceeds its configured call budget."""


@dataclass(frozen=True)
class ToolResult:
    output: str
    truncated: bool


async def call_readonly_tool(
    operation: Callable[[], Any],
    *,
    name: str = "default",
    max_bytes: int = 4096,
    timeout: float = 10.0,
    limits: dict[str, int] | None = None,
) -> ToolResult:
    if max_bytes < 1:
        raise ValueError("max_bytes must be positive")
    if limits is not None:
        remaining = limits.get(name, 0)
        if remaining <= 0:
            raise RateLimitExceeded(f"tool rate limit exceeded: {name}")
        limits[name] = remaining - 1

    async def invoke() -> Any:
        value = operation()
        return await value if inspect.isawaitable(value) else value

    output = str(await asyncio.wait_for(invoke(), timeout=timeout))
    encoded = output.encode("utf-8")
    if len(encoded) <= max_bytes:
        return ToolResult(output=output, truncated=False)
    hint = "... [已截断，可用更精确参数重查]"
    clipped = encoded[: max(0, max_bytes - len(hint.encode()))].decode("utf-8", errors="ignore")
    return ToolResult(
        output=(clipped + hint).encode("utf-8")[:max_bytes].decode("utf-8", errors="ignore"),
        truncated=True,
    )
