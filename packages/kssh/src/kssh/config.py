"""Kitty SSH profile storage, template discovery, and host matching."""

import datetime
import fnmatch
import os
import re
from dataclasses import dataclass

DEFAULT_TEMPLATES = [
    {"name": "server", "path": "", "desc": "Standard Linux Server / VM (remote kitten, aliases, truecolor)"},
    {"name": "embedded", "path": "", "desc": "Embedded Device / Router (minimal, terminfo only, no kitten)"},
    {"name": "dev-box", "path": "", "desc": "Development Workstation / VM (remote kitten, tools, remote control)"},
    {"name": "minimal", "path": "", "desc": "Plain / Vanilla SSH (terminfo & shell integration only)"},
]


@dataclass(frozen=True)
class KittyPaths:
    kitty_dir: str
    hosts_conf: str
    templates_dir: str


def default_paths() -> KittyPaths:
    """Return default Kitty SSH configuration paths under ~/.config/kitty."""
    kitty_dir = os.path.expanduser("~/.config/kitty")
    return KittyPaths(
        kitty_dir=kitty_dir,
        hosts_conf=os.path.join(kitty_dir, "ssh_hosts.conf"),
        templates_dir=os.path.join(kitty_dir, "templates"),
    )


def ensure_dirs(paths: KittyPaths | None = None) -> KittyPaths:
    """Create Kitty SSH directories and initialize ssh_hosts.conf if absent."""
    p = paths or default_paths()
    os.makedirs(p.kitty_dir, exist_ok=True)
    os.makedirs(p.templates_dir, exist_ok=True)
    if not os.path.exists(p.hosts_conf):
        with open(p.hosts_conf, "w", encoding="utf-8") as f:
            f.write("# Dynamic SSH endpoint configurations (managed by kssh)\n")
    return p


def parse_description(filepath: str) -> str | None:
    """Read '# Description: ...' header from a template file."""
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                m = re.match(r"^#\s*[Dd]escription:\s*(.*)", line.strip())
                if m:
                    return m.group(1).strip()
    except OSError:
        return None
    return None


def load_templates(paths: KittyPaths | None = None) -> list[dict[str, str]]:
    """Load Kitty SSH templates in preferred order with built-in fallbacks."""
    p = ensure_dirs(paths)
    preferred = ["server", "embedded", "dev-box", "minimal"]
    templates: list[dict[str, str]] = []
    seen: set[str] = set()

    for name in preferred:
        path = os.path.join(p.templates_dir, f"{name}.conf")
        if os.path.isfile(path):
            desc = parse_description(path) or f"{name.capitalize()} profile"
            templates.append({"name": name, "path": path, "desc": desc})
            seen.add(name)

    if os.path.isdir(p.templates_dir):
        for fname in sorted(os.listdir(p.templates_dir)):
            if fname.endswith(".conf"):
                bname = fname[:-5]
                if bname not in seen:
                    path = os.path.join(p.templates_dir, fname)
                    desc = parse_description(path) or f"{bname.capitalize()} profile"
                    templates.append({"name": bname, "path": path, "desc": desc})
                    seen.add(bname)

    if not templates:
        return [dict(item) for item in DEFAULT_TEMPLATES]
    return templates


def parse_configured_hosts(paths: KittyPaths | None = None) -> list[dict[str, str]]:
    """Parse configured host profile blocks from ssh_hosts.conf."""
    p = ensure_dirs(paths)
    hosts: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    try:
        with open(p.hosts_conf, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line_str = line.strip()
                prof_m = re.match(r"^#\s*\[profile:\s*([^\]]+)\]\s*(.*)", line_str)
                if prof_m:
                    current = {
                        "profile": prof_m.group(1).strip(),
                        "info": prof_m.group(2).strip(),
                        "hostname_patterns": "",
                        "include": "",
                    }
                    hosts.append(current)
                    continue
                if current and line_str.startswith("hostname "):
                    current["hostname_patterns"] = line_str[9:].strip()
                if current and line_str.startswith("include "):
                    current["include"] = line_str[8:].strip()
    except OSError:
        return hosts
    return hosts


def is_configured(candidates: list[str], paths: KittyPaths | None = None) -> bool:
    """Return True if any candidate hostname matches an existing profile pattern."""
    p = ensure_dirs(paths)
    try:
        with open(p.hosts_conf, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line_str = line.strip()
                if line_str.startswith("hostname "):
                    patterns = line_str[9:].split()
                    for cand in candidates:
                        for pat in patterns:
                            if fnmatch.fnmatchcase(cand, pat):
                                return True
                            if pat.startswith("*@") and cand == pat[2:]:
                                return True
                            if cand.endswith("@" + pat):
                                return True
    except OSError:
        return False
    return False


def save_profile(
    tmpl_name: str,
    host: str,
    resolved_host: str | None,
    paths: KittyPaths | None = None,
) -> None:
    """Append a new host profile block to ssh_hosts.conf."""
    p = ensure_dirs(paths)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    patterns = [host, f"*@{host}"]
    if resolved_host and resolved_host != host:
        patterns.extend([resolved_host, f"*@{resolved_host}"])
    pattern_str = " ".join(patterns)

    entry = (
        f"\n# [profile: {tmpl_name}] {host} ({now})\n"
        f"hostname {pattern_str}\n"
        f"include templates/{tmpl_name}.conf\n"
    )
    with open(p.hosts_conf, "a", encoding="utf-8") as f:
        f.write(entry)


def remove_profile(host_to_remove: str, paths: KittyPaths | None = None) -> bool:
    """Remove all profile blocks matching host_to_remove from ssh_hosts.conf."""
    p = ensure_dirs(paths)
    lines: list[str] = []
    removed = False
    skip_block = False

    with open(p.hosts_conf, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("# [profile:") and host_to_remove in line:
                skip_block = True
                removed = True
                continue
            if skip_block:
                if line.strip() == "" or line.startswith("# [profile:"):
                    skip_block = False
                    if line.startswith("# [profile:"):
                        lines.append(line)
                continue
            lines.append(line)

    with open(p.hosts_conf, "w", encoding="utf-8") as f:
        f.writelines(lines)

    return removed
