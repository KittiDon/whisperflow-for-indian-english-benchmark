"""Benchmark execution.

Transcription is the expensive step and scoring is nearly free, so the two are
kept apart: hypotheses are cached on disk keyed by model and utterance, and
every score is computed from the cache. Changing a normalization rule and
re-running rescores an entire benchmark in seconds instead of re-running
inference for hours.
"""

from __future__ import annotations

import json
import platform
import subprocess
import sys
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .config import BenchmarkConfig, ModelSpec
from .engines import get_engine
from .manifest import Sample, load_manifest
from .metrics import bootstrap_ci, corpus_score, score
from .normalize import Normalizer

__all__ = ["UtteranceResult", "ModelSummary", "RunReport", "Runner"]


@dataclass(frozen=True)
class UtteranceResult:
    """Scored transcription of one utterance by one model."""

    sample_id: str
    model_label: str
    reference: str
    hypothesis: str
    reference_normalized: str
    hypothesis_normalized: str
    wer: float
    cer: float
    hits: int
    substitutions: int
    deletions: int
    insertions: int
    latency_s: float
    duration_s: float
    accent: str
    region: str
    speaker_id: str
    cached: bool = False

    @property
    def real_time_factor(self) -> float:
        """Processing time per second of audio; below 1.0 is faster than real time."""
        return self.latency_s / self.duration_s if self.duration_s > 0 else 0.0


@dataclass(frozen=True)
class ModelSummary:
    """Pooled results for one model across the whole manifest."""

    model_label: str
    utterances: int
    wer: float
    cer: float
    wer_ci: tuple[float, float] | None
    substitutions: int
    deletions: int
    insertions: int
    median_rtf: float
    by_accent: dict[str, float] = field(default_factory=dict)
    by_region: dict[str, float] = field(default_factory=dict)


@dataclass
class RunReport:
    """Everything one benchmark run produced, plus how to reproduce it."""

    started_at: str
    manifest: str
    environment: dict[str, str]
    normalization: dict[str, bool]
    summaries: list[ModelSummary]
    results: list[UtteranceResult]

    def to_dict(self) -> dict:
        return {
            "started_at": self.started_at,
            "manifest": self.manifest,
            "environment": self.environment,
            "normalization": self.normalization,
            "summaries": [asdict(summary) for summary in self.summaries],
            "results": [asdict(result) for result in self.results],
        }


def _git_commit() -> str:
    """Current commit, so a results file names the code that produced it."""
    try:
        output = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return output.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _environment() -> dict[str, str]:
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "processor": platform.processor() or "unknown",
        "commit": _git_commit(),
    }


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


class Runner:
    """Runs a :class:`~wieb.config.BenchmarkConfig` end to end."""

    def __init__(self, config: BenchmarkConfig) -> None:
        self.config = config
        self.normalizer = Normalizer(config.normalization)
        self.cache_dir = config.output_dir / "cache"

    def _cache_path(self, spec: ModelSpec, sample: Sample) -> Path:
        safe_label = spec.label.replace("/", "_").replace(":", "__")
        return self.cache_dir / safe_label / f"{sample.id}.json"

    def _transcribe(self, engine, spec: ModelSpec, sample: Sample, manifest_path: Path):
        """Return ``(text, latency, cached)``, consulting the cache first."""
        cache_file = self._cache_path(spec, sample)
        if cache_file.is_file():
            payload = json.loads(cache_file.read_text(encoding="utf-8"))
            return payload["text"], payload["latency_s"], True

        transcript = engine.transcribe(sample.resolve_audio(manifest_path))
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(
            json.dumps(
                {
                    "text": transcript.text,
                    "latency_s": transcript.latency_s,
                    "model": spec.label,
                    "metadata": transcript.metadata,
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return transcript.text, transcript.latency_s, False

    def _summarize(self, spec: ModelSpec, results: list[UtteranceResult]) -> ModelSummary:
        pairs = [(item.reference_normalized, item.hypothesis_normalized) for item in results]
        overall = corpus_score(pairs)

        def grouped(attribute: str) -> dict[str, float]:
            buckets: dict[str, list[tuple[str, str]]] = {}
            for item in results:
                key = getattr(item, attribute)
                buckets.setdefault(key, []).append(
                    (item.reference_normalized, item.hypothesis_normalized)
                )
            return {
                key: corpus_score(values).wer for key, values in sorted(buckets.items())
            }

        interval = None
        if self.config.bootstrap and len(pairs) > 1:
            interval = bootstrap_ci(
                pairs,
                iterations=self.config.bootstrap_iterations,
                seed=self.config.seed,
            )

        return ModelSummary(
            model_label=spec.label,
            utterances=len(results),
            wer=overall.wer,
            cer=overall.cer,
            wer_ci=interval,
            substitutions=overall.alignment.substitutions,
            deletions=overall.alignment.deletions,
            insertions=overall.alignment.insertions,
            median_rtf=_median([item.real_time_factor for item in results]),
            by_accent=grouped("accent"),
            by_region=grouped("region"),
        )

    def run(self, on_progress: Callable[[str, int, int], None] | None = None) -> RunReport:
        """Evaluate every configured model over the manifest.

        Args:
            on_progress: Called as ``(model_label, completed, total)`` after
                each utterance.
        """
        samples: Iterable[Sample] = load_manifest(self.config.manifest)
        samples = list(samples)[: self.config.limit] if self.config.limit else list(samples)

        results: list[UtteranceResult] = []
        summaries: list[ModelSummary] = []

        for spec in self.config.models:
            engine = get_engine(spec.engine, spec.model, device=spec.device, **spec.options)
            model_results: list[UtteranceResult] = []

            for index, sample in enumerate(samples, start=1):
                text, latency, cached = self._transcribe(
                    engine, spec, sample, self.config.manifest
                )
                reference = self.normalizer(sample.reference)
                hypothesis = self.normalizer(text)
                rates = score(reference, hypothesis)

                model_results.append(
                    UtteranceResult(
                        sample_id=sample.id,
                        model_label=spec.label,
                        reference=sample.reference,
                        hypothesis=text,
                        reference_normalized=reference,
                        hypothesis_normalized=hypothesis,
                        wer=rates.wer,
                        cer=rates.cer,
                        hits=rates.alignment.hits,
                        substitutions=rates.alignment.substitutions,
                        deletions=rates.alignment.deletions,
                        insertions=rates.alignment.insertions,
                        latency_s=latency,
                        duration_s=sample.duration_s,
                        accent=sample.accent,
                        region=sample.region,
                        speaker_id=sample.speaker_id,
                        cached=cached,
                    )
                )
                if on_progress:
                    on_progress(spec.label, index, len(samples))

            summaries.append(self._summarize(spec, model_results))
            results.extend(model_results)

        return RunReport(
            started_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            manifest=str(self.config.manifest),
            environment=_environment(),
            normalization=asdict(self.config.normalization),
            summaries=summaries,
            results=results,
        )
