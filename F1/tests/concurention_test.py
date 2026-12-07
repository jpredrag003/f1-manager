# tests/concurention_test.py

import pytest

from modules.concurention import analytics


def test_analytics_with_common_and_exclusive_tires():
    my_tires = {"soft", "medium", "hard"}
    competition_tires = {"medium", "hard", "intermediate"}

    result = analytics(my_tires, competition_tires)

    assert result["common"] == {"medium", "hard"}
    assert result["exclusive"] == {"soft"}
    assert result["competition_only"] == {"intermediate"}


def test_analytics_with_identical_tires():
    my_tires = {"soft", "medium"}
    competition_tires = {"soft", "medium"}

    result = analytics(my_tires, competition_tires)

    assert result["common"] == {"soft", "medium"}
    assert result["exclusive"] == set()
    assert result["competition_only"] == set()


def test_analytics_with_no_common_tires():
    my_tires = {"soft", "medium"}
    competition_tires = {"hard", "intermediate"}

    result = analytics(my_tires, competition_tires)

    assert result["common"] == set()
    assert result["exclusive"] == {"soft", "medium"}
    assert result["competition_only"] == {"hard", "intermediate"}


def test_analytics_with_empty_sets():
    result = analytics(set(), set())

    assert result["common"] == set()
    assert result["exclusive"] == set()
    assert result["competition_only"] == set()


def test_analytics_with_empty_my_tires():
    my_tires = set()
    competition_tires = {"soft", "hard"}

    result = analytics(my_tires, competition_tires)

    assert result["common"] == set()
    assert result["exclusive"] == set()
    assert result["competition_only"] == {"soft", "hard"}


def test_analytics_with_empty_competition_tires():
    my_tires = {"soft", "medium"}
    competition_tires = set()

    result = analytics(my_tires, competition_tires)

    assert result["common"] == set()
    assert result["exclusive"] == {"soft", "medium"}
    assert result["competition_only"] == set()


def test_analytics_does_not_modify_input_sets():
    my_tires = {"soft", "medium"}
    competition_tires = {"medium", "hard"}

    original_my_tires = my_tires.copy()
    original_competition_tires = competition_tires.copy()

    analytics(my_tires, competition_tires)

    assert my_tires == original_my_tires
    assert competition_tires == original_competition_tires
