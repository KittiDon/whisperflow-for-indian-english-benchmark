"""CTranslate2 Whisper (``faster-whisper``)."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from .base import Engine, Transcript, register_engine

__all__ = ["FasterWhisperEngine"]


@register_engine("faster-whisper")
class FasterWhisperEngine(Engine):
    """Quantised CTranslate2 port of Whisper.

    Several times faster than the reference implementation and able to run
    ``large`` weights on modest hardware, which is the practical reason to
    benchmark it: the accuracy cost of int8 quantisation is exactly the kind of
    trade-off this repository exists to measure, and it is usually smaller than
    the gap between adjacent model sizes.
    """

    def __init__(self, model: str = "small", device: str = "auto", **options: Any) -> None:
        super().__init__(model=model, device=device, **options)
        self._model: Any = None

    def load(self) -> None:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:  # pragma: no cover - depends on optional extra
            raise ImportError(
                "faster-whisper is not installed; install it with "
                "`pip install 'wieb[faster]'`"
            ) from exc

        device = "auto" if self.device == "auto" else self.device
        self._model = WhisperModel(
            self.model,
            device=device,
            compute_type=self.options.get("compute_type", "int8"),
        )

    def transcribe(self, audio_path: Path) -> Transcript:
        self.ensure_loaded()
        started = time.perf_counter()
        segments, info = self._model.transcribe(
            str(audio_path),
            language=self.options.get("language", "en"),
            beam_size=self.options.get("beam_size", 1),
            temperature=self.options.get("temperature", 0.0),
            condition_on_previous_text=False,
        )
        # Transcription is lazy here; the generator must be drained before
        # latency means anything.
        parts = [segment.text for segment in segments]
        latency = time.perf_counter() - started

        return Transcript(
            text="".join(parts).strip(),
            latency_s=latency,
            language=getattr(info, "language", "en"),
            metadata={
                "segments": len(parts),
                "compute_type": self.options.get("compute_type", "int8"),
            },
        )
