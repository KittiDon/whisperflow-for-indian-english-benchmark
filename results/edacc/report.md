# Benchmark results

- **Run:** 2026-12-03T21:43:37+00:00
- **Manifest:** `manifest-balanced.jsonl`
- **Commit:** `e3b3388`
- **Platform:** Linux-6.18.44-fc-v1157-x86_64-with-glibc2.39
- **Python:** 3.13.18

WER and CER are corpus-level: total errors divided by total reference tokens, not the mean of per-utterance rates. RTF is median processing time per second of audio, so values below 1.00 are faster than real time.

## Overall

| Model | Utts | WER | 95% CI | CER | S / D / I | RTF |
| --- | --- | --- | --- | --- | --- | --- |
| `faster-whisper:large-v3-turbo` | 750 | 16.55% | 15.44% – 17.70% | 12.25% | 699 / 1252 / 231 | 1.14 |
| `faster-whisper:small.en` | 750 | 19.74% | 18.46% – 21.00% | 14.58% | 937 / 1410 / 256 | 0.36 |
| `faster-whisper:tiny.en` | 750 | 29.78% | 26.94% – 33.49% | 21.39% | 1897 / 1370 / 660 | 0.10 |
| `faster-whisper:base.en` | 750 | 30.17% | 25.79% – 35.53% | 24.08% | 1470 / 1336 / 1172 | 0.15 |

## WER by accent

| Accent | `faster-whisper:tiny.en` | `faster-whisper:base.en` | `faster-whisper:small.en` | `faster-whisper:large-v3-turbo` |
| --- | --- | --- | --- | --- |
| indian_english | 28.42% | 31.67% | 20.27% | 15.73% |
| southern_british | 33.31% | 31.76% | 19.13% | 16.56% |
| us_english | 26.67% | 26.97% | 20.03% | 17.23% |

## WER by region

| Region | `faster-whisper:tiny.en` | `faster-whisper:base.en` | `faster-whisper:small.en` | `faster-whisper:large-v3-turbo` |
| --- | --- | --- | --- | --- |
| india | 28.42% | 31.67% | 20.27% | 15.73% |
| uk | 33.31% | 31.76% | 19.13% | 16.56% |
| usa | 26.67% | 26.97% | 20.03% | 17.23% |

## Hardest utterances

| Sample | Model | Accent | WER | Reference | Hypothesis |
| --- | --- | --- | --- | --- | --- |
| `edacc-validation-EDACC-C32-A-00003-00264` | `faster-whisper:base.en` | southern_british | 2775.00% | tiktok is a good way to entertain myself | so the two of the two of the two of the two of the two of th |
| `edacc-test-EDACC-C42-B-00007-00137` | `faster-whisper:tiny.en` | southern_british | 2400.00% | it is getting very loud now | i am sorry i have some time that is an interesting thing i a |
| `edacc-validation-EDACC-C09-A-00000-00735` | `faster-whisper:base.en` | indian_english | 2125.00% | i finished it like | i am finished they are played i am finished they are played  |
| `edacc-validation-EDACC-C06-B-00000-00137` | `faster-whisper:base.en` | us_english | 1933.33% | i love it | thank you thank you thank you thank you thank you thank you  |
| `edacc-validation-EDACC-C11-B-00000-01044` | `faster-whisper:base.en` | southern_british | 1500.00% | surprising considering how you are like now | i am not even going to be like i am not going to be like i a |
| `edacc-validation-EDACC-C33-A-00003-00857` | `faster-whisper:tiny.en` | southern_british | 1244.44% | not necessarily some people just do it themselves and | no no no no no no no no no no no no no no no no no no no no  |
| `edacc-test-EDACC-C05-B-00001-00197` | `faster-whisper:base.en` | indian_english | 1160.00% | do it it is a once in a lifetime opportunity | i am so unsure i am so unsure i am so unsure i am so unsure  |
| `edacc-validation-EDACC-C09-B-00000-00566` | `faster-whisper:base.en` | indian_english | 933.33% | oh my god that is just | oh my god short left short left short left short left short  |
| `edacc-test-EDACC-C42-B-00007-00137` | `faster-whisper:base.en` | southern_british | 850.00% | it is getting very loud now | i also thought that is an interesting question hello yes yes |
| `edacc-test-EDACC-C05-B-00001-00063` | `faster-whisper:base.en` | indian_english | 566.67% | right here in edinburgh you mean | yeah and it right yeah and it right yeah and it right yeah y |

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
