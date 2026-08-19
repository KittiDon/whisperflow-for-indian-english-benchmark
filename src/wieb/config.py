"""Run configuration.

Every published number should be traceable to the exact configuration that
produced it, so runs are driven by a YAML file that is committed alongside the
results rather than by a pile of command-line flags.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .normalize import NormalizerConfig

__all__ = ["ModelSpec", "BenchmarkConfig", "load_config"]


@dataclass(frozen=True)
class ModelSpec:
    """One engine/weights pair to evaluate."""

    engine: str
    model: str
    device: str = "auto"
    options: dict[str, Any] = field(default_factory=dict)

    @property
    def label(self) -> str:
        return f"{self.engine}:{self.model}"


@dataclass(frozen=True)
class BenchmarkConfig:
    """A complete, reproducible benchmark run."""

    manifest: Path
    models: list[ModelSpec]
    output_dir: Path = Path("results")
    normalization: NormalizerConfig = field(default_factory=NormalizerConfig)
    limit: int | None = None
    bootstrap: bool = True
    bootstrap_iterations: int = 1000
    seed: int = 0

    def __post_init__(self) -> None:
        if not self.models:
            raise ValueError("config lists no models to evaluate")
        if self.limit is not None and self.limit <= 0:
            raise ValueError("limit must be positive when set")


def load_config(path: str | Path) -> BenchmarkConfig:
    """Load a YAML run configuration.

    Raises:
        ImportError: If PyYAML is not installed.
        ValueError: If the file is malformed or missing required keys.
    """
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover - declared dependency
        raise ImportError("PyYAML is required to read configs; `pip install pyyaml`") from exc

    config_path = Path(path)
    with config_path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle) or {}

    if "manifest" not in raw:
        raise ValueError(f"{config_path}: missing required key 'manifest'")

    # Paths in a config are written relative to the config file, so a run does
    # not depend on which directory it was launched from.
    base = config_path.parent

    def resolve(value: str) -> Path:
        candidate = Path(value)
        return candidate if candidate.is_absolute() else (base / candidate).resolve()

    models = [
        ModelSpec(
            engine=entry["engine"],
            model=entry["model"],
            device=entry.get("device", "auto"),
            options=entry.get("options", {}) or {},
        )
        for entry in raw.get("models", [])
    ]

    normalization_overrides = raw.get("normalization") or {}
    unknown = set(normalization_overrides) - set(NormalizerConfig.__dataclass_fields__)
    if unknown:
        raise ValueError(
            f"{config_path}: unknown normalization key(s): {', '.join(sorted(unknown))}"
        )

    bootstrap = raw.get("bootstrap") or {}

    return BenchmarkConfig(
        manifest=resolve(raw["manifest"]),
        models=models,
        output_dir=resolve(raw.get("output_dir", "results")),
        normalization=NormalizerConfig(**normalization_overrides),
        limit=raw.get("limit"),
        bootstrap=bootstrap.get("enabled", True),
        bootstrap_iterations=bootstrap.get("iterations", 1000),
        seed=raw.get("seed", 0),
    )
