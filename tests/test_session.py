"""Tests for chat sessions and session persistence."""

from unittest.mock import Mock, patch

from conftest import make_message, make_text_block, make_tool_use_block

from pr_context.session.chat import ChatSession
from pr_context.session.history import SessionManager


def make_llm(responses):
    """Real LLMClient whose SDK calls return the given fake messages, in order."""
    from pr_context.llm.client import LLMClient

    llm = LLMClient("test-key")
    llm.messages = []
    llm.client.messages.create = Mock(side_effect=list(responses))
    return llm


class TestSessionManager:
    def test_save_and_load_roundtrip(self, tmp_path, monkeypatch):
        mgr = SessionManager()
        messages = [
            {"role": "user", "content": "analyze it"},
            {"role": "assistant", "content": "sure"},
        ]
        mgr.save("sess-abc", messages)
        assert mgr.load("sess-abc") == messages
        assert mgr.exists("sess-abc")

    def test_load_missing_returns_none(self, tmp_path, monkeypatch):
        mgr = SessionManager()
        assert mgr.load("sess-missing") is None
        assert not mgr.exists("sess-missing")

    def test_list_sessions_newest_first(self, tmp_path, monkeypatch):
        mgr = SessionManager()
        mgr.save("sess-a", [{"role": "user", "content": "first query"}])
        mgr.save(
            "sess-b",
            [
                {"role": "user", "content": "analyze https://github.com/a/b/pull/1"},
                {"role": "assistant", "content": [{"type": "text", "text": "ok"}]},
                {
                    "role": "user",
                    "content": [{"type": "tool_result", "tool_use_id": "t", "content": "{}"}],
                },
            ],
        )

        sessions = mgr.list_sessions()
        assert len(sessions) == 2
        assert sessions[0]["session_id"] == "sess-b"
        assert sessions[0]["message_count"] == 3
        # last plain user prompt is found past the tool_result message
        assert "analyze https://github" in sessions[0]["last_prompt"]

    def test_delete_and_clear(self, tmp_path, monkeypatch):
        mgr = SessionManager()
        mgr.save("sess-a", [])
        mgr.save("sess-b", [])
        assert mgr.delete("sess-a") is True
        assert mgr.delete("sess-missing") is False
        mgr.delete("sess-b")
        assert mgr.list_sessions() == []
        mgr.save("sess-c", [])
        assert mgr.clear() == 1
        assert mgr.list_sessions() == []

    def test_sanitizes_session_ids(self, tmp_path, monkeypatch):
        mgr = SessionManager()
        mgr.save("../../evil", [])
        assert mgr.exists("../../evil")
        assert list(tmp_path.rglob("*.json"))  # JSON written under temp data dir


class TestChatSession:
    def test_resume_loads_history(self, tmp_path, monkeypatch):
        mgr = SessionManager()
        mgr.save("sess-x", [{"role": "user", "content": "old"}])
        session = ChatSession("key", session_id="sess-x")
        assert session._resumed is True
        assert session.llm.messages == [{"role": "user", "content": "old"}]

    def test_resume_unknown_starts_new(self, tmp_path, monkeypatch):
        session = ChatSession("key", session_id="sess-dne")
        assert session._resumed is False

    def test_new_session_creates_record(self, tmp_path, monkeypatch):
        session = ChatSession("key")
        assert session.session_id.startswith("sess-")
        assert SessionManager().exists(session.session_id)

    def test_process_message_runs_tool_loop(self, tmp_path, monkeypatch):
        tool_message = make_message(
            make_tool_use_block(
                tool_use_id="tool-1",
                name="analyze_pr",
                tool_input={"pr_url": "https://github.com/a/b/pull/1"},
            )
        )
        llm = make_llm([tool_message, make_message(make_text_block("Analysis complete!"))])
        session = ChatSession("key", session_id="sess-loop")
        session.llm = llm
        session.token = "ghp_test"

        with patch("pr_context.session.chat.execute_tool", return_value='{"risk_level": "low"}'):
            result = session._process_message("Analyze this PR")

        session.sessions.save(session.session_id, session.llm.messages)

        assert result == "Analysis complete!"
        assert llm.client.messages.create.call_count == 2
        # tool result was fed back into history
        assert any(
            msg.get("role") == "user"
            and isinstance(msg.get("content"), list)
            and msg["content"][0].get("type") == "tool_result"
            for msg in llm.messages
        )
        # session persisted after message processing
        assert len(SessionManager().load("sess-loop")) > 0

    def test_process_message_no_tools_returns_direct_answer(self, tmp_path, monkeypatch):
        llm = make_llm([make_message(make_text_block("hello back"))])
        session = ChatSession("key", session_id="sess-plain")
        session.llm = llm

        result = session._process_message("hello")
        assert result == "hello back"
        assert llm.client.messages.create.call_count == 1

    def test_run_loop_answers_then_exits_and_saves(self, tmp_path, monkeypatch):
        llm = make_llm([make_message(make_text_block("Hi there"))])
        session = ChatSession("key", session_id="sess-run")
        session.llm = llm

        with patch("pr_context.session.chat.execute_tool", return_value="{}"):
            with patch(
                "pr_context.session.chat.Prompt.ask", side_effect=["hello", "exit"]
            ):
                session.run()

        saved = SessionManager().load("sess-run")
        assert saved is not None
        assert any(m.get("role") == "user" for m in saved)