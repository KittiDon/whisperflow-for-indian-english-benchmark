## What this changes

<!-- One or two sentences. -->

## Why

<!-- What was wrong, or what this makes possible. -->

## How it was verified

<!-- Commands you ran, and what they showed. -->

```
pytest
ruff check .
```

## Checklist

- [ ] `pytest` and `ruff check .` pass
- [ ] New behaviour has a test
- [ ] No audio files are committed

<!-- If this changes scoring or normalization: -->

- [ ] Scoring change — I have stated below which previously published results move, and by how much

<!-- If this adds samples: -->

- [ ] Every clip records its `source` and `licence`, and speakers consented to redistribution
- [ ] `wieb validate <manifest>` passes
