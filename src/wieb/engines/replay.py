"""Replay engine: serves transcripts from files instead of running a model.

Two uses. It exercises the full run/score/report path in CI without installing
a model stack or shipping audio, and it lets someone rescore an existing set of
transcripts under different normalization settings without paying for inference
again.

For each sample it looks for ``<audio path>.hyp.txt`` and returns its contents.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from .base import Engine, Transcript, register_engine

__all__ = ["ReplayEngine"]


@register_engine("replay")
class ReplayEngine(Engine):
    """Reads a sidecar transcript rather than performing recognition."""

    def __init__(self, model: str = "sidecar", device: str = "cpu", **options: Any) -> None:
        super().__init__(model=model, device=device, **options)
        self.suffix = options.get("suffix", ".hyp.txt")

    def load(self) -> None:
        """Nothing to load; present to satisfy the interface."""

    def transcribe(self, audio_path: Path) -> Transcript:
        self.ensure_loaded()
        started = time.perf_counter()
        sidecar = Path(str(audio_path) + self.suffix)
        text = sidecar.read_text(encoding="utf-8").strip() if sidecar.is_file() else ""
        return Transcript(
            text=text,
            latency_s=time.perf_counter() - started,
            metadata={"sidecar": sidecar.name, "found": sidecar.is_file()},
        )
