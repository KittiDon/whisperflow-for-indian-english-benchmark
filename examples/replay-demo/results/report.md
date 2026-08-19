# Benchmark results

- **Run:** 2026-08-17T18:44:12+00:00
- **Manifest:** `manifest.jsonl`
- **Commit:** `unknown`
- **Platform:** macOS-15.7.7-x86_64-i386-64bit
- **Python:** 3.9.6

WER and CER are corpus-level: total errors divided by total reference tokens, not the mean of per-utterance rates. RTF is median processing time per second of audio, so values below 1.00 are faster than real time.

## Overall

| Model | Utts | WER | 95% CI | CER | S / D / I | RTF |
| --- | --- | --- | --- | --- | --- | --- |
| `replay:sidecar` | 10 | 6.33% | 1.28% – 11.39% | 1.17% | 4 / 0 / 1 | 0.00 |

## WER by accent

| Accent | `replay:sidecar` |
| --- | --- |
| bengali | 10.00% |
| gujarati | 0.00% |
| hindi | 0.00% |
| kannada | 14.29% |
| malayalam | 14.29% |
| marathi | 25.00% |
| punjabi | 0.00% |
| tamil | 0.00% |
| telugu | 0.00% |

## WER by region

| Region | `replay:sidecar` |
| --- | --- |
| east | 10.00% |
| north | 0.00% |
| south | 7.14% |
| west | 13.33% |

## Hardest utterances

| Sample | Model | Accent | WER | Reference | Hypothesis |
| --- | --- | --- | --- | --- | --- |
| `demo-005` | `replay:sidecar` | marathi | 25.00% | kindly send the documents to my email address | kindly send the documents to my e mail address |
| `demo-008` | `replay:sidecar` | malayalam | 14.29% | he is my cousin brother from kochi | he is my cousin brother from kocci |
| `demo-009` | `replay:sidecar` | kannada | 14.29% | please switch off the light before leaving | please switch of the light before leaving |
| `demo-004` | `replay:sidecar` | bengali | 10.00% | the train from howrah is running late by three hours | the train from hawra is running late by three hours |

## Normalization applied

| Stage | Enabled |
| --- | --- |
| expand_contractions | yes |
| expand_numbers | yes |
| indian_scale | yes |
| lowercase | yes |
| normalize_currency | yes |
| remove_fillers | yes |
| strip_punctuation | yes |
| unify_spelling | yes |
