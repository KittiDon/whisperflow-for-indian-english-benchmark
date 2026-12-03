# Adding samples

Accent coverage is the bottleneck of this project. The harness, scoring, and
reporting are done; what is missing is accent-labelled Indian English audio
with redistribution terms clear enough to publish results against.

This document covers how to build a manifest, how to label accents so numbers
stay comparable, and which public corpora are worth starting from.

## Audio is never committed

Corpora carry their own licences, and re-hosting clips inside this repository
would break most of them. Manifests reference **local paths**, and `.gitignore`
excludes audio formats by default.

What gets committed is the manifest, the config, and the results. That is enough
for someone with the same corpus to reproduce a number, and enough for everyone
else to see exactly what was measured.

## Manifest format

One JSON object per line (JSONL):

```json
{"id": "cv-in-0001", "audio": "audio/cv-in-0001.wav", "reference": "please send the documents by friday", "accent": "tamil", "region": "south", "speaker_id": "spk-114", "duration_s": 3.8, "source": "common_voice_17", "licence": "CC0-1.0"}
```

### Required fields

| Field | Notes |
| --- | --- |
| `id` | Unique within the manifest. Used as the cache key, so keep it stable. |
| `audio` | Path to the clip, resolved relative to the manifest file. |
| `reference` | Human transcript. See [writing references](#writing-references). |

### Optional but strongly recommended

| Field | Default | Why it matters |
| --- | --- | --- |
| `accent` | `unknown` | The dimension the whole benchmark slices on. |
| `region` | `unknown` | Coarse geography for regional roll-ups. |
| `speaker_id` | `unknown` | Groups clips so one voice cannot dominate a result. |
| `duration_s` | — | Needed for real-time factor. |
| `source` | `unknown` | Corpus provenance. |
| `licence` | `unknown` | Recorded per clip so redistribution stays legal. |

Clips left at `accent: unknown` still contribute to the pooled WER but drop out
of the per-accent breakdown, which is the part worth having. Label them.

Validate before running. It catches missing files, malformed JSON, duplicate ids,
and missing required fields in one pass:

```bash
wieb validate data/manifests/my_manifest.jsonl
```

## Labelling accents

The `accent` label is **first language**, lowercase, English name of the
language: `hindi`, `tamil`, `telugu`, `bengali`, `marathi`, `kannada`,
`malayalam`, `gujarati`, `punjabi`, `odia`, `assamese`, `urdu`.

This is a grouping for analysis, not a linguistic claim. It works because L1
phonology is the strongest predictor of which English phonemes get substituted
(retroflex stops, the /v/–/w/ merger, vowel length, syllable-timed rhythm), and
those substitutions are what the model actually trips on.

Rules that keep labels comparable:

- **Label the speaker's first language, not the state they live in.** A Tamil
  L1 speaker living in Delhi is `tamil`.
- **Do not guess.** If the corpus does not record L1 and you cannot ask, use
  `unknown` rather than inferring from a name or a place. A wrong label is
  worse than a missing one, because it moves a per-accent number in a direction
  nobody can audit.
- **One label per clip.** Multilingual speakers get their dominant L1.
- **Use `region` for the coarse roll-up**: `north`, `south`, `east`, `west`,
  `northeast`, `central`.

### Sample counts

Aim for **at least 30 utterances and 5 distinct speakers per accent** before
reporting a per-accent number, and report the count next to it either way. A
per-accent WER over four clips from one speaker measures that speaker, not the
accent.

Speaker diversity matters more than clip count: 50 clips from two speakers is a
worse estimate than 30 clips from ten, which is what `speaker_id` is for.

## Writing references

The reference is ground truth, and the normalizer folds away formatting, so
reference style matters less than reference *accuracy*. Consistency still helps.

- Transcribe **what was said**, including grammatical constructions specific to
  Indian English. Do not silently correct "I am having two brothers". That is the
  speaker's utterance, and the model should be scored on transcribing it.
- Do not transcribe disfluencies you do not want scored. The `remove_fillers`
  stage strips `um`/`uh` from both sides, so they are harmless either way.
- Numbers, currency, and British/American spelling are all normalized. Write
  them naturally.
- Mark unintelligible audio by **excluding the clip**, not by inventing a
  reference. A clip nobody can transcribe is not a model failure.
- Code-switched segments (Hindi/English mixing) are currently out of scope. The
  normalizer is English-only, and a Devanagari span will score as a total miss.
  Exclude those clips, or open an issue if you want to work on it.

## Public corpora worth starting from

Check the current licence yourself before redistributing anything. Terms change,
and the per-clip `licence` field is there so a result stays auditable.

**[Mozilla Common Voice](https://commonvoice.mozilla.org/)**. CC0. The `en`
set has a substantial India-accented slice, and clip metadata includes an
accent field. Read speech from prompts, so it is on the easy end. The cleanest
starting point because CC0 removes every redistribution question.

**[SVARAH](https://github.com/AI4Bharat/svarah)**. AI4Bharat's benchmark of
Indian-accented English, ~9.6 hours across 117 speakers from 65 districts, with
L1 labels already attached. Purpose-built for exactly this question, which
makes it the highest-value target for this repository.

The Hugging Face copy (`ai4bharat/Svarah`) is gated: you need to log in and
accept its terms before the download works.

**[EdAcc](https://groups.inf.ed.ac.uk/edacc/)**. University of Edinburgh,
CC-BY-SA 4.0, ungated on Hugging Face (`edinburghcstr/edacc`). Conversational
Zoom speech with linguist-annotated accent and L1 labels. It has only five
Indian English speakers, but it also has native US and Southern British
speakers recorded the same way, so it measures the *gap* rather than an
isolated number. This is the corpus behind the published results;
`scripts/prepare_edacc.py` builds the manifest.

**[IndicVoices](https://ai4bharat.github.io/indicvoices/)**. AI4Bharat,
spontaneous and conversational speech across many Indian languages, including
English segments. Harder and more realistic than read prompts.

**[NPTEL lectures](https://nptel.ac.in/)**. Hours of Indian-accented academic
English with transcripts. Domain-specific vocabulary and licence terms need
checking per course.

**Your own recordings**, with informed consent, and with the consent terms
recorded in the `licence` field. Do not add audio of people who did not agree
to it being used this way.

## Contributing results back

If you run the benchmark on a corpus you can share, open a PR with:

- the config you ran,
- the `results/` directory (`run.json` and `report.md`),
- the manifest, if its licence allows it, or otherwise a description of the
  corpus and how to obtain it.

Results without a reproducible config cannot be checked and will not be merged.
See [CONTRIBUTING.md](../CONTRIBUTING.md).
