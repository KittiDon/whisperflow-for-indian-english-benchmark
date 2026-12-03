"""Build a wieb manifest from EdAcc (Edinburgh International Accents of English).

EdAcc is a CC-BY-SA 4.0 corpus of conversational English with each speaker's
accent and first language labelled by a linguist. It contains a small number of
Indian English speakers and, crucially, native US and Southern British speakers
recorded under the same conditions (Zoom calls, same transcribers). That makes
it possible to put a number on the *gap*, not just the Indian-English WER.

Usage:

    python scripts/prepare_edacc.py --parquet-dir /path/to/edacc/data --out data/edacc

The parquet shards are at https://huggingface.co/datasets/edinburghcstr/edacc
(no login needed). Audio is written to ``<out>/audio/`` which is git-ignored;
only the manifest is meant to be committed.

Selection rules, applied identically to every group:

* Speakers are grouped by EdAcc's linguist-annotated ``accent`` field:
  ``Indian English`` -> ``indian_english``; ``Mainstream US English`` with L1
  ``Mainstream US English`` -> ``us_english``; ``Southern British English``
  with L1 ``Southern British English`` -> ``southern_british``. Baselines are
  restricted to native speakers so they are a true L1 reference.
* Annotation tags such as ``<LAUGH>`` are removed from references.
* Utterances tagged ``<OVERLAP>``, ``<DTMF>`` or ``<NO-SPEECH>`` are dropped:
  cross-talk and keypad tones penalise the model for audio problems, not accent.
* Utterances with fewer than ``--min-words`` words after cleaning are dropped,
  because one-word backchannels ("yeah", "okay") are dominated by
  segmentation noise.
* Utterances longer than ``--max-seconds`` (default 30, Whisper's native
  window) are dropped. Longer clips go through long-form chunking, which adds
  segmentation error unrelated to accent, and a handful of multi-minute
  monologues would otherwise dominate their speaker's pooled WER.
"""

from __future__ import annotations

import argparse
import glob
import io
import json
import re
from collections import Counter
from pathlib import Path

GROUPS = {
    ("Indian English", None): ("indian_english", "india"),
    ("Mainstream US English", "Mainstream US English"): ("us_english", "usa"),
    ("Southern British English", "Southern British English"): ("southern_british", "uk"),
}
DROP_TAGS = ("<OVERLAP>", "<DTMF>", "<NO-SPEECH>")
TAG = re.compile(r"<[^>]+>")


def classify(accent: str, l1: str) -> tuple[str, str] | None:
    if (accent, None) in GROUPS:
        return GROUPS[(accent, None)]
    return GROUPS.get((accent, l1))


def clean(text: str) -> str | None:
    if any(tag in text for tag in DROP_TAGS):
        return None
    text = TAG.sub(" ", text)
    return " ".join(text.split()).lower()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--parquet-dir", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--min-words", type=int, default=3)
    parser.add_argument("--max-seconds", type=float, default=30.0)
    parser.add_argument(
        "--per-group",
        type=int,
        default=250,
        help="also write manifest-balanced.jsonl with this many utterances per accent (0 to skip)",
    )
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    import pyarrow.parquet as pq
    import soundfile as sf

    audio_dir = args.out / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    columns = ["speaker", "text", "accent", "l1", "audio"]
    records = []
    kept = Counter()
    dropped = Counter()

    for shard in sorted(glob.glob(str(args.parquet_dir / "*.parquet"))):
        split = Path(shard).name.split("-")[0]
        table = pq.read_table(shard, columns=columns)
        for index, row in enumerate(table.to_pylist()):
            group = classify(row["accent"], row["l1"])
            if group is None:
                continue
            accent, region = group
            reference = clean(row["text"])
            if reference is None:
                dropped["tagged"] += 1
                continue
            if len(reference.split()) < args.min_words:
                dropped["short"] += 1
                continue

            uid = f"edacc-{split}-{row['speaker']}-{Path(shard).stem.split('-')[1]}-{index:05d}"
            wav_path = audio_dir / f"{uid}.wav"
            data, rate = sf.read(io.BytesIO(row["audio"]["bytes"]))
            if len(data) / rate > args.max_seconds:
                dropped["long"] += 1
                continue
            if not wav_path.exists():
                sf.write(wav_path, data, rate)
            records.append(
                {
                    "id": uid,
                    "audio": f"audio/{wav_path.name}",
                    "reference": reference,
                    "accent": accent,
                    "region": region,
                    "speaker_id": row["speaker"],
                    "duration_s": round(len(data) / rate, 3),
                    "source": f"edacc_{split}",
                    "licence": "CC-BY-SA-4.0",
                }
            )
            kept[accent] += 1

    records.sort(key=lambda r: r["id"])
    manifest = args.out / "manifest.jsonl"
    with manifest.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"wrote {len(records)} utterances to {manifest}")
    for accent, count in sorted(kept.items()):
        hours = sum(r["duration_s"] for r in records if r["accent"] == accent) / 3600
        speakers = len({r["speaker_id"] for r in records if r["accent"] == accent})
        print(f"  {accent:18s} {count:5d} utts  {speakers:2d} speakers  {hours:.2f} h")
    print(f"dropped: {dict(dropped)}")

    if args.per_group:
        balanced = balance(records, args.per_group, args.seed)
        path = args.out / "manifest-balanced.jsonl"
        with path.open("w", encoding="utf-8") as handle:
            for record in balanced:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(f"wrote {len(balanced)} utterances to {path}")
        for accent in sorted({r["accent"] for r in balanced}):
            subset = [r for r in balanced if r["accent"] == accent]
            per_speaker = Counter(r["speaker_id"] for r in subset)
            counts = sorted(per_speaker.values())
            print(f"  {accent:18s} {len(subset):4d} utts  per speaker {counts}")


def balance(records: list[dict], per_group: int, seed: int) -> list[dict]:
    """Sample ``per_group`` utterances per accent, spread as evenly as possible
    across that accent's speakers, so no single voice dominates a group's WER."""
    import random

    rng = random.Random(seed)
    chosen = []
    for accent in sorted({r["accent"] for r in records}):
        by_speaker: dict[str, list[dict]] = {}
        for record in records:
            if record["accent"] == accent:
                by_speaker.setdefault(record["speaker_id"], []).append(record)
        for pool in by_speaker.values():
            rng.shuffle(pool)
        # Round-robin across speakers until the quota is met or speakers run dry.
        picked: list[dict] = []
        while len(picked) < per_group and any(by_speaker.values()):
            for speaker in sorted(by_speaker):
                if by_speaker[speaker] and len(picked) < per_group:
                    picked.append(by_speaker[speaker].pop())
        chosen.extend(picked)
    return sorted(chosen, key=lambda r: r["id"])


if __name__ == "__main__":
    main()
