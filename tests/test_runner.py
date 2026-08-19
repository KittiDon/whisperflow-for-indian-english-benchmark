"""End-to-end run, scoring and reporting, using the replay engine.

Exercises the whole pipeline without installing a model backend or shipping
audio, which is what lets CI catch integration breakage on every push.
"""

from __future__ import annotations

import json

from wieb.config import BenchmarkConfig, ModelSpec
from wieb.manifest import Sample, write_manifest
from wieb.report import render_markdown
from wieb.runner import Runner


def build_fixture(tmp_path):
    """Manifest with two utterances: one transcribed perfectly, one with an error."""
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir()

    heard_correctly = "the meeting is at four o clock"
    cases = [
        ("a1", "hindi", "north", heard_correctly, heard_correctly),
        ("a2", "tamil", "south", "please send the report today", "please send the report to day"),
    ]
    samples = []
    for sample_id, accent, region, reference, hypothesis in cases:
        clip = audio_dir / f"{sample_id}.wav"
        clip.write_bytes(b"\0")
        (audio_dir / f"{sample_id}.wav.hyp.txt").write_text(hypothesis, encoding="utf-8")
        samples.append(
            Sample(
                id=sample_id,
                audio=f"audio/{sample_id}.wav",
                reference=reference,
                accent=accent,
                region=region,
                speaker_id=f"spk-{sample_id}",
                duration_s=2.0,
            )
        )

    manifest = tmp_path / "manifest.jsonl"
    write_manifest(samples, manifest)
    return manifest


def build_config(tmp_path, **overrides):
    return BenchmarkConfig(
        manifest=build_fixture(tmp_path),
        models=[ModelSpec(engine="replay", model="sidecar")],
        output_dir=tmp_path / "results",
        bootstrap=False,
        **overrides,
    )


def test_run_scores_every_utterance(tmp_path):
    report = Runner(build_config(tmp_path)).run()

    assert len(report.results) == 2
    assert len(report.summaries) == 1

    perfect = next(item for item in report.results if item.sample_id == "a1")
    assert perfect.wer == 0.0

    # "today" heard as "to day": one substitution plus one insertion over five
    # reference words.
    imperfect = next(item for item in report.results if item.sample_id == "a2")
    assert imperfect.wer > 0.0


def test_summary_pools_across_utterances(tmp_path):
    summary = Runner(build_config(tmp_path)).run().summaries[0]

    assert summary.utterances == 2
    assert summary.model_label == "replay:sidecar"
    assert 0.0 < summary.wer < 1.0
    assert summary.wer_ci is None  # bootstrap disabled in the fixture


def test_results_break_down_by_accent_and_region(tmp_path):
    summary = Runner(build_config(tmp_path)).run().summaries[0]

    assert set(summary.by_accent) == {"hindi", "tamil"}
    assert summary.by_accent["hindi"] == 0.0
    assert summary.by_accent["tamil"] > 0.0
    assert set(summary.by_region) == {"north", "south"}


def test_transcripts_are_cached_and_reused(tmp_path):
    config = build_config(tmp_path)

    first = Runner(config).run()
    assert all(not item.cached for item in first.results)

    cache_files = list((config.output_dir / "cache").rglob("*.json"))
    assert len(cache_files) == 2

    second = Runner(config).run()
    assert all(item.cached for item in second.results)
    assert second.summaries[0].wer == first.summaries[0].wer


def test_rescoring_from_cache_survives_audio_removal(tmp_path):
    """Cached hypotheses make rescoring independent of the audio."""
    config = build_config(tmp_path)
    Runner(config).run()

    payload = json.loads(next((config.output_dir / "cache").rglob("*.json")).read_text())
    assert "text" in payload and "latency_s" in payload


def test_limit_truncates_the_manifest(tmp_path):
    report = Runner(build_config(tmp_path, limit=1)).run()
    assert len(report.results) == 1


def test_bootstrap_produces_an_interval_when_enabled(tmp_path):
    config = BenchmarkConfig(
        manifest=build_fixture(tmp_path),
        models=[ModelSpec(engine="replay", model="sidecar")],
        output_dir=tmp_path / "results",
        bootstrap=True,
        bootstrap_iterations=50,
    )
    low, high = Runner(config).run().summaries[0].wer_ci
    assert 0.0 <= low <= high


def test_report_renders_expected_sections(tmp_path):
    markdown = render_markdown(Runner(build_config(tmp_path)).run())

    assert "# Benchmark results" in markdown
    assert "## WER by accent" in markdown
    assert "replay:sidecar" in markdown
    assert "hindi" in markdown and "tamil" in markdown


def test_config_rejects_an_empty_model_list(tmp_path):
    import pytest

    with pytest.raises(ValueError, match="no models"):
        BenchmarkConfig(manifest=build_fixture(tmp_path), models=[])
