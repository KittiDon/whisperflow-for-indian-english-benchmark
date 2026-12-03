# whisperflow-for-indian-english-benchmark

[![CI](https://github.com/KittiDon/whisperflow-for-indian-english-benchmark/actions/workflows/ci.yml/badge.svg)](https://github.com/KittiDon/whisperflow-for-indian-english-benchmark/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)

**How accurately does Whisper transcribe Indian-accented English, and which accents does it fail on?**

Whisper's reported English word error rates come overwhelmingly from American and
British speech. India has the second-largest English-speaking population on
earth, spread across dozens of first-language backgrounds that shape the accent
in very different ways, and published numbers say almost nothing about how the
model behaves on any of them.

This repository is a reproducible harness for measuring that. It runs a set of
Whisper models and runtimes over accent-labelled audio, scores them with a
normalization pipeline built for Indian English, and breaks the results down by
accent and region, so the output shows where the model is weak instead of
averaging that away.

---

## Why a dedicated benchmark

Scoring Indian-accented English with an off-the-shelf WER tool produces numbers
that are wrong in a specific, systematic direction: they punish the model for
formatting, not recognition.

| Reference (human) | Whisper output | Naive WER | Actually |
| --- | --- | --- | --- |
| two lakh fifty thousand rupees | Rs. 2,50,000 | 100% | Correct |
| the colour of the centre | the color of the center | 50% | Correct |
| I will call you in ten minutes | I'll call you in 10 minutes | 43% | Correct |

Every row above scores **0% WER** here. Three things cause that:

- **Indian digit grouping and the lakh/crore scale.** `2,50,000` is two lakh
  fifty thousand, or 250000. Western number parsers read it as 25000.
- **British spelling.** Indian English writes *colour*, *centre*, *organise*;
  Whisper, trained mostly on American text, writes *color*, *center*,
  *organize*. That is an orthographic mismatch, not a mishearing.
- **Rupee notation.** `₹500`, `Rs. 500`, `INR 500` and "five hundred rupees" are
  the same utterance.

Strip those away and what remains is the real error signal. That signal varies
sharply by first language, which is the thing worth measuring.

## What it measures

- **WER and CER**, pooled corpus-level: total errors over total reference
  tokens. Not the mean of per-utterance rates, which over-weights short clips
  and is the most common way ASR numbers get quietly inflated.
- **Substitutions / deletions / insertions** separately, because a model that
  hallucinates text and a model that drops it fail in different ways.
- **95% bootstrap confidence intervals**, so a 2-point gap between two models
  can be checked against noise before anyone reports it.
- **WER by accent and by region**, which is the point of the exercise.
- **Real-time factor**, the accuracy/speed trade-off that decides what is
  actually deployable.

Both PyTorch (`openai-whisper`) and CTranslate2 (`faster-whisper`) runtimes are
supported, because the same weights score differently under different runtimes
and "Whisper large-v3" alone does not identify a result.

## Quickstart

Runs in under a minute, downloads nothing:

```bash
git clone https://github.com/KittiDon/whisperflow-for-indian-english-benchmark
cd whisperflow-for-indian-english-benchmark
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
wieb run --config examples/replay-demo/config.yaml
```

That uses the `replay` engine, which reads canned transcripts from disk instead
of running a model, so the whole pipeline is exercised without a GPU or a
multi-gigabyte download.

> The demo numbers describe a small fixture of hand-written transcripts, **not
> Whisper**. They exist to show the shape of the output. Real numbers require
> real audio. See below.

Sample output:

```
| Model            | Utts | WER   | 95% CI          | CER   | S / D / I | RTF  |
| ---------------- | ---- | ----- | --------------- | ----- | --------- | ---- |
| `replay:sidecar` | 10   | 6.33% | 1.28% – 11.39%  | 1.17% | 4 / 0 / 1 | 0.00 |

| Accent    | `replay:sidecar` |
| --------- | ---------------- |
| bengali   | 10.00%           |
| kannada   | 14.29%           |
| malayalam | 14.29%           |
| marathi   | 25.00%           |
| hindi     | 0.00%            |
```

## Running a real benchmark

**1. Install a backend and ffmpeg.**

```bash
pip install -e ".[faster]"   # CTranslate2: fast, runs large models on CPU
```

```bash
brew install ffmpeg          # required by Whisper for audio decoding
```

**2. Build a manifest** pointing at accent-labelled audio you have the right to
use. One JSON object per line:

```json
{"id": "cv-in-0001", "audio": "audio/cv-in-0001.wav", "reference": "please send the documents by friday", "accent": "tamil", "region": "south", "speaker_id": "spk-114", "duration_s": 3.8, "source": "common_voice_17", "licence": "CC0-1.0"}
```

Audio is never committed to this repository. Manifests reference local paths and
record each clip's licence and provenance. See
[docs/adding-samples.md](docs/adding-samples.md) for suggested public corpora
(Common Voice, SVARAH, IndicVoices) and how to label accents consistently.

**3. Point a config at it** and run:

```bash
wieb validate data/manifests/my_manifest.jsonl
```

```bash
wieb run --config configs/default.yaml
```

Results land in `results/` as `run.json` (every utterance, every score) and
`report.md` (the tables above). Both are meant to be committed, so the git
history becomes the record of how results moved.

## Reproducibility

The benchmark is built so that a number can be traced back to what produced it:

- **Runs are config files, not flags.** Commit the config next to the results.
- **Greedy decoding is pinned.** Whisper's default retries failed segments at
  rising temperatures, which makes WER differ between identical runs. Every
  engine here fixes `temperature=0` with no fallback.
- **Every result records its provenance**: git commit, platform, Python version,
  and the exact normalization stages applied.
- **Transcription is cached** per model and utterance. Changing a normalization
  rule and rescoring an entire benchmark takes seconds instead of re-running
  hours of inference, and the cached transcripts can be rescored long after the
  audio is gone.

## Inspecting normalization

Normalization decides what counts as an error, so it is directly inspectable:

```bash
wieb normalize "The fees are Rs. 2,50,000 per semester."
```

```
the fees are two lakh fifty thousand rupees per semester
```

Pass `--raw` to disable every stage, or flip individual stages in a config to
measure how much of a model's error rate is formatting rather than recognition.

## Results

### Run 1: EdAcc, Indian English against native US and UK speakers (Dec 2026)

[EdAcc](https://groups.inf.ed.ac.uk/edacc/) (University of Edinburgh, CC-BY-SA
4.0) is conversational English recorded over Zoom, with every speaker's accent
labelled by a linguist. It includes five Indian English speakers and native US
and Southern British speakers recorded the same way. That allows a direct
comparison under identical conditions, rather than an Indian-English number
next to someone else's American benchmark.

250 utterances per group, spread evenly across speakers, 3 to 30 s long, with
cross-talk segments removed. Whisper runs on CPU through `faster-whisper`
(int8, greedy decoding). Full tables: [`results/edacc/analysis.md`](results/edacc/analysis.md)
(speaker-level) and [`results/edacc/report.md`](results/edacc/report.md) (standard report).

| Model | Indian English | Native US + UK | Ratio (95% CI, by speaker) | Speed (RTF, 4-core CPU) |
| --- | --- | --- | --- | --- |
| `tiny.en` | 28.4% | 30.3% | 0.94x (0.66 – 1.24) | 0.10 |
| `base.en` | 31.7% | 29.6% | 1.07x (0.69 – 1.46) | 0.15 |
| `small.en` | 20.3% | 19.5% | 1.04x (0.82 – 1.28) | 0.36 |
| `large-v3-turbo` | **15.7%** | **16.9%** | 0.93x (0.71 – 1.19) | 1.14 |

**What this shows**

1. **On this corpus there is no measurable accent gap.** Every interval spans
   1.0x. With five Indian speakers, a gap smaller than about 25% would not be
   detectable here. EdAcc's five Indian speakers are fluent conversational
   speakers in a corpus built in the UK, and only one has a first language
   recorded (Hindi). This says little about the full range of speakers in India
   or about accent by first language. That needs a corpus like Svarah, the next target.
2. **Model size matters more than accent.** Going from `base.en` to `small.en`
   cuts WER by about a third for every group, and `large-v3-turbo` takes
   another 3–5 points off, at roughly 3x the compute of `small.en` (RTF 1.14 vs
   0.36 on CPU; on a GPU it runs far faster than real time).
3. **`base.en` scores worse than `tiny.en` because of repetition loops.** On 5
   of 250 Indian clips (2%), `base.en` got stuck repeating a phrase ("i am so
   unsure i am so unsure ...") and added 307 words that were never said. Those
   five clips raise its Indian-English WER from 22.8% to 31.7%. Loops are flagged
   and counted separately in `analysis.md`. Any accent comparison that does not
   check for them is partly measuring hallucination.
4. **Sometimes the reference is wrong, not the model.** In clip
   `edacc-test-EDACC-C36-A-00005-00577` the speaker talks about sweets at
   festivals. All four models hear "it's **auspicious** in our culture", while
   the corpus transcript reads "it is **the specials** in our culture". This is
   most likely a transcriber unfamiliar with a common Indian English word, and it
   is scored as Whisper's error. Human references carry their own accent bias.
5. **Most remaining errors are deletions of disfluencies.** EdAcc transcripts are
   verbatim ("so tha that is that is", "in in our case") and Whisper tidies
   them up. For `small.en`, deletions outnumber substitutions in every group.
6. **On conversational speech, normalization is mostly filler removal.** Full
   normalization removes 1–2.8 points of WER. Measured stage by stage, filler
   removal ("uh", "um") accounts for 0.9–2.1 points of that, number expansion
   about 0.3–0.4, and the lakh/crore and rupee stages contribute **0.00** because
   nobody in these conversations mentions money. Those stages exist for read,
   financial and news speech, which is the case EdAcc doesn't test.

Reproduce it:

```bash
python scripts/prepare_edacc.py --parquet-dir /path/to/edacc/data --out data/edacc
wieb run --config configs/edacc.yaml
python scripts/analyze_speakers.py results/edacc/run.json > results/edacc/analysis.md
```

If you run the benchmark on a corpus you can share, [open a PR](CONTRIBUTING.md)
with your config and `results/` directory.

## Project layout

```
src/wieb/
  normalize.py   Indian-English text normalization (lakh/crore, rupees, spelling)
  metrics.py     WER/CER with edit-distance alignment and bootstrap intervals
  manifest.py    Dataset manifests: schema, validation, provenance
  engines/       Pluggable backends (openai-whisper, faster-whisper, replay)
  runner.py      Execution with per-utterance caching
  report.py      Markdown reporting
  cli.py         The `wieb` command
scripts/
  prepare_edacc.py      Build a manifest from the EdAcc corpus
  analyze_speakers.py   Speaker-bootstrap accent gap, loop detection, per-speaker WER
```

## Development

```bash
pip install -e ".[dev]"
```

```bash
pytest
```

```bash
ruff check .
```

The scoring path has no dependencies beyond the standard library. Edit distance
and the metrics are implemented directly rather than pulled from `jiwer`, so the
test suite runs in seconds without any model stack installed.

## Contributing

Accent coverage is the bottleneck, and contributions of labelled samples,
normalization rules for phenomena this misses, or additional engines are all
welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

[MIT](LICENSE). The licence covers this code only. Audio corpora carry their own
terms, recorded per-clip in each manifest.

The EdAcc transcripts in `data/edacc/` and the transcripts inside
`results/edacc/run.json` come from EdAcc (Sanabria et al., ICASSP 2023) and stay
under [CC-BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
