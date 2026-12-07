# tests/qualifying_test.py

from __future__ import annotations

import pytest

from modules.qualifying import (
    MAX_LAP_TIME,
    MAX_LAPS,
    MIN_LAP_TIME,
    MIN_LAPS,
    analytics,
    calculate_analytics,
    collect_lap_times,
    display_analytics,
    get_lap_time,
    get_laps,
    validate_lap_time,
    validate_laps,
    validate_track,
)


def test_validate_track_valid_and_strips() -> None:
    assert validate_track("  Monza  ") == "Monza"


@pytest.mark.parametrize("bad_track", ["", "   ", "\t\n", None, 123])
def test_validate_track_invalid(bad_track: object) -> None:
    with pytest.raises(ValueError, match="Track name cannot be empty."):
        validate_track(bad_track)  # type: ignore[arg-type]


@pytest.mark.parametrize("laps", [MIN_LAPS, 50, MAX_LAPS])
def test_validate_laps_valid(laps: int) -> None:
    assert validate_laps(laps) is True


@pytest.mark.parametrize("laps", [0, -1, MAX_LAPS + 1, True, False, 10.0, "10", None])
def test_validate_laps_invalid(laps: object) -> None:
    assert validate_laps(laps) is False  # type: ignore[arg-type]


@pytest.mark.parametrize("lap_time", [MIN_LAP_TIME, 68.5, MAX_LAP_TIME])
def test_validate_lap_time_valid(lap_time: float) -> None:
    assert validate_lap_time(lap_time) is True


@pytest.mark.parametrize(
    "lap_time",
    [0.0, -5.0, MAX_LAP_TIME + 0.1, float("nan"), float("inf"), True, "80.0", None],
)
def test_validate_lap_time_invalid(lap_time: object) -> None:
    assert validate_lap_time(lap_time) is False  # type: ignore[arg-type]


def test_calculate_analytics_computes_metrics() -> None:
    result = calculate_analytics([72.0, 68.5, 69.5, 74.0])

    assert result["total_laps"] == 4
    assert result["fastest_time"] == 68.5
    assert result["fastest_lap"] == 2
    assert result["slowest_time"] == 74.0
    assert result["average_time"] == pytest.approx(71.0)
    assert result["sorted_times"] == [68.5, 69.5, 72.0, 74.0]
    assert result["filtered_times"] == [68.5, 69.5]


def test_calculate_analytics_rejects_empty_or_invalid() -> None:
    with pytest.raises(ValueError, match="At least one lap time is required."):
        calculate_analytics([])

    with pytest.raises(ValueError, match="Lap times contain invalid values."):
        calculate_analytics([75.0, -1.0])


def test_collect_lap_times_retries_invalid_inputs(capsys: pytest.CaptureFixture[str]) -> None:
    inputs = iter(["abc", "0", "73.25", "71.5"])
    collected = collect_lap_times(2, input_function=lambda _: next(inputs))

    assert collected == [73.25, 71.5]
    out = capsys.readouterr().out
    assert "Please enter a valid lap time." in out
    assert "Invalid lap time." in out


def test_get_laps_and_get_lap_time_retry(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    lap_count_inputs = iter(["0", "abc", "2"])
    monkeypatch.setattr("builtins.input", lambda _: next(lap_count_inputs))
    assert get_laps("Spa") == 2

    time_inputs = iter(["-1", "abc", "70.4"])
    monkeypatch.setattr("builtins.input", lambda _: next(time_inputs))
    assert get_lap_time(1) == pytest.approx(70.4)

    out = capsys.readouterr().out
    assert "Enter a number between" in out
    assert "Please enter a valid integer." in out
    assert "Lap time must be between" in out


def test_display_analytics_and_public_api(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    stats = calculate_analytics([69.0, 71.0])
    display_analytics(stats)
    first_out = capsys.readouterr().out
    assert "QUALIFYING ANALYTICS" in first_out
    assert "Average lap time: 70.000 s" in first_out

    session_inputs = iter(["2", "68.0", "70.0"])
    monkeypatch.setattr("builtins.input", lambda _: next(session_inputs))
    analytics("  Silverstone  ")

    second_out = capsys.readouterr().out
    assert "QUALIFYING SESSION - SILVERSTONE" in second_out
    assert "Fastest lap: 68.0 s" in second_out