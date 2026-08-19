"""Benchmarking Whisper transcription accuracy on Indian-accented English."""

from .config import BenchmarkConfig, ModelSpec, load_config
from .manifest import Sample, load_manifest
from .metrics import corpus_score, score
from .normalize import Normalizer, NormalizerConfig, normalize
from .runner import Runner

__version__ = "0.1.0"

__all__ = [
    "BenchmarkConfig",
    "ModelSpec",
    "Normalizer",
    "NormalizerConfig",
    "Runner",
    "Sample",
    "corpus_score",
    "load_config",
    "load_manifest",
    "normalize",
    "score",
    "__version__",
]
