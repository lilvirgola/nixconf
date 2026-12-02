"""Unit tests for ninit."""

import json

import pytest
from ninit.scaffold import ensure_gitignore, remove_stray_meta
from ninit.templates import (
    build_alias_map,
    find_nixconf_dir,
    group_by_category,
    load_templates,
    parse_flake_nix,
)


def test_parse_flake_nix(tmp_path):
    flake = tmp_path / "flake.nix"
    flake.write_text(
        '# Aliases: py, python\n# Run: uv run main.py\n{\n  description = "Python workspace";\n}\n',
        encoding="utf-8",
    )
    desc, aliases, run_cmd = parse_flake_nix(str(flake))
    assert desc == "Python workspace"
    assert aliases == ["py", "python"]
    assert run_cmd == "uv run main.py"


def test_load_templates_and_fallbacks(tmp_path):
    troot = tmp_path / "templates"
    troot.mkdir()
    (troot / ".hidden").mkdir()

    go_dir = troot / "go"
    go_dir.mkdir()
    (go_dir / "template.json").write_text(
        json.dumps({
            "name": "go",
            "aliases": ["golang"],
            "description": "Go project",
            "category": "Systems & General Purpose",
            "run": "go run .",
        }),
        encoding="utf-8",
    )

    bad_dir = troot / "broken"
    bad_dir.mkdir()
    (bad_dir / "template.json").write_text("{not valid json", encoding="utf-8")

    raw_dir = troot / "custom"
    raw_dir.mkdir()
    (raw_dir / "flake.nix").write_text(
        '# Aliases: cstm\n{ description = "Custom flake"; }\n',
        encoding="utf-8",
    )

    templates = load_templates(str(tmp_path))
    names = [t["name"] for t in templates]
    assert names == ["broken", "custom", "go"]

    alias_map = build_alias_map(templates)
    assert alias_map["golang"]["name"] == "go"
    assert alias_map["CSTM".lower()]["name"] == "custom"

    grouped = dict(group_by_category(templates))
    assert "Systems & General Purpose" in grouped
    assert "Other" in grouped


def test_ensure_gitignore_and_stray_meta(tmp_path):
    ensure_gitignore(str(tmp_path))
    gi = tmp_path / ".gitignore"
    assert ".direnv/" in gi.read_text(encoding="utf-8")

    # Appending when missing, and idempotent when present
    gi.write_text("*.log\n", encoding="utf-8")
    ensure_gitignore(str(tmp_path))
    assert ".direnv/" in gi.read_text(encoding="utf-8")
    before = gi.read_text(encoding="utf-8")
    ensure_gitignore(str(tmp_path))
    assert gi.read_text(encoding="utf-8") == before

    meta = tmp_path / "template.json"
    meta.write_text("{}\n", encoding="utf-8")
    remove_stray_meta(str(tmp_path))
    assert not meta.exists()


def test_find_nixconf_dir_env_override(tmp_path, monkeypatch):
    (tmp_path / "templates").mkdir()
    monkeypatch.setenv("NIXCONF_DIR", str(tmp_path))
    assert find_nixconf_dir() == str(tmp_path)

    monkeypatch.setenv("NIXCONF_DIR", str(tmp_path / "missing"))
    monkeypatch.setattr("os.path.expanduser", lambda _: str(tmp_path / "missing"))
    monkeypatch.setattr("os.path.isdir", lambda _: False)
    with pytest.raises(SystemExit):
        find_nixconf_dir()
