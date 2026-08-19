"""Manifest loading and validation tests."""

from __future__ import annotations

import json

import pytest

from wieb.manifest import ManifestError, Sample, load_manifest, write_manifest


def write_lines(path, records):
    path.write_text("\n".join(json.dumps(record) for record in records), encoding="utf-8")
    return path


def test_loads_valid_manifest(tmp_path):
    audio = tmp_path / "clip.wav"
    audio.write_bytes(b"\0")
    manifest = write_lines(
        tmp_path / "m.jsonl",
        [{"id": "a1", "audio": "clip.wav", "reference": "hello", "accent": "tamil"}],
    )

    samples = load_manifest(manifest)
    assert len(samples) == 1
    assert samples[0].accent == "tamil"
    assert samples[0].region == "unknown"


def test_missing_required_field_is_rejected(tmp_path):
    manifest = write_lines(tmp_path / "m.jsonl", [{"id": "a1", "audio": "clip.wav"}])
    with pytest.raises(ManifestError, match="reference"):
        load_manifest(manifest, check_audio=False)


def test_unknown_field_is_rejected(tmp_path):
    # A typo'd key would otherwise be silently ignored, quietly dropping the
    # accent label the whole breakdown depends on.
    manifest = write_lines(
        tmp_path / "m.jsonl",
        [{"id": "a1", "audio": "c.wav", "reference": "hi", "acccent": "hindi"}],
    )
    with pytest.raises(ManifestError, match="acccent"):
        load_manifest(manifest, check_audio=False)


def test_duplicate_ids_are_rejected(tmp_path):
    manifest = write_lines(
        tmp_path / "m.jsonl",
        [
            {"id": "a1", "audio": "c.wav", "reference": "hi"},
            {"id": "a1", "audio": "d.wav", "reference": "there"},
        ],
    )
    with pytest.raises(ManifestError, match="duplicate"):
        load_manifest(manifest, check_audio=False)


def test_missing_audio_is_reported(tmp_path):
    manifest = write_lines(
        tmp_path / "m.jsonl", [{"id": "a1", "audio": "absent.wav", "reference": "hi"}]
    )
    with pytest.raises(ManifestError, match="audio not found"):
        load_manifest(manifest)


def test_audio_check_can_be_skipped(tmp_path):
    manifest = write_lines(
        tmp_path / "m.jsonl", [{"id": "a1", "audio": "absent.wav", "reference": "hi"}]
    )
    assert len(load_manifest(manifest, check_audio=False)) == 1


def test_blank_lines_and_comments_are_ignored(tmp_path):
    manifest = tmp_path / "m.jsonl"
    manifest.write_text(
        '// notes\n\n{"id": "a1", "audio": "c.wav", "reference": "hi"}\n\n',
        encoding="utf-8",
    )
    assert len(load_manifest(manifest, check_audio=False)) == 1


def test_invalid_json_reports_line_number(tmp_path):
    manifest = tmp_path / "m.jsonl"
    manifest.write_text('{"id": "a1"\n', encoding="utf-8")
    with pytest.raises(ManifestError, match=":1:"):
        load_manifest(manifest, check_audio=False)


def test_empty_manifest_is_rejected(tmp_path):
    manifest = tmp_path / "m.jsonl"
    manifest.write_text("\n", encoding="utf-8")
    with pytest.raises(ManifestError, match="no samples"):
        load_manifest(manifest, check_audio=False)


def test_missing_file_is_reported(tmp_path):
    with pytest.raises(ManifestError, match="not found"):
        load_manifest(tmp_path / "absent.jsonl")


def test_round_trip_write_then_load(tmp_path):
    samples = [
        Sample(id="b2", audio="b.wav", reference="two", accent="bengali"),
        Sample(id="a1", audio="a.wav", reference="one", accent="hindi"),
    ]
    destination = tmp_path / "out.jsonl"
    write_manifest(samples, destination)

    loaded = load_manifest(destination, check_audio=False)
    assert [sample.id for sample in loaded] == ["a1", "b2"]  # sorted for stable diffs
