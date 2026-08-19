# Contributing

Thanks for considering a contribution. Accent coverage is the bottleneck on this
project, so samples help most. Fixes, engines, and normalization rules are also
welcome.

## Ways to help, roughly by impact

1. **Accent-labelled audio.** Especially first languages that are currently
   thin: Odia, Assamese, Kashmiri, north-eastern languages, and rural speakers
   of any of them. The clip must be one you have the right to redistribute.
2. **Normalization rules.** If you find a case where the scorer counts a correct
   transcription as an error (a spelling variant, a number format, an Indian
   English idiom), that is a bug worth reporting.
3. **Published results.** Run the benchmark on a corpus you can share and open a
   PR with the config and the `results/` directory.
4. **Engines.** Additional runtimes (WhisperX, distil-whisper, hosted APIs) slot
   into `src/wieb/engines/`.

## Development setup

```bash
python -m venv .venv && source .venv/bin/activate
```

```bash
pip install -e ".[dev]"
```

```bash
pytest && ruff check .
```

Both must pass before a PR is merged; CI runs them on Python 3.9 through 3.12.

## Adding samples

Full guidance is in [docs/adding-samples.md](docs/adding-samples.md). The short
version:

- Audio is **never committed**. Add a manifest line pointing at a local path.
- Every clip records its `source` and `licence`. A clip whose licence you cannot
  name cannot be accepted.
- Label `accent` by the speaker's first language, lowercase, in English
  (`tamil`, `bengali`, `marathi`), and `region` as one of `north`, `south`,
  `east`, `west`, `central`, `northeast`.
- Give each speaker a stable `speaker_id`. Results are grouped by it so one
  voice cannot dominate a bucket.
- Transcribe verbatim, including false starts and repetitions. The normalizer
  handles fillers; do not clean them up by hand.

Then verify:

```bash
wieb validate data/manifests/your_manifest.jsonl
```

## Adding an engine

Subclass `Engine` in `src/wieb/engines/`, decorate it with
`@register_engine("your-name")`, and import it in `_load_builtin_engines`.

Two rules, both about keeping the test suite installable:

- Import your backend **inside `load()`**, never at module level, and raise a
  clear `ImportError` naming the extra to install.
- Pin decoding to be deterministic. Non-reproducible transcripts make a
  benchmark meaningless.

Add the dependency as an optional extra in `pyproject.toml`.

## Pull requests

- One concern per PR.
- New behaviour comes with tests; `tests/test_runner.py` shows how to exercise
  the full pipeline using the `replay` engine, with no audio and no models.
- Say what you ran to verify it.

## Reporting a scoring bug

The most useful bug report shows the disagreement directly:

```bash
wieb normalize "your text here"
```

Include the reference, the hypothesis, what WER you got, and what you expected.

## Code of conduct

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md).
