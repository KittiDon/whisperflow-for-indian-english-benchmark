"""Dataset manifests.

A manifest is a JSONL file, one utterance per line, kept under version control
next to the code that scores it. Audio itself is not committed — the manifest
points at local paths and records the licence and provenance of each clip, so a
run can be reproduced without this repository redistributing corpora it has no
right to.

The accent and region fields are what make this a *dialect* benchmark rather
than a generic WER run: results are broken out along them, which is where the
interesting variation lives.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

__all__ = ["Sample", "ManifestError", "load_manifest", "write_manifest"]


class ManifestError(ValueError):
    """Raised when a manifest line is missing fields or points at absent audio."""


@dataclass(frozen=True)
class Sample:
    """One evaluation utterance.

    Attributes:
        id: Stable identifier; also the cache key for transcription results.
        audio: Path to the audio file, relative to the manifest's directory.
        reference: Ground-truth transcript, verbatim as spoken.
        accent: First-language or accent label, e.g. ``hindi``, ``tamil``.
        region: Coarse geography, e.g. ``north``, ``south``, ``east``, ``west``.
        speaker_id: Groups clips by speaker so results are not dominated by one voice.
        duration_s: Clip length, used for real-time-factor reporting.
        source: Corpus the clip came from.
        licence: Licence of the clip, recorded so redistribution stays legal.
    """

    id: str
    audio: str
    reference: str
    accent: str = "unknown"
    region: str = "unknown"
    speaker_id: str = "unknown"
    duration_s: float = 0.0
    source: str = "unknown"
    licence: str = "unknown"

    REQUIRED = ("id", "audio", "reference")

    def resolve_audio(self, manifest_path: Path) -> Path:
        """Absolute path to this sample's audio, relative to its manifest."""
        candidate = Path(self.audio)
        if candidate.is_absolute():
            return candidate
        return (manifest_path.parent / candidate).resolve()


def load_manifest(path: str | Path, check_audio: bool = True) -> list[Sample]:
    """Read and validate a JSONL manifest.

    Args:
        path: Manifest file.
        check_audio: Verify every referenced audio file exists. Disable to
            validate manifest structure on a machine without the corpora, which
            is what CI does.

    Raises:
        ManifestError: On malformed JSON, missing required fields, duplicate
            ids, or (when checking) absent audio.
    """
    manifest_path = Path(path)
    if not manifest_path.is_file():
        raise ManifestError(f"manifest not found: {manifest_path}")

    samples: list[Sample] = []
    seen: set[str] = set()

    with manifest_path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            line = line.strip()
            if not line or line.startswith("//"):
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ManifestError(f"{manifest_path}:{line_number}: invalid JSON: {exc}") from exc

            missing = [key for key in Sample.REQUIRED if not record.get(key)]
            if missing:
                raise ManifestError(
                    f"{manifest_path}:{line_number}: "
                    f"missing required field(s): {', '.join(missing)}"
                )

            unknown = set(record) - set(Sample.__dataclass_fields__)
            if unknown:
                raise ManifestError(
                    f"{manifest_path}:{line_number}: unknown field(s): {', '.join(sorted(unknown))}"
                )

            sample = Sample(**record)
            if sample.id in seen:
                raise ManifestError(f"{manifest_path}:{line_number}: duplicate id {sample.id!r}")
            seen.add(sample.id)

            if check_audio and not sample.resolve_audio(manifest_path).is_file():
                raise ManifestError(
                    f"{manifest_path}:{line_number}: audio not found: {sample.audio}"
                )

            samples.append(sample)

    if not samples:
        raise ManifestError(f"{manifest_path}: no samples")
    return samples


def write_manifest(samples: list[Sample], path: str | Path) -> None:
    """Write samples as JSONL, sorted by id for stable diffs."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as handle:
        for sample in sorted(samples, key=lambda item: item.id):
            handle.write(json.dumps(asdict(sample), ensure_ascii=False) + "\n")
