"""Text normalization for English ASR evaluation, tuned for Indian English.

Word error rate is only meaningful if reference and hypothesis are written the
same way. Whisper emits "Rs. 2,50,000", a human annotator writes "two lakh fifty
thousand rupees", and a naive scorer calls that five substitutions. None of those
are recognition errors, so this module folds both sides into one canonical form
before scoring.

Three normalizations here matter specifically for Indian English:

* Indian digit grouping and the lakh/crore scale, which Western number
  formatters get wrong (``2,50,000`` is 250000, not 25000).
* British spellings, which Indian writing uses and Whisper often does not.
* Rupee notation in its many forms (``₹``, ``Rs.``, ``INR``).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

__all__ = ["Normalizer", "NormalizerConfig", "normalize"]

FILLERS = frozenset(
    {"uh", "um", "erm", "hmm", "mm", "mhm", "uhh", "umm", "huh", "ah", "eh"}
)

CONTRACTIONS = {
    "ain't": "is not",
    "aren't": "are not",
    "can't": "cannot",
    "couldn't": "could not",
    "didn't": "did not",
    "doesn't": "does not",
    "don't": "do not",
    "hadn't": "had not",
    "hasn't": "has not",
    "haven't": "have not",
    "he'd": "he would",
    "he'll": "he will",
    "he's": "he is",
    "i'd": "i would",
    "i'll": "i will",
    "i'm": "i am",
    "i've": "i have",
    "isn't": "is not",
    "it'd": "it would",
    "it'll": "it will",
    "it's": "it is",
    "let's": "let us",
    "mustn't": "must not",
    "shan't": "shall not",
    "she'd": "she would",
    "she'll": "she will",
    "she's": "she is",
    "shouldn't": "should not",
    "that's": "that is",
    "there's": "there is",
    "they'd": "they would",
    "they'll": "they will",
    "they're": "they are",
    "they've": "they have",
    "wasn't": "was not",
    "we'd": "we would",
    "we'll": "we will",
    "we're": "we are",
    "we've": "we have",
    "weren't": "were not",
    "what's": "what is",
    "won't": "will not",
    "wouldn't": "would not",
    "you'd": "you would",
    "you'll": "you will",
    "you're": "you are",
    "you've": "you have",
}

# British -> American. Indian English writing follows British convention while
# Whisper's training data skews American, so this collapses a systematic
# mismatch that is orthographic rather than acoustic.
SPELLING = {
    "aluminium": "aluminum",
    "analyse": "analyze",
    "analysed": "analyzed",
    "behaviour": "behavior",
    "cancelled": "canceled",
    "catalogue": "catalog",
    "centre": "center",
    "cheque": "check",
    "colour": "color",
    "coloured": "colored",
    "defence": "defense",
    "dialogue": "dialog",
    "enrolment": "enrollment",
    "favour": "favor",
    "favourite": "favorite",
    "fibre": "fiber",
    "flavour": "flavor",
    "fulfil": "fulfill",
    "grey": "gray",
    "harbour": "harbor",
    "honour": "honor",
    "humour": "humor",
    "jewellery": "jewelry",
    "judgement": "judgment",
    "kilometre": "kilometer",
    "kilometres": "kilometers",
    "labour": "labor",
    "licence": "license",
    "litre": "liter",
    "litres": "liters",
    "metre": "meter",
    "metres": "meters",
    "neighbour": "neighbor",
    "organisation": "organization",
    "organise": "organize",
    "organised": "organized",
    "practise": "practice",
    "programme": "program",
    "realise": "realize",
    "realised": "realized",
    "recognise": "recognize",
    "recognised": "recognized",
    "rumour": "rumor",
    "savour": "savor",
    "theatre": "theater",
    "travelled": "traveled",
    "travelling": "traveling",
    "tyre": "tire",
    "vapour": "vapor",
}

# Rupee notation collapses to the spoken word so "₹500", "Rs 500" and
# "500 rupees" all score identically.
_CURRENCY_RE = re.compile(r"(?:₹|\brs\b\.?|\binr\b)\s*(\d+)", flags=re.IGNORECASE)
_TRAILING_RUPEE_RE = re.compile(r"\b(?:rupees|rupee)\b", flags=re.IGNORECASE)

# Thousands separators, Western (1,500) or Indian (2,50,000). Must be removed
# before punctuation stripping, which would otherwise split one number into
# several tokens.
_GROUPED_DIGITS_RE = re.compile(r"\b\d{1,3}(?:,\d{2,3})+\b")

_ONES = [
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight",
    "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
    "sixteen", "seventeen", "eighteen", "nineteen",
]
_TENS = [
    "", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy",
    "eighty", "ninety",
]


def _under_thousand(n: int) -> list[str]:
    words: list[str] = []
    if n >= 100:
        words += [_ONES[n // 100], "hundred"]
        n %= 100
    if n >= 20:
        words.append(_TENS[n // 10])
        n %= 10
        if n:
            words.append(_ONES[n])
    elif n:
        words.append(_ONES[n])
    return words


def int_to_words(n: int, indian_scale: bool = True) -> str:
    """Spell out a non-negative integer.

    With ``indian_scale`` the lakh/crore system is used, matching how Indian
    speakers actually say large numbers: 250000 becomes "two lakh fifty
    thousand" rather than "two hundred fifty thousand".
    """
    if n < 0:
        return "minus " + int_to_words(-n, indian_scale)
    if n == 0:
        return "zero"

    words: list[str] = []
    if indian_scale:
        scales = [(10_000_000, "crore"), (100_000, "lakh"), (1_000, "thousand")]
    else:
        scales = [
            (1_000_000_000, "billion"),
            (1_000_000, "million"),
            (1_000, "thousand"),
        ]

    for value, name in scales:
        if n >= value:
            count = n // value
            n %= value
            # Counts above a crore recurse so 12,00,00,000 reads
            # "twelve crore" rather than overflowing the scale table.
            chunk = (
                int_to_words(count, indian_scale).split()
                if count > 999
                else _under_thousand(count)
            )
            words += chunk + [name]
    if n:
        words += _under_thousand(n)
    return " ".join(words)


def _strip_digit_grouping(text: str) -> str:
    """Remove thousands separators from every grouped number in ``text``."""
    return _GROUPED_DIGITS_RE.sub(lambda match: match.group(0).replace(",", ""), text)


@dataclass(frozen=True)
class NormalizerConfig:
    """Toggles for each normalization stage.

    Defaults are the scoring profile used for the headline numbers in this
    benchmark. Turn stages off to measure how much of a model's error rate is
    formatting rather than recognition.
    """

    lowercase: bool = True
    strip_punctuation: bool = True
    expand_contractions: bool = True
    expand_numbers: bool = True
    indian_scale: bool = True
    normalize_currency: bool = True
    unify_spelling: bool = True
    remove_fillers: bool = True

    @classmethod
    def raw(cls) -> NormalizerConfig:
        """Every stage disabled: scores text exactly as produced."""
        return cls(
            lowercase=False,
            strip_punctuation=False,
            expand_contractions=False,
            expand_numbers=False,
            indian_scale=False,
            normalize_currency=False,
            unify_spelling=False,
            remove_fillers=False,
        )


class Normalizer:
    """Folds transcripts into a canonical form for fair comparison.

    The same instance must be applied to both reference and hypothesis; scoring
    text normalized under different configs is meaningless.
    """

    def __init__(self, config: NormalizerConfig | None = None) -> None:
        self.config = config or NormalizerConfig()

    def __call__(self, text: str) -> str:
        return self.normalize(text)

    def normalize(self, text: str) -> str:
        cfg = self.config
        if not text:
            return ""

        text = unicodedata.normalize("NFKC", text)
        # Curly quotes and dashes would otherwise survive as distinct tokens.
        text = text.replace("’", "'").replace("‘", "'")
        text = text.replace("“", '"').replace("”", '"')
        text = re.sub(r"[–—]", " ", text)

        if cfg.lowercase:
            text = text.lower()

        # Ordering below is load-bearing. Digit grouping goes first, because
        # stripping punctuation later would turn "2,50,000" into three separate
        # numbers; currency follows, so its digits are already ungrouped.
        if cfg.expand_numbers:
            text = _strip_digit_grouping(text)

        if cfg.normalize_currency:
            text = _CURRENCY_RE.sub(lambda m: f"{m.group(1)} rupees", text)
            text = _TRAILING_RUPEE_RE.sub("rupees", text)

        if cfg.expand_contractions:
            text = re.sub(
                r"\b[a-z]+'[a-z]+\b",
                lambda m: CONTRACTIONS.get(m.group(0), m.group(0)),
                text,
            )

        if cfg.strip_punctuation:
            # Hyphens and slashes become spaces so "e-mail" splits into tokens
            # rather than fusing; everything else is dropped outright.
            text = re.sub(r"[-/]", " ", text)
            text = re.sub(r"[^\w\s']", " ", text)
            text = text.replace("'", "")

        tokens = text.split()
        out: list[str] = []
        for token in tokens:
            if cfg.remove_fillers and token in FILLERS:
                continue
            if cfg.expand_numbers and token.isdigit():
                out += int_to_words(int(token), cfg.indian_scale).split()
                continue
            if cfg.unify_spelling:
                token = SPELLING.get(token, token)
            out.append(token)

        return " ".join(out)


def normalize(text: str, config: NormalizerConfig | None = None) -> str:
    """Convenience wrapper for one-off normalization."""
    return Normalizer(config).normalize(text)
