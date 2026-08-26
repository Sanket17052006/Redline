"""Shared fixtures and helpers for the test suite."""

from types import SimpleNamespace

import pytest

SAMPLE_FILES = [
    {
        "filename": "src/example.py",
        "status": "modified",
        "additions": 20,
        "deletions": 2,
        "patch": (
            "@@ -10,15 +10,30 @@\n"
            "+import os\n"
            "+import json from 'json'\n"
            "+from './local_helper' import helper\n"
            "+from external_pkg import thing\n"
            "+def long_function_name_here(argument_one, argument_two) {\n"
            "+  if (a == b) {\n"
            "+    console.log(argument_one)\n"
            "+  }\n"
            "+  while (x < 10) {\n"
            "+    x += 1\n"
            "+  }\n"
            "+  var value = null\n"
            "+  return value.toString()\n"
            "+}\n"
        ),
    },
    {
        "filename": "src/example2.py",
        "status": "added",
        "additions": 5,
        "deletions": 0,
        "patch": (
            "@@ -1,5 +1,5 @@\n"
            "+eval(some_input)\n"
            "+x = y\n"
            "+helper.call()\n"
        ),
    },
]

SAMPLE_PATCH = (
    "@@ -1,3 +1,8 @@\n"
    "+import os from 'os'\n"
    "+from './local' import thing\n"
    "+external_lib_helper.do_work()\n"
    "+def another(s) {\n"
    "+  return s\n"
    "+}\n"
)


def make_text_block(text: str) -> SimpleNamespace:
    """Build a fake Anthropic text content block."""
    return SimpleNamespace(type="text", text=text)


def make_text_blocks(texts: list[str]) -> list[SimpleNamespace]:
    """Build a list of fake text content blocks."""
    return [make_text_block(t) for t in texts]


def make_tool_use_block(*, tool_use_id: str, name: str, tool_input: dict) -> SimpleNamespace:
    """Build a fake Anthropic tool-use content block."""
    return SimpleNamespace(
        type="tool_use", id=tool_use_id, name=name, input=tool_input
    )


def make_message(*blocks: SimpleNamespace) -> SimpleNamespace:
    """Build a fake Anthropic Message whose content is the given blocks."""
    return SimpleNamespace(content=list(blocks))


@pytest.fixture
def sample_files():
    return [dict(f) for f in SAMPLE_FILES]


@pytest.fixture
def sample_patch():
    return SAMPLE_PATCH


@pytest.fixture
def sample_results():
    """A representative analysis result dict used across tests."""
    return {
        "pr_url": "https://github.com/acme/demo/pull/42",
        "pr_title": "Fix memory leak in useEffect cleanup",
        "pr_author": "sanket",
        "risk_level": "medium",
        "risk_score": 42,
        "quality_score": 70,
        "code_quality": {
            "complexity": 6,
            "code_smells": 3,
            "potential_bugs": 2,
            "issues": ["src/a.py: Loose equality used"],
            "score": 70,
        },
        "blast_radius": {
            "affected_files": 4,
            "direct_dependencies": 3,
            "transitive_dependencies": 12,
            "packages": ["requests", "flask"],
        },
        "historical": {
            "change_frequency": 3,
            "last_changed": "2 days ago",
            "past_bugs": 1,
            "main_contributors": ["sanket"],
        },
        "recommendations": [
            "Review potential bugs identified in the analysis",
        ],
        "files_analyzed": 2,
        "analysis_time": 1.5,
    }


@pytest.fixture(autouse=True)
def isolated_data_dirs(tmp_path, monkeypatch):
    """Point platformdirs-managed data/config dirs at a temp directory."""
    monkeypatch.setattr("platformdirs.user_data_dir", lambda *a, **k: str(tmp_path / "data"))
    monkeypatch.setattr("platformdirs.user_config_dir", lambda *a, **k: str(tmp_path / "config"))
    return tmp_path