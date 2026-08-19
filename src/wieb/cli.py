"""Command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

from . import __version__
from .config import load_config
from .engines import available_engines
from .manifest import ManifestError, load_manifest
from .normalize import Normalizer, NormalizerConfig
from .report import render_markdown, write_report
from .runner import Runner

__all__ = ["main"]


def _cmd_run(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if args.limit:
        config = replace(config, limit=args.limit)
    if args.no_bootstrap:
        config = replace(config, bootstrap=False)
    if args.output:
        config = replace(config, output_dir=Path(args.output).resolve())

    def progress(label: str, done: int, total: int) -> None:
        end = "\n" if done == total else "\r"
        print(f"  {label}: {done}/{total}", end=end, file=sys.stderr, flush=True)

    print(f"Manifest: {config.manifest}", file=sys.stderr)
    print(f"Models:   {', '.join(spec.label for spec in config.models)}", file=sys.stderr)

    report = Runner(config).run(on_progress=None if args.quiet else progress)

    config.output_dir.mkdir(parents=True, exist_ok=True)
    run_file = config.output_dir / "run.json"
    run_file.write_text(
        json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    report_file = write_report(report, config.output_dir)

    print(render_markdown(report))
    print(f"\nWrote {run_file} and {report_file}", file=sys.stderr)
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    try:
        samples = load_manifest(args.manifest, check_audio=not args.no_audio_check)
    except ManifestError as exc:
        print(f"invalid: {exc}", file=sys.stderr)
        return 1

    accents: dict[str, int] = {}
    speakers = set()
    duration = 0.0
    for sample in samples:
        accents[sample.accent] = accents.get(sample.accent, 0) + 1
        speakers.add(sample.speaker_id)
        duration += sample.duration_s

    print(f"valid: {len(samples)} samples, {len(speakers)} speakers, {duration / 60:.1f} min audio")
    for accent, count in sorted(accents.items(), key=lambda item: -item[1]):
        print(f"  {accent:<16} {count}")
    if args.no_audio_check:
        print("note: audio files were not checked", file=sys.stderr)
    return 0


def _cmd_engines(_: argparse.Namespace) -> int:
    for name in available_engines():
        print(name)
    return 0


def _cmd_normalize(args: argparse.Namespace) -> int:
    config = NormalizerConfig.raw() if args.raw else NormalizerConfig()
    print(Normalizer(config)(args.text))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wieb",
        description="Benchmark Whisper transcription accuracy on Indian-accented English.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run = subparsers.add_parser("run", help="run a benchmark from a config file")
    run.add_argument("--config", "-c", required=True, help="YAML run configuration")
    run.add_argument("--limit", type=int, help="evaluate only the first N utterances")
    run.add_argument("--output", "-o", help="override the config's output directory")
    run.add_argument("--no-bootstrap", action="store_true", help="skip confidence intervals")
    run.add_argument("--quiet", "-q", action="store_true", help="suppress progress output")
    run.set_defaults(func=_cmd_run)

    validate = subparsers.add_parser("validate", help="check a manifest for problems")
    validate.add_argument("manifest", help="path to a JSONL manifest")
    validate.add_argument(
        "--no-audio-check",
        action="store_true",
        help="validate structure only, without requiring the audio files",
    )
    validate.set_defaults(func=_cmd_validate)

    engines = subparsers.add_parser("engines", help="list available transcription backends")
    engines.set_defaults(func=_cmd_engines)

    normalize = subparsers.add_parser(
        "normalize", help="show how text is normalized before scoring"
    )
    normalize.add_argument("text")
    normalize.add_argument("--raw", action="store_true", help="disable every normalization stage")
    normalize.set_defaults(func=_cmd_normalize)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ManifestError, ValueError, KeyError, ImportError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
