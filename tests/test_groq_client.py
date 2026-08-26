"""Tests for the Groq client, OpenAI tool conversion, and the provider factory."""

import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from pr_context.llm import GROQ_DEFAULT_MODEL, LLMClient, build_client
from pr_context.llm.groq_client import GroqClient
from pr_context.llm.tools import TOOLS, to_openai_tools


def make_function_call(tc_id: str, name: str, arguments: dict) -> SimpleNamespace:
    return SimpleNamespace(
        id=tc_id,
        type="function",
        function=SimpleNamespace(name=name, arguments=json.dumps(arguments)),
    )


def make_choice(*, content=None, tool_calls=None) -> SimpleNamespace:
    return SimpleNamespace(
        message=SimpleNamespace(content=content, tool_calls=tool_calls),
        finish_reason="tool_calls" if tool_calls else "stop",
    )


def make_response(*choices) -> SimpleNamespace:
    return SimpleNamespace(choices=list(choices))


@pytest.fixture
def groq_mock():
    with patch("pr_context.llm.groq_client.Groq") as cls:
        instance = cls.return_value
        yield instance.chat.completions.create


class TestGroqClientHistory:
    def test_add_user_message(self):
        client = GroqClient("k")
        client.add_user_message("hello")
        assert client.messages == [{"role": "user", "content": "hello"}]

    def test_add_tool_result(self):
        client = GroqClient("k")
        client.add_tool_result("call_1", '{"done": true}')
        assert client.messages[-1] == {
            "role": "tool",
            "tool_call_id": "call_1",
            "content": '{"done": true}',
        }

    def test_append_assistant_text(self):
        client = GroqClient("k")
        client.append_assistant(make_response(make_choice(content="answer")))
        assert client.messages[-1] == {"role": "assistant", "content": "answer"}

    def test_append_assistant_tool_calls(self):
        client = GroqClient("k")
        choice = make_choice(
            tool_calls=[make_function_call("c1", "analyze_pr", {"pr_url": "u"})]
        )
        client.append_assistant(make_response(choice))
        assert client.messages[-1]["role"] == "assistant"
        assert client.messages[-1]["tool_calls"][0] == {
            "id": "c1",
            "type": "function",
            "function": {"name": "analyze_pr", "arguments": '{"pr_url": "u"}'},
        }
        # content is omitted when the model only emits tool calls
        assert "content" not in client.messages[-1]


class TestGroqClientApi:
    def test_create_message_passes_system_and_tools(self, groq_mock):
        client = GroqClient("k")
        client.add_user_message("analyze x")
        client.create_message([{"name": "x", "input_schema": {"type": "object"}}])

        kwargs = groq_mock.call_args.kwargs
        assert kwargs["model"] == GROQ_DEFAULT_MODEL
        assert kwargs["messages"][0]["role"] == "system"
        assert kwargs["messages"][-1] == {"role": "user", "content": "analyze x"}
        assert kwargs["tools"][0]["type"] == "function"
        assert kwargs["tools"][0]["function"]["name"] == "x"

    def test_create_message_omits_tools_when_none(self, groq_mock):
        client = GroqClient("k")
        client.create_message()
        assert "tools" not in groq_mock.call_args.kwargs

    def test_send_and_chat(self, groq_mock):
        client = GroqClient("k")
        groq_mock.return_value = make_response(make_choice(content="hi"))
        assert client.chat("hello") == "hi"
        assert groq_mock.call_count == 1


class TestGroqClientResponseHelpers:
    def test_extract_text_defaults_to_empty(self):
        client = GroqClient("k")
        assert client.extract_text(make_response(make_choice(content=None))) == ""

    def test_extract_tool_calls(self):
        client = GroqClient("k")
        choice = make_choice(
            content="I'll analyze that",
            tool_calls=[
                make_function_call("c1", "analyze_pr", {"pr_url": "https://github.com/a/b/pull/1"}),
                make_function_call("c2", "get_code_quality", {"pr_url": "u"}),
            ],
        )
        calls = client.extract_tool_calls(make_response(choice))
        assert [c["name"] for c in calls] == ["analyze_pr", "get_code_quality"]
        assert calls[0]["id"] == "c1"
        assert calls[0]["input"] == {"pr_url": "https://github.com/a/b/pull/1"}

    def test_extract_tool_calls_handles_bad_json(self):
        client = GroqClient("k")
        choice = make_choice(
            tool_calls=[
                SimpleNamespace(
                    id="c1",
                    type="function",
                    function=SimpleNamespace(name="x", arguments="not json"),
                )
            ]
        )
        assert client.extract_tool_calls(make_response(choice)) == [
            {"id": "c1", "name": "x", "input": {}}
        ]

    def test_has_tool_calls(self):
        client = GroqClient("k")
        assert client.has_tool_calls(
            make_response(make_choice(tool_calls=[make_function_call("c", "x", {})]))
        )
        assert not client.has_tool_calls(make_response(make_choice(content="done")))


class TestToolConversion:
    def test_to_openai_tools_maps_schema(self):
        openai_tools = to_openai_tools()
        assert len(openai_tools) == len(TOOLS)
        first = openai_tools[0]
        assert first["type"] == "function"
        assert first["function"]["name"] == TOOLS[0]["name"]
        assert first["function"]["parameters"] == TOOLS[0]["input_schema"]

    def test_to_openai_tools_custom_list(self):
        tools = [{"name": "a", "description": "d", "input_schema": {"type": "object"}}]
        assert to_openai_tools(tools) == [
            {
                "type": "function",
                "function": {"name": "a", "description": "d", "parameters": {"type": "object"}},
            }
        ]


class TestBuildClient:
    def test_anthropic_default(self):
        client = build_client("anthropic", api_key="k")
        assert isinstance(client, LLMClient)

    def test_groq(self):
        client = build_client("groq", api_key="k")
        assert isinstance(client, GroqClient)
        assert client.model == GROQ_DEFAULT_MODEL

    def test_case_insensitive_and_model_override(self):
        assert isinstance(build_client("GROQ", "k", model="my-model"), GroqClient)
        assert build_client("groq", "k", model="my-model").model == "my-model"

    def test_unknown_provider(self):
        with pytest.raises(ValueError, match="Unknown provider"):
            build_client("openai", "k")


class TestAgenticLoopWithGroq:
    def test_tool_result_fed_back_in_openai_format(self):
        from pr_context.session.chat import ChatSession

        first = make_response(
            make_choice(
                tool_calls=[
                    make_function_call(
                        "call_abc", "analyze_pr", {"pr_url": "https://github.com/a/b/pull/1"}
                    )
                ]
            )
        )
        second = make_response(make_choice(content="Analysis complete!"))

        client = GroqClient("k")
        client.client.chat.completions.create = Mock(side_effect=[first, second])

        session = ChatSession("k", session_id="sess-groq", provider="groq")
        session.llm = client
        session.token = "ghp_test"

        with patch("pr_context.session.chat.execute_tool", return_value='{"risk_level": "low"}'):
            result = session._process_message("Analyze this PR")

        assert result == "Analysis complete!"
        assert client.client.chat.completions.create.call_count == 2
        assert any(
            m.get("role") == "tool" and m.get("tool_call_id") == "call_abc"
            for m in client.messages
        )