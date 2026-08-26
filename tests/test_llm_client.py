"""Tests for the LLM client wrapper."""

from unittest.mock import patch

import pytest
from conftest import make_message, make_text_block, make_text_blocks, make_tool_use_block

from pr_context.llm.client import LLMClient


@pytest.fixture
def anthropic_mock():
    """Patch anthropic.Anthropic and return the messages.create mock."""
    with patch("pr_context.llm.client.anthropic.Anthropic") as cls:
        instance = cls.return_value
        yield instance.messages.create


def make_client(create_mock):
    llm = LLMClient(api_key="test-key")
    llm.client.messages.create = create_mock
    return llm


class TestHistoryManagement:
    def test_add_user_message(self):
        llm = LLMClient("k")
        llm.add_user_message("hello")
        assert llm.messages == [{"role": "user", "content": "hello"}]

    def test_add_tool_result(self):
        llm = LLMClient("k")
        llm.add_tool_result("tool_123", '{"done": true}')
        assert llm.messages[-1]["role"] == "user"
        block = llm.messages[-1]["content"][0]
        assert block["type"] == "tool_result"
        assert block["tool_use_id"] == "tool_123"

    def test_append_assistant_stores_json_safe_blocks(self):
        llm = LLMClient("k")
        response = make_message(make_text_block("hi"))
        llm.append_assistant(response)
        assert llm.messages[-1]["role"] == "assistant"
        assert llm.messages[-1]["content"][0] == {"type": "text", "text": "hi"}

    def test_append_assistant_tool_use_blocks(self):
        llm = LLMClient("k")
        response = make_message(
            make_tool_use_block(
                tool_use_id="t1", name="analyze_pr", tool_input={"pr_url": "u"}
            )
        )
        llm.append_assistant(response)
        assert llm.messages[-1]["content"][0] == {
            "type": "tool_use", "id": "t1", "name": "analyze_pr", "input": {"pr_url": "u"},
        }

    def test_load_history_and_reset(self):
        llm = LLMClient("k")
        llm.add_user_message("a")
        llm.load_history([{"role": "user", "content": "resumed"}])
        assert llm.messages == [{"role": "user", "content": "resumed"}]
        llm.reset()
        assert llm.messages == []
        llm.add_user_message("a")
        assert len(llm.messages) == 1


class TestCreateMessage:
    def test_passes_system_and_model(self, anthropic_mock):
        llm = make_client(anthropic_mock)
        llm.add_user_message("hello")
        response = make_message(make_text_block("world"))
        anthropic_mock.return_value = response

        llm.create_message()

        kwargs = anthropic_mock.call_args.kwargs
        assert kwargs["model"] == llm.model
        assert "system" in kwargs
        assert kwargs["messages"] == llm.messages
        assert "tools" not in kwargs

    def test_includes_tools_when_provided(self, anthropic_mock):
        llm = make_client(anthropic_mock)
        llm.add_user_message("hello")
        response = make_message(make_text_block("world"))
        anthropic_mock.return_value = response

        llm.create_message(tools=[{"name": "x", "input_schema": {"type": "object"}}])

        tools = anthropic_mock.call_args.kwargs["tools"]
        assert tools[0]["name"] == "x"


class TestSendAndChat:
    def test_send_appends_user_and_assistant(self, anthropic_mock):
        llm = make_client(anthropic_mock)
        anthropic_mock.return_value = make_message(make_text_block("answer"))

        response = llm.send("question")

        assert llm.messages[0] == {"role": "user", "content": "question"}
        assert llm.messages[-1]["role"] == "assistant"
        assert anthropic_mock.call_count == 1
        assert response.content[0].text == "answer"

    def test_chat_returns_text(self, anthropic_mock):
        llm = make_client(anthropic_mock)
        anthropic_mock.return_value = make_message(*make_text_blocks(["line one", "line two"]))

        text = llm.chat("hello")

        assert text == "line one\nline two"


class TestResponseHelpers:
    def test_extract_text_skips_non_text(self):
        llm = LLMClient("k")
        message = make_message(
            make_tool_use_block(tool_use_id="1", name="analyze_pr", tool_input={"pr_url": "x"}),
            make_text_block("summary"),
        )
        assert llm.extract_text(message) == "summary"

    def test_extract_tool_calls(self):
        llm = LLMClient("k")
        message = make_message(
            make_tool_use_block(
                tool_use_id="t1", name="analyze_pr", tool_input={"pr_url": "u"}
            ),
            make_tool_use_block(
                tool_use_id="t2", name="get_code_quality", tool_input={"pr_url": "u"}
            ),
            make_text_block("thinking"),
        )
        calls = llm.extract_tool_calls(message)
        assert [c["name"] for c in calls] == ["analyze_pr", "get_code_quality"]
        assert calls[0]["id"] == "t1"
        assert calls[0]["input"] == {"pr_url": "u"}

    def test_has_tool_calls(self):
        llm = LLMClient("k")
        assert llm.has_tool_calls(
            make_message(make_tool_use_block(tool_use_id="1", name="x", tool_input={}))
        )
        assert not llm.has_tool_calls(make_message(make_text_block("hello")))

    def test_extract_tool_calls_from_stored_dict_blocks(self):
        llm = LLMClient("k")
        stored = make_message(
            {"type": "text", "text": "placeholder"},
            {"type": "tool_use", "id": "t9", "name": "get_historical", "input": {"pr_url": "u"}},
        )
        calls = llm.extract_tool_calls(stored)
        assert calls == [{"id": "t9", "name": "get_historical", "input": {"pr_url": "u"}}]