"""最小冒烟测试：不依赖外部 LLM，验证 ReAct 主链路。

覆盖：@tool 定义 → LLM 发起 tool_call → 工具执行 → 结果回填 → 最终回答。
"""

import asyncio

from agent_core import ChatResult, Engine, LLMProvider, Rule, ToolCall, tool


class FakeLLM(LLMProvider):
    """第一轮返回工具调用，第二轮返回最终回答。"""

    def __init__(self) -> None:
        self.calls = 0

    async def chat(self, messages, tools=None) -> ChatResult:
        self.calls += 1
        if self.calls == 1:
            return ChatResult(
                content="",
                tool_calls=[ToolCall(id="c1", name="add", arguments={"a": 2, "b": 3})],
                usage={"prompt_tokens": 10, "completion_tokens": 5},
            )
        return ChatResult(content="结果是 5", usage={"prompt_tokens": 20, "completion_tokens": 6})


@tool()
def add(a: int, b: int) -> str:
    """两数相加"""
    return str(a + b)


async def main() -> None:
    engine = Engine(llm=FakeLLM(), rule=Rule(name="smoke"), tools=[add()], max_steps=5)
    events = [event async for event in engine.run("2 + 3 = ?")]
    types = [event.type.value for event in events]

    assert "tool_call" in types, types
    assert "tool_result" in types, types
    assert "result" in types, types
    assert "done" in types, types

    result = next(event.content for event in events if event.type.value == "result")
    assert result == "结果是 5", result

    print("smoke ok:", types)


if __name__ == "__main__":
    asyncio.run(main())
