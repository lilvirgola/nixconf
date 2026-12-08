"""Compositor display backend abstraction and auto-detection."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod

from ..models import Output, OutputConfig


class DisplayBackend(ABC):
    """Abstract interface for querying and configuring Wayland outputs."""

    name: str

    @abstractmethod
    def list_outputs(self) -> list[Output]:
        """Return currently connected outputs and their live geometry."""

    @abstractmethod
    def apply_enable_and_attrs(
        self,
        configs: list[OutputConfig],
        *,
        dry_run: bool = False,
    ) -> list[list[str]]:
        """Enable/disable outputs and restore mode/scale/transform without positioning."""

    @abstractmethod
    def apply_positions(
        self,
        configs: list[OutputConfig],
        *,
        dry_run: bool = False,
    ) -> list[list[str]]:
        """Apply exact logical (x, y) coordinates to enabled outputs."""

    @abstractmethod
    def apply_all(
        self,
        configs: list[OutputConfig],
        *,
        dry_run: bool = False,
    ) -> list[list[str]]:
        """Apply enablement, attributes, and positions in a single pass."""


def detect_backend(preferred: str = "auto") -> DisplayBackend:
    """Select the compositor backend explicitly or via runtime environment."""
    from .niri import NiriBackend
    from .wlr_randr import WlrRandrBackend

    if preferred == "niri":
        return NiriBackend()
    if preferred == "wlr-randr":
        return WlrRandrBackend()
    if preferred != "auto":
        raise ValueError(f"Unknown backend: {preferred!r}")

    if os.environ.get("NIRI_SOCKET"):
        return NiriBackend()
    return WlrRandrBackend()
