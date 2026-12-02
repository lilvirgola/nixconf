"""Unit tests for kssh."""

import os

from kssh.config import (
    KittyPaths,
    is_configured,
    load_templates,
    parse_configured_hosts,
    parse_description,
    remove_profile,
    save_profile,
)
from kssh.ssh import parse_target


def _tmp_paths(tmp_path) -> KittyPaths:
    kitty_dir = tmp_path / "kitty"
    return KittyPaths(
        kitty_dir=str(kitty_dir),
        hosts_conf=str(kitty_dir / "ssh_hosts.conf"),
        templates_dir=str(kitty_dir / "templates"),
    )


def test_parse_target():
    assert parse_target(["cluster"]) == "cluster"
    assert parse_target(["-p", "2222", "root@flint", "ls", "-la"]) == "root@flint"
    assert parse_target(["-p2222", "-i", "/tmp/key", "-v", "devbox"]) == "devbox"
    assert parse_target(["-v", "-N"]) is None


def test_templates_and_descriptions(tmp_path):
    paths = _tmp_paths(tmp_path)
    # Empty templates dir falls back to built-in defaults
    defaults = load_templates(paths)
    assert [t["name"] for t in defaults] == ["server", "embedded", "dev-box", "minimal"]

    # Custom templates override defaults and preserve preferred order
    os.makedirs(paths.templates_dir, exist_ok=True)
    srv = tmp_path / "kitty" / "templates" / "server.conf"
    srv.write_text("# Description: Custom server\n", encoding="utf-8")
    extra = tmp_path / "kitty" / "templates" / "alpha.conf"
    extra.write_text("# description: Alpha box\n", encoding="utf-8")

    assert parse_description(str(srv)) == "Custom server"
    loaded = load_templates(paths)
    assert [t["name"] for t in loaded] == ["server", "alpha"]
    assert loaded[1]["desc"] == "Alpha box"


def test_save_match_and_remove_profiles(tmp_path):
    paths = _tmp_paths(tmp_path)
    save_profile("server", "flint", "192.168.1.1", paths)
    save_profile("embedded", "switch", None, paths)

    hosts = parse_configured_hosts(paths)
    assert len(hosts) == 2
    assert hosts[0]["profile"] == "server"
    assert hosts[0]["include"] == "templates/server.conf"

    assert is_configured(["flint"], paths) is True
    assert is_configured(["root@flint"], paths) is True
    assert is_configured(["192.168.1.1"], paths) is True
    assert is_configured(["unknown-host"], paths) is False

    assert remove_profile("flint", paths) is True
    assert remove_profile("nonexistent", paths) is False
    remaining = parse_configured_hosts(paths)
    assert [h["profile"] for h in remaining] == ["embedded"]
