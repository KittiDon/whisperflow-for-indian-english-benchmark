"""Metric tests, including the pooling behaviour that keeps corpus WER honest."""

from __future__ import annotations

import pytest

from wieb.metrics import align, bootstrap_ci, corpus_score, score


def test_identical_text_scores_zero():
    result = score("the quick brown fox", "the quick brown fox")
    assert result.wer == 0.0
    assert result.cer == 0.0
    assert result.alignment.errors == 0


def test_single_substitution():
    result = score("the quick brown fox", "the quick brown cat")
    assert result.wer == pytest.approx(0.25)
    assert result.alignment.substitutions == 1


def test_deletion_and_insertion_are_distinguished():
    deleted = align(["a", "b", "c"], ["a", "c"])
    assert (deleted.deletions, deleted.insertions) == (1, 0)

    inserted = align(["a", "c"], ["a", "b", "c"])
    assert (inserted.deletions, inserted.insertions) == (0, 1)


def test_empty_hypothesis_is_total_loss():
    result = score("one two three", "")
    assert result.wer == 1.0
    assert result.alignment.deletions == 3


def test_empty_reference_with_output_is_all_insertions():
    result = score("", "hello there")
    assert result.alignment.insertions == 2
    assert result.wer == 1.0


def test_both_empty_is_not_an_error():
    assert score("", "").wer == 0.0


def test_wer_can_exceed_one_but_accuracy_cannot_go_negative():
    result = score("hello", "hello hello hello hello")
    assert result.wer > 1.0
    assert result.accuracy == 0.0


def test_corpus_score_pools_rather_than_averages():
    # One 1-word utterance fully wrong, one 9-word utterance fully right.
    # Pooled: 1 error / 10 tokens = 10%. Averaging per utterance gives 50%,
    # which is the inflation this function exists to avoid.
    long_utterance = "one two three four five six seven eight nine"
    pairs = [("no", "yes"), (long_utterance, long_utterance)]
    assert corpus_score(pairs).wer == pytest.approx(0.1)


def test_corpus_score_matches_single_pair_score():
    pair = ("the quick brown fox", "the quick brown cat")
    assert corpus_score([pair]).wer == pytest.approx(score(*pair).wer)


def test_character_rate_is_finer_grained_than_word_rate():
    # One wrong letter: a whole word by WER, a single character by CER.
    result = score("recognize speech", "recognise speech")
    assert result.wer == pytest.approx(0.5)
    assert result.cer < result.wer


def test_bootstrap_interval_brackets_the_point_estimate():
    pairs = [("one two three", "one two three")] * 8 + [("one two three", "one two four")] * 2
    observed = corpus_score(pairs).wer
    low, high = bootstrap_ci(pairs, iterations=200, seed=7)
    assert low <= observed <= high


def test_bootstrap_is_deterministic_under_a_fixed_seed():
    pairs = [("a b c", "a b d"), ("d e f", "d e f"), ("g h", "g")]
    assert bootstrap_ci(pairs, iterations=100, seed=1) == bootstrap_ci(
        pairs, iterations=100, seed=1
    )


def test_bootstrap_handles_empty_input():
    assert bootstrap_ci([]) == (0.0, 0.0)
