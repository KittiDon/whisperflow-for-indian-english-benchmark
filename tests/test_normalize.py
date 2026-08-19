"""Normalization tests.

These encode the claim the benchmark rests on: that a formatting difference
between reference and hypothesis is not counted as a recognition error.
"""

from __future__ import annotations

import pytest

from wieb.normalize import Normalizer, NormalizerConfig, int_to_words, normalize


@pytest.mark.parametrize(
    ("number", "expected"),
    [
        (0, "zero"),
        (7, "seven"),
        (15, "fifteen"),
        (42, "forty two"),
        (100, "one hundred"),
        (250, "two hundred fifty"),
        (1000, "one thousand"),
        (100000, "one lakh"),
        (250000, "two lakh fifty thousand"),
        (10000000, "one crore"),
        (12500000, "one crore twenty five lakh"),
    ],
)
def test_int_to_words_indian_scale(number, expected):
    assert int_to_words(number, indian_scale=True) == expected


def test_int_to_words_western_scale_differs():
    assert int_to_words(250000, indian_scale=False) == "two hundred fifty thousand"


def test_int_to_words_above_a_crore_recurses():
    assert int_to_words(120000000, indian_scale=True) == "twelve crore"


def test_indian_digit_grouping_is_not_misread():
    # 2,50,000 is two lakh fifty thousand; a Western parser reads 25,000.
    assert normalize("2,50,000") == "two lakh fifty thousand"
    assert normalize("1,500") == "one thousand five hundred"


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        ("₹500", "500 rupees"),
        ("Rs. 500", "five hundred rupees"),
        ("Rs 500", "500 rupees"),
        ("INR 500", "five hundred rupees"),
    ],
)
def test_currency_forms_collapse_together(written, spoken):
    assert normalize(written) == normalize(spoken)


def test_british_and_american_spellings_score_as_equal():
    assert normalize("the colour of our neighbourhood centre") == normalize(
        "the color of our neighbourhood center"
    )


def test_contractions_expand():
    assert normalize("I don't think it's ready") == normalize("I do not think it is ready")


def test_fillers_are_dropped():
    assert normalize("um so uh the thing is hmm fine") == "so the thing is fine"


def test_punctuation_and_case_are_ignored():
    assert normalize("Hello, World!") == normalize("hello world")


def test_curly_quotes_match_straight_quotes():
    assert normalize("it’s fine") == normalize("it's fine")


def test_hyphenated_words_split_rather_than_fuse():
    assert normalize("e-mail") == "e mail"


def test_empty_input_is_empty_output():
    assert normalize("") == ""


def test_raw_config_changes_nothing_meaningful():
    raw = Normalizer(NormalizerConfig.raw())
    assert raw("Hello, World! Rs. 500") == "Hello, World! Rs. 500"


def test_stages_can_be_disabled_individually():
    keep_numbers = Normalizer(NormalizerConfig(expand_numbers=False))
    assert keep_numbers("500 rupees") == "500 rupees"


def test_normalization_is_idempotent():
    once = normalize("Rs. 2,50,000 for the colour catalogue, isn't it?")
    assert normalize(once) == once
