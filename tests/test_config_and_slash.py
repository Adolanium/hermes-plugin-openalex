"""Credential resolution and the /openalex command's output per surface."""

from __future__ import annotations

import sys
import types

import pytest
from hermes_plugins.openalex import config as config_mod
from hermes_plugins.openalex import slash


def test_key_is_read_through_the_profile_secret_scope(isolated_config, monkeypatch):
    scope = types.ModuleType("agent.secret_scope")
    scope.get_secret = lambda name, default=None: {"OPENALEX_API_KEY": "scoped"}.get(name, default)
    monkeypatch.setitem(sys.modules, "agent", types.ModuleType("agent"))
    monkeypatch.setitem(sys.modules, "agent.secret_scope", scope)
    monkeypatch.setenv("OPENALEX_API_KEY", "process-env")
    assert config_mod.load(refresh=True).api_key == "scoped"


def test_cached_config_never_carries_a_key_across_profiles(isolated_config, monkeypatch):
    monkeypatch.setenv("OPENALEX_API_KEY", "profile-a")
    assert config_mod.load().api_key == "profile-a"
    monkeypatch.setenv("OPENALEX_API_KEY", "profile-b")
    assert config_mod.load().api_key == "profile-b"


def test_config_key_is_the_fallback(isolated_config):
    isolated_config["api_key"] = "from-config"
    assert config_mod.load(refresh=True).api_key == "from-config"


@pytest.mark.parametrize("platform", ["", "telegram", "discord"])
def test_usage_keeps_markdown_for_surfaces_that_render_it(platform):
    text = slash.handle_slash("", platform=platform)
    assert text.startswith("**/openalex**")
    assert "```" in text


@pytest.mark.parametrize("platform", ["local", "cli", "desktop"])
def test_verbatim_surfaces_get_plain_text(platform):
    text = slash.handle_slash("", platform=platform)
    assert text.startswith("/openalex: scholarly lookup\n\n/openalex W2741809807")
    assert "**" not in text
    assert "```" not in text


def test_plain_strips_inline_italic_hints():
    raw = "  W2741809807  The state of OA  _Heather Piwowar, et al._"
    assert slash._plain(raw) == "  W2741809807  The state of OA  Heather Piwowar, et al."


def test_plain_leaves_snake_case_alone():
    raw = "  spent_usd: 0.0\n**RETRACTED** for `bengio`"
    assert slash._plain(raw) == "  spent_usd: 0.0\nRETRACTED for bengio"


def test_work_lists_an_open_access_link_once_and_marks_a_clipped_abstract():
    record = {
        "title": "The state of OA",
        "doi": "10.7717/peerj.4375",
        "oa_url": "https://doi.org/10.7717/peerj.4375",
        "abstract": "x" * 401,
    }
    text = slash._fmt_work(record)
    assert text.count("https://doi.org/10.7717/peerj.4375") == 1
    assert text.endswith("x…_")
    record["oa_url"] = "https://peerj.com/articles/4375.pdf"
    record["abstract"] = "short"
    text = slash._fmt_work(record)
    assert "https://peerj.com/articles/4375.pdf" in text
    assert text.endswith("_short_")


def test_plain_strips_italics_that_contain_underscores():
    raw = "Title\n\n_Water (H_2O) splits on the cathode._"
    assert slash._plain(raw) == "Title\n\nWater (H_2O) splits on the cathode."
