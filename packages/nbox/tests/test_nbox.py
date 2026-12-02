"""Unit tests for nbox."""

import os
from pathlib import Path

import pytest
from nbox.ci import render_ci_yaml
from nbox.compose import render_compose_yaml
from nbox.container import init_containerfile, render_containerfile
from nbox.flake import detect_stack, sanitize_name
from nbox.sandbox import build_bwrap_args
from nbox.vm import init_vm_module, parse_port_forwards


def test_sanitize_name():
    assert sanitize_name("My App_01!") == "my-app_01"
    assert sanitize_name("---") == "nbox-app"


def test_detect_stack_variants(tmp_path):
    go_dir = tmp_path / "go-svc"
    go_dir.mkdir()
    (go_dir / "go.mod").write_text("module example.com/svc\n")
    assert detect_stack(str(go_dir)).kind == "go"

    rust_dir = tmp_path / "rust-app"
    rust_dir.mkdir()
    (rust_dir / "Cargo.toml").write_text("[package]\nname = 'app'\n")
    assert detect_stack(str(rust_dir)).kind == "rust"

    py_dir = tmp_path / "py-api"
    py_dir.mkdir()
    (py_dir / "pyproject.toml").write_text("[project]\nname = 'api'\n")
    assert detect_stack(str(py_dir)).kind == "python-uv"

    generic_dir = tmp_path / "plain"
    generic_dir.mkdir()
    assert detect_stack(str(generic_dir)).kind == "nix"


def test_containerfile_generation_and_force_guard(tmp_path):
    (tmp_path / "go.mod").write_text("module example.com/demo\n")
    cf, ign = init_containerfile(str(tmp_path))
    assert os.path.basename(cf) == "Containerfile"
    assert os.path.exists(cf)
    assert os.path.exists(ign)
    assert "FROM golang:" in Path(cf).read_text(encoding="utf-8")

    with pytest.raises(SystemExit):
        init_containerfile(str(tmp_path), force=False)

    df, _ = init_containerfile(str(tmp_path), use_dockerfile=True, force=True)
    assert os.path.basename(df) == "Dockerfile"
    assert "gcr.io/distroless" in render_containerfile(detect_stack(str(tmp_path)))
    assert "gcr.io/distroless" in Path(df).read_text(encoding="utf-8")


def test_compose_yaml_services():
    yaml_text = render_compose_yaml("demo", 8080, ["postgres", "redis", "nats"])
    assert "demo:" in yaml_text
    assert "postgres:17-alpine" in yaml_text
    assert "redis:7-alpine" in yaml_text
    assert "nats:2.11-alpine" in yaml_text
    assert "condition: service_healthy" in yaml_text
    assert "postgres_data:" in yaml_text


def test_ci_yaml_hardening():
    base = render_ci_yaml(with_container=False)
    assert "permissions: {}" in base
    assert "persist-credentials: false" in base
    assert "nix flake check" in base
    assert "container:" not in base

    with_c = render_ci_yaml(with_container=True)
    assert "container:" in with_c


def test_vm_init_and_port_parsing(tmp_path):
    (tmp_path / "flake.nix").write_text("{}\n")
    vm_path = init_vm_module(str(tmp_path))
    assert os.path.exists(vm_path)
    assert "qemu-vm.nix" in Path(vm_path).read_text(encoding="utf-8")

    parsed = parse_port_forwards(["8080:80", "5432:5432"])
    assert parsed == [
        {"from": "host", "host": {"port": 8080}, "guest": {"port": 80}},
        {"from": "host", "host": {"port": 5432}, "guest": {"port": 5432}},
    ]

    with pytest.raises(SystemExit):
        parse_port_forwards(["invalid"])


def test_bwrap_sandbox_flags(tmp_path):
    args = build_bwrap_args(str(tmp_path), ["true"], net_none=True, readonly=True)
    assert "--unshare-net" in args
    assert "--cap-drop" in args
    assert "--ro-bind" in args
    assert str(tmp_path) in args
    assert "/etc/resolv.conf" not in args
