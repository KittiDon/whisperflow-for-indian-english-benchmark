"""Engine interface and registry.

Whisper ships in several implementations that produce different numbers from
the same weights — reference PyTorch, CTranslate2 (``faster-whisper``), and
hosted APIs. Comparing "Whisper large-v3" across papers is meaningless without
saying which runtime produced it, so runtime is a first-class axis here
alongside model size.

Engines are registered by name and constructed lazily; importing this module
pulls in no model dependencies.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

__all__ = ["Transcript", "Engine", "register_engine", "get_engine", "available_engines"]


@dataclass(frozen=True)
class Transcript:
    """A single transcription plus what it cost to produce."""

    text: str
    latency_s: float
    language: str = "en"
    metadata: dict[str, Any] = field(default_factory=dict)


class Engine(ABC):
    """Base class for anything that turns audio into text.

    Subclasses import their heavy dependencies inside :meth:`load`, never at
    module import, so that listing or testing engines does not require every
    backend to be installed.
    """

    #: Registry key, e.g. ``openai-whisper``.
    name: str = "base"

    def __init__(self, model: str, device: str = "auto", **options: Any) -> None:
        self.model = model
        self.device = device
        self.options = options
        self._loaded = False

    @abstractmethod
    def load(self) -> None:
        """Fetch weights and prepare the runtime. Idempotent."""

    @abstractmethod
    def transcribe(self, audio_path: Path) -> Transcript:
        """Transcribe one audio file. :meth:`load` must have been called."""

    def ensure_loaded(self) -> None:
        if not self._loaded:
            self.load()
            self._loaded = True

    @property
    def label(self) -> str:
        """Identifier used in results tables: runtime and weights together."""
        return f"{self.name}:{self.model}"

    def describe(self) -> dict[str, Any]:
        """Run metadata worth recording alongside results."""
        return {"engine": self.name, "model": self.model, "device": self.device}


_REGISTRY: dict[str, Callable[..., Engine]] = {}


def register_engine(name: str) -> Callable[[type[Engine]], type[Engine]]:
    """Class decorator adding an engine to the registry."""

    def decorator(cls: type[Engine]) -> type[Engine]:
        cls.name = name
        _REGISTRY[name] = cls
        return cls

    return decorator


def _load_builtin_engines() -> None:
    """Import the shipped engine modules so they register themselves.

    Done lazily and by side effect: each module guards its heavy dependency
    behind ``load()``, so importing them all costs nothing and the registry
    stays complete without any backend being installed.
    """
    from . import faster_whisper, openai_whisper, replay  # noqa: F401


def get_engine(name: str, model: str, **kwargs: Any) -> Engine:
    """Construct a registered engine.

    Raises:
        KeyError: If no engine is registered under ``name``.
    """
    _load_builtin_engines()
    if name not in _REGISTRY:
        raise KeyError(f"unknown engine {name!r}; available: {', '.join(sorted(_REGISTRY))}")
    return _REGISTRY[name](model=model, **kwargs)


def available_engines() -> list[str]:
    """Names of all registered engines."""
    _load_builtin_engines()
    return sorted(_REGISTRY)
