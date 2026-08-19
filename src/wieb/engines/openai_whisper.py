"""Reference PyTorch Whisper (``openai-whisper``)."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from .base import Engine, Transcript, register_engine

__all__ = ["OpenAIWhisperEngine"]


@register_engine("openai-whisper")
class OpenAIWhisperEngine(Engine):
    """Upstream Whisper as published by OpenAI.

    The slowest backend, and the one other implementations are validated
    against, so it is the right choice for headline accuracy numbers.

    Decoding is pinned to greedy (``temperature=0``) with no fallback so that
    repeated runs produce identical transcripts. Whisper's default behaviour
    retries failed segments at rising temperatures, which makes WER
    non-deterministic across runs and unusable as a benchmark baseline.
    """

    def __init__(self, model: str = "small", device: str = "auto", **options: Any) -> None:
        super().__init__(model=model, device=device, **options)
        self._model: Any = None

    def load(self) -> None:
        try:
            import whisper
        except ImportError as exc:  # pragma: no cover - depends on optional extra
            raise ImportError(
                "openai-whisper is not installed; install it with "
                "`pip install 'wieb[openai]'`"
            ) from exc

        device = None if self.device == "auto" else self.device
        self._model = whisper.load_model(self.model, device=device)

    def transcribe(self, audio_path: Path) -> Transcript:
        self.ensure_loaded()
        started = time.perf_counter()
        result = self._model.transcribe(
            str(audio_path),
            language=self.options.get("language", "en"),
            temperature=self.options.get("temperature", 0.0),
            beam_size=self.options.get("beam_size"),
            condition_on_previous_text=False,
            fp16=self.options.get("fp16", False),
        )
        latency = time.perf_counter() - started

        return Transcript(
            text=(result.get("text") or "").strip(),
            latency_s=latency,
            language=result.get("language", "en"),
            metadata={"segments": len(result.get("segments", []))},
        )
