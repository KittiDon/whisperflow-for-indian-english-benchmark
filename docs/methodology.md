# Methodology

How a number in `results/report.md` is produced, and what it does and does not
claim.

## The short version

1. Audio and human references are read from a [manifest](adding-samples.md).
2. An engine transcribes each clip with greedy decoding.
3. Reference and hypothesis both pass through the **same** normalizer.
4. Errors are counted by edit-distance alignment and pooled across the corpus.
5. Confidence intervals come from bootstrap resampling over utterances.

Steps 3 and 4 are where most ASR benchmarks quietly differ from each other, so
they are spelled out below.

## Normalization

Normalization decides what counts as an error. Scoring Indian-accented English
with a normalizer built for American English punishes the model for formatting
rather than recognition. `Rs. 2,50,000` against "two lakh fifty thousand
rupees" scores 100% WER while being a perfect transcription.

Both reference and hypothesis pass through one `Normalizer` instance. Applying
different normalization to each side is a scoring bug, not a configuration
choice, and the API makes the shared instance the only path.

The default profile enables every stage:

| Stage | Effect |
| --- | --- |
| `lowercase` | Case is not a recognition signal here. |
| `strip_punctuation` | Whisper punctuates; most reference transcripts do not. |
| `expand_contractions` | `I'll` → `i will`. |
| `expand_numbers` | Digits → words, so `10` and `ten` agree. |
| `indian_scale` | `2,50,000` → two lakh fifty thousand, not 25,000. |
| `normalize_currency` | `₹500`, `Rs. 500`, `INR 500` → five hundred rupees. |
| `unify_spelling` | British ↔ American: *colour/color*, *centre/center*. |
| `remove_fillers` | `um`, `uh`, and similar hesitation tokens. |

Two stages carry the Indian-English specificity:

**Indian digit grouping.** Western parsers read `2,50,000` right-to-left in
groups of three and produce 250,000 by accident or 25,000 by mistake. The
lakh/crore scale groups as `2,50,000` = 2×100,000 + 50,000. `int_to_words`
implements the Indian scale directly and `indian_scale=False` falls back to the
Western one, so the two conventions can be compared on the same corpus.

**British spelling.** Indian English writes *colour*, *centre*, *organise*.
Whisper, trained predominantly on American text, writes *color*, *center*,
*organize*. That is an orthographic mismatch between two correct spellings, not
a mishearing, and folding them together is the only way the remaining error
signal means anything.

### Measuring the normalizer's own effect

Every stage is a toggle, so the benchmark can measure how much of a model's
error rate is formatting:

```bash
wieb normalize "The fees are Rs. 2,50,000 per semester."
```

```bash
wieb normalize --raw "The fees are Rs. 2,50,000 per semester."
```

Running a config with stages disabled and diffing the WER attributes error to
formatting versus recognition. Report both numbers when the gap is large. A
single normalized WER hides the fact that a model may be transcribing correctly
and formatting differently.

## Metrics

**WER and CER are pooled, not averaged.** Total errors over total reference
tokens across the whole corpus:

```
WER = (S + D + I) / N_reference_tokens
```

The common alternative, computing per-utterance WER and taking the mean, weights
a three-word clip the same as a thirty-word one. Because short utterances have
higher variance and rounder error rates, that choice inflates or deflates the
headline number depending on corpus composition, and makes two papers' numbers
incomparable. This benchmark always pools.

**Substitutions, deletions, and insertions are reported separately.** A model
that drops audio and a model that hallucinates text can post the same WER while
failing in opposite ways. Deletion-heavy output usually means the model gave up
on a segment; insertion-heavy output usually means it looped or invented
context. The split is diagnostic and belongs in the report.

**Alignment is Levenshtein over tokens**, implemented directly rather than
pulled from `jiwer`, so the scoring path has no dependency beyond the standard
library and the test suite runs without a model stack installed.

**Confidence intervals are bootstrap, 95%, resampled over utterances.** A
two-point WER gap between two models on a few hundred clips is frequently
noise. The interval is reported next to every headline number so that gap can
be checked before anyone reports it as a finding. Utterances are the resampling
unit; if a corpus is dominated by a handful of speakers, note that the interval
understates uncertainty about *speakers* even when it is correct about
utterances.

**Real-time factor** is inference time over audio duration, recorded because
the accuracy/speed trade-off decides what is deployable. RTF is hardware- and
runtime-dependent and is not comparable across machines. It is only meaningful
between engines measured on the same box, which is why provenance records the
platform.

## Slicing by accent and region

The point of the exercise is not a single number. Every result is broken down
by the `accent` and `region` labels carried in the manifest, because the
interesting finding is *variance*. A model can post a respectable pooled WER
while failing badly on one first-language background.

Read per-accent numbers with the sample count next to them. A 25% WER on four
utterances is not a finding.

## Reproducibility

**Greedy decoding is pinned.** Whisper's default decoding retries failed
segments at rising temperatures, which makes two identical runs return
different WER. Every engine here fixes `temperature=0` with fallback disabled.
Runs are still not bit-identical across GPU/CPU or library versions, which is
why provenance is recorded rather than assumed.

**Runs are config files, not command-line flags.** The config is the unit of
reproduction and is meant to be committed next to the results it produced.

**Every result records provenance**: git commit, platform, Python version,
engine and model identifiers, and the exact normalization stages applied. A
number in `run.json` can be traced to the code and settings that produced it.

**Transcription is cached** per model and utterance, keyed on the audio and the
engine. Changing a normalization rule and rescoring the entire benchmark takes
seconds instead of re-running hours of inference, and cached transcripts can be
rescored long after the audio is no longer available. The cache is not
committed, being reproducible from audio and too large to version.

## Engines

The same weights score differently under different runtimes, so "Whisper
large-v3" alone does not identify a result. Both the PyTorch reference
implementation (`openai-whisper`) and the CTranslate2 reimplementation
(`faster-whisper`) are supported, and reports name the engine alongside the
model.

A third `replay` engine reads canned transcripts from disk. It exists so the
full pipeline (manifest, scoring, reporting) can be exercised in tests and in the
quickstart without a GPU or a multi-gigabyte download. Numbers produced by
`replay` describe the fixture, not Whisper, and the demo says so.

## What this benchmark does not claim

- **It is not a measure of Whisper's quality in absolute terms.** It measures
  Whisper against a specific corpus under a specific normalization profile.
- **Accent labels are coarse.** A single `tamil` label covers wide variation in
  proficiency, register, and speed. It is a grouping for analysis, not a
  linguistic claim.
- **Corpus bias carries through.** Read speech from Common Voice is easier than
  spontaneous conversational speech. A WER measured on read prompts does not
  predict call-centre audio.
- **No headline Whisper numbers are published yet.** The harness is complete
  and tested; accent-labelled audio with clear redistribution terms is the
  missing piece, and filling the table with numbers from a corpus nobody can
  check would defeat the purpose.
