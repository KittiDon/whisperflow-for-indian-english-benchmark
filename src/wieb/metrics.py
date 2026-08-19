"""Error-rate metrics with edit-distance alignment.

Implemented directly rather than pulled from ``jiwer`` so the scoring path has
no dependencies, runs in CI without installing a model stack, and exposes the
substitution/deletion/insertion breakdown that explains *why* a model scores
the way it does.

Corpus scores pool errors across utterances (total errors / total reference
tokens) instead of averaging per-utterance rates. Averaging over-weights short
clips, where a single error can mean 100% WER, and is the most common way
published ASR numbers end up inflated.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

__all__ = ["Alignment", "ErrorRates", "align", "score", "corpus_score", "bootstrap_ci"]


@dataclass(frozen=True)
class Alignment:
    """Edit operations turning a reference token sequence into a hypothesis."""

    hits: int
    substitutions: int
    deletions: int
    insertions: int

    @property
    def errors(self) -> int:
        return self.substitutions + self.deletions + self.insertions

    @property
    def reference_length(self) -> int:
        return self.hits + self.substitutions + self.deletions

    def __add__(self, other: Alignment) -> Alignment:
        return Alignment(
            hits=self.hits + other.hits,
            substitutions=self.substitutions + other.substitutions,
            deletions=self.deletions + other.deletions,
            insertions=self.insertions + other.insertions,
        )


def align(reference: list[str], hypothesis: list[str]) -> Alignment:
    """Count edit operations via Levenshtein distance with backtrace.

    Runs in O(len(reference) x len(hypothesis)) time and O(len(hypothesis))
    space for the cost table, keeping a full backpointer matrix so the operation
    mix can be recovered. Utterance-length inputs make this cheap.
    """
    n, m = len(reference), len(hypothesis)
    if n == 0:
        return Alignment(hits=0, substitutions=0, deletions=0, insertions=m)
    if m == 0:
        return Alignment(hits=0, substitutions=0, deletions=n, insertions=0)

    # ops[i][j] records how cell (i, j) was reached: 'h' hit, 's' substitution,
    # 'd' deletion (reference token unmatched), 'i' insertion.
    cost = list(range(m + 1))
    ops: list[list[str]] = [["i"] * (m + 1) for _ in range(n + 1)]
    for j in range(m + 1):
        ops[0][j] = "i"
    for i in range(n + 1):
        ops[i][0] = "d"
    ops[0][0] = ""

    for i in range(1, n + 1):
        previous, cost[0] = cost[0], i
        for j in range(1, m + 1):
            if reference[i - 1] == hypothesis[j - 1]:
                candidates = (previous, "h")
            else:
                candidates = (previous + 1, "s")
            deletion = (cost[j] + 1, "d")
            insertion = (cost[j - 1] + 1, "i")
            best = min(candidates, deletion, insertion, key=lambda pair: pair[0])
            previous, cost[j] = cost[j], best[0]
            ops[i][j] = best[1]

    hits = substitutions = deletions = insertions = 0
    i, j = n, m
    while i > 0 or j > 0:
        op = ops[i][j]
        if op == "h":
            hits += 1
            i, j = i - 1, j - 1
        elif op == "s":
            substitutions += 1
            i, j = i - 1, j - 1
        elif op == "d":
            deletions += 1
            i -= 1
        else:
            insertions += 1
            j -= 1

    return Alignment(hits, substitutions, deletions, insertions)


@dataclass(frozen=True)
class ErrorRates:
    """WER and CER plus the alignment they were derived from."""

    wer: float
    cer: float
    alignment: Alignment = field(compare=False)

    @property
    def accuracy(self) -> float:
        """Word accuracy, clamped at zero.

        Insertions can push WER above 1.0, which would otherwise yield a
        negative accuracy that reads as a bug in a results table.
        """
        return max(0.0, 1.0 - self.wer)


def _rate(alignment: Alignment) -> float:
    if alignment.reference_length == 0:
        # An empty reference has no errors to make unless the model spoke
        # anyway, in which case every emitted token is an insertion.
        return 1.0 if alignment.insertions else 0.0
    return alignment.errors / alignment.reference_length


def score(reference: str, hypothesis: str) -> ErrorRates:
    """Score one already-normalized reference/hypothesis pair."""
    word_alignment = align(reference.split(), hypothesis.split())
    char_alignment = align(list(reference.replace(" ", "")), list(hypothesis.replace(" ", "")))
    return ErrorRates(
        wer=_rate(word_alignment),
        cer=_rate(char_alignment),
        alignment=word_alignment,
    )


def corpus_score(pairs: list[tuple[str, str]]) -> ErrorRates:
    """Pool errors across a corpus of (reference, hypothesis) pairs."""
    word_total = Alignment(0, 0, 0, 0)
    char_total = Alignment(0, 0, 0, 0)
    for reference, hypothesis in pairs:
        word_total = word_total + align(reference.split(), hypothesis.split())
        char_total = char_total + align(
            list(reference.replace(" ", "")), list(hypothesis.replace(" ", ""))
        )
    return ErrorRates(wer=_rate(word_total), cer=_rate(char_total), alignment=word_total)


def bootstrap_ci(
    pairs: list[tuple[str, str]],
    confidence: float = 0.95,
    iterations: int = 1000,
    seed: int = 0,
) -> tuple[float, float]:
    """Bootstrap a confidence interval for corpus WER.

    Accent benchmarks run on small sample sets, where a 2-point WER gap between
    two models is often noise. Resampling utterances with replacement gives an
    interval that says whether a difference is worth reporting.
    """
    if not pairs:
        return (0.0, 0.0)

    rng = random.Random(seed)
    alignments = [align(reference.split(), hypothesis.split()) for reference, hypothesis in pairs]
    samples: list[float] = []
    size = len(alignments)
    for _ in range(iterations):
        total = Alignment(0, 0, 0, 0)
        for _ in range(size):
            total = total + alignments[rng.randrange(size)]
        samples.append(_rate(total))

    samples.sort()
    tail = (1.0 - confidence) / 2.0
    low = samples[int(tail * (len(samples) - 1))]
    high = samples[int((1.0 - tail) * (len(samples) - 1))]
    return (low, high)
