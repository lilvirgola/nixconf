"""Compose stack generator pairing the project container with backing dev services."""

import os
import sys

import questionary
from questionary import Choice

from nbox.flake import detect_stack
from nbox.ui import CUSTOM_STYLE, fail, info, success

SERVICE_CATALOG = {
    "postgres": {
        "label": "PostgreSQL 17 (alpine, port 5432, healthcheck)",
        "yaml": """\
  postgres:
    image: postgres:17-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: dev
      POSTGRES_PASSWORD: devpassword
      POSTGRES_DB: app
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U dev -d app"]
      interval: 5s
      timeout: 5s
      retries: 5""",
        "volume": "postgres_data",
    },
    "redis": {
        "label": "Redis 7 (alpine, port 6379, healthcheck)",
        "yaml": """\
  redis:
    image: redis:7-alpine
    restart: unless-stopped
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5""",
        "volume": "redis_data",
    },
    "minio": {
        "label": "MinIO S3 Object Storage (ports 9000 / 9001)",
        "yaml": """\
  minio:
    image: quay.io/minio/minio:RELEASE.2025-02-28T09-55-16Z
    restart: unless-stopped
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    ports:
      - "9000:9000"
      - "9001:9001"
    volumes:
      - minio_data:/data""",
        "volume": "minio_data",
    },
    "nats": {
        "label": "NATS 2.11 Messaging + JetStream (ports 4222 / 8222)",
        "yaml": """\
  nats:
    image: nats:2.11-alpine
    restart: unless-stopped
    command: ["--jetstream", "--http_port", "8222"]
    ports:
      - "4222:4222"
      - "8222:8222\"""",
        "volume": None,
    },
    "prometheus": {
        "label": "Prometheus v3 Metrics (port 9090)",
        "yaml": """\
  prometheus:
    image: prom/prometheus:v3.2.1
    restart: unless-stopped
    ports:
      - "9090:9090"
    volumes:
      - prometheus_data:/prometheus""",
        "volume": "prometheus_data",
    },
}


def render_compose_yaml(app_name: str, port: int | None, services: list[str]) -> str:
    """Render a compose.yml pairing the project container with selected backing services."""
    for svc in services:
        if svc not in SERVICE_CATALOG:
            valid = ", ".join(SERVICE_CATALOG)
            fail(f"Unknown compose service '{svc}'. Available: {valid}")

    port_num = port or 8080
    lines = ["services:", f"  {app_name}:", "    build:", "      context: .", "      dockerfile: Containerfile"]
    lines.extend(["    ports:", f'      - "{port_num}:{port_num}"'])

    if services:
        lines.append("    depends_on:")
        for svc in services:
            if "healthcheck:" in SERVICE_CATALOG[svc]["yaml"]:
                lines.extend([f"      {svc}:", "        condition: service_healthy"])
            else:
                lines.extend([f"      {svc}:", "        condition: service_started"])

    for svc in services:
        lines.append("")
        lines.append(SERVICE_CATALOG[svc]["yaml"])

    volumes = [SERVICE_CATALOG[s]["volume"] for s in services if SERVICE_CATALOG[s]["volume"]]
    if volumes:
        lines.append("")
        lines.append("volumes:")
        for vol in volumes:
            lines.append(f"  {vol}:")

    return "\n".join(lines) + "\n"


def init_compose(
    flake_dir: str,
    services: list[str] | None = None,
    force: bool = False,
) -> str:
    """Create compose.yml interactively or from --services."""
    stack = detect_stack(flake_dir)
    target_path = os.path.join(flake_dir, "compose.yml")

    if os.path.exists(target_path) and not force:
        fail(f"compose.yml already exists in {flake_dir}. Re-run with --force to overwrite.")

    selected = services
    if selected is None:
        if sys.stdin.isatty():
            choices = [Choice(title=meta["label"], value=key) for key, meta in SERVICE_CATALOG.items()]
            selected = questionary.checkbox(
                "Select backing services to include in compose.yml:",
                choices=choices,
                style=CUSTOM_STYLE,
            ).ask()
            if selected is None:
                sys.exit(130)
        else:
            selected = []

    content = render_compose_yaml(stack.name, stack.default_port, selected)
    with open(target_path, "w", encoding="utf-8") as f:
        f.write(content)

    svc_summary = ", ".join(selected) if selected else "app only"
    success(f"Generated [bold green]compose.yml[/bold green] ({svc_summary})")
    info("Start stack with: podman-compose up --build")
    return target_path
