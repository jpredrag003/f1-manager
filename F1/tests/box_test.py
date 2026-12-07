# tests/box_test.py

from __future__ import annotations

from collections.abc import Callable
import math

import pytest

from modules.box import (
    MAX_SIMULATION_LAPS,
    PitStopConfig,
    PitStopResult,
    RaceStatistics,
    calculate_lap_times,
    calculate_race_statistics,
    display_lap_times,
    display_race_statistics,
    display_result,
    problem,
    simulate_pit_stop,
)


def _sample_laps() -> tuple[float, ...]:
    return (80.0, 80.1, 80.2)


# ==================================================
# CONFIGURATION TESTS
# ==================================================


def test_pit_stop_config_defaults() -> None:
    cfg = PitStopConfig()
    assert cfg.default_degradation == pytest.approx(0.08)
    assert cfg.min_lap == 1
    assert cfg.max_lap == 100


def test_pit_stop_config_custom_and_zero_degradation() -> None:
    cfg = PitStopConfig(default_degradation=0.0, min_lap=3, max_lap=50)
    assert cfg.default_degradation == 0.0
    assert cfg.min_lap == 3
    assert cfg.max_lap == 50


def test_pit_stop_config_max_simulation_laps_boundary() -> None:
    cfg = PitStopConfig(min_lap=1, max_lap=MAX_SIMULATION_LAPS)
    assert cfg.max_lap == MAX_SIMULATION_LAPS


def test_pit_stop_config_frozen() -> None:
    cfg = PitStopConfig()
    with pytest.raises(AttributeError):
        cfg.min_lap = 5  # type: ignore[misc]


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"default_degradation": -0.01}, "Default degradation cannot be negative"),
        ({"default_degradation": True}, "Default degradation must be a numeric value"),
        ({"default_degradation": False}, "Default degradation must be a numeric value"),
        ({"default_degradation": "0.1"}, "Default degradation must be a numeric value"),
        ({"default_degradation": math.nan}, "Default degradation must be finite"),
        ({"default_degradation": math.inf}, "Default degradation must be finite"),
        ({"default_degradation": -math.inf}, "Default degradation must be finite"),
        ({"default_degradation": 1e500}, "Default degradation must be finite"),
    ],
)
def test_pit_stop_config_invalid_degradation(kwargs: dict[str, object], match: str) -> None:
    with pytest.raises(ValueError, match=match):
        PitStopConfig(**kwargs)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"min_lap": 0}, "Minimum lap must be between 1 and"),
        ({"min_lap": -5}, "Minimum lap must be between 1 and"),
        ({"min_lap": False}, "Minimum lap must be an integer"),
        ({"min_lap": 1.5}, "Minimum lap must be an integer"),
        ({"max_lap": 0}, "Maximum lap must be between 1 and"),
        ({"min_lap": 10, "max_lap": 9}, "Maximum lap must be between 10 and"),
        ({"max_lap": MAX_SIMULATION_LAPS + 1}, "Maximum lap must be between 1 and"),
    ],
)
def test_pit_stop_config_invalid_laps(kwargs: dict[str, object], match: str) -> None:
    with pytest.raises(ValueError, match=match):
        PitStopConfig(**kwargs)  # type: ignore[arg-type]


# ==================================================
# DOMAIN MODEL TESTS
# ==================================================


def test_race_statistics_valid() -> None:
    stats = RaceStatistics(
        total_time=240.24,
        average_lap=80.08,
        fastest_lap=80.0,
        slowest_lap=80.16,
        total_laps=3,
    )
    assert stats.total_laps == 3
    assert stats.total_time == pytest.approx(240.24)
    assert stats.average_lap == pytest.approx(80.08)
    assert stats.fastest_lap == pytest.approx(80.0)
    assert stats.slowest_lap == pytest.approx(80.16)


def test_race_statistics_equal_laps_allowed() -> None:
    stats = RaceStatistics(
        total_time=240.0,
        average_lap=80.0,
        fastest_lap=80.0,
        slowest_lap=80.0,
        total_laps=3,
    )
    assert stats.average_lap == 80.0
    assert stats.fastest_lap == 80.0
    assert stats.slowest_lap == 80.0


@pytest.mark.parametrize(
    ("average_lap", "fastest_lap", "slowest_lap", "total_laps"),
    [
        (80.0 - 1e-12, 80.0, 80.0, 3),
        (80.0 + 1e-12, 80.0, 80.0, 3),
        (80.0 - 1e-12, 80.0, 82.0, 3),
        (82.0 + 1e-12, 80.0, 82.0, 3),
    ],
)
def test_race_statistics_within_tolerance_bounds_allowed(
    average_lap: float,
    fastest_lap: float,
    slowest_lap: float,
    total_laps: int,
) -> None:
    total_time = average_lap * total_laps
    stats = RaceStatistics(
        total_time=total_time,
        average_lap=average_lap,
        fastest_lap=fastest_lap,
        slowest_lap=slowest_lap,
        total_laps=total_laps,
    )
    assert stats.average_lap == pytest.approx(average_lap)


def test_race_statistics_frozen() -> None:
    stats = calculate_race_statistics(_sample_laps())
    with pytest.raises(AttributeError):
        stats.total_laps = 5  # type: ignore[misc]


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        (
            {
                "total_time": 243.0,
                "average_lap": 81.0,
                "fastest_lap": 85.0,
                "slowest_lap": 82.0,
                "total_laps": 3,
            },
            "Fastest lap cannot exceed slowest lap",
        ),
        (
            {
                "total_time": 255.0,
                "average_lap": 85.0,
                "fastest_lap": 80.0,
                "slowest_lap": 82.0,
                "total_laps": 3,
            },
            "Average lap must be between fastest and slowest lap",
        ),
        (
            {
                "total_time": (80.0 - 1e-6) * 3,
                "average_lap": 80.0 - 1e-6,
                "fastest_lap": 80.0,
                "slowest_lap": 82.0,
                "total_laps": 3,
            },
            "Average lap must be between fastest and slowest lap",
        ),
        (
            {
                "total_time": (82.0 + 1e-6) * 3,
                "average_lap": 82.0 + 1e-6,
                "fastest_lap": 80.0,
                "slowest_lap": 82.0,
                "total_laps": 3,
            },
            "Average lap must be between fastest and slowest lap",
        ),
        (
            {
                "total_time": 245.0,
                "average_lap": 80.0,
                "fastest_lap": 79.0,
                "slowest_lap": 81.0,
                "total_laps": 3,
            },
            "Race statistics are inconsistent",
        ),
        (
            {
                "total_time": 240.0,
                "average_lap": 80.0,
                "fastest_lap": 80.0,
                "slowest_lap": 80.0,
                "total_laps": True,
            },
            "Total laps must be an integer",
        ),
        (
            {
                "total_time": math.nan,
                "average_lap": 80.0,
                "fastest_lap": 80.0,
                "slowest_lap": 80.0,
                "total_laps": 1,
            },
            "Total Time must be finite",
        ),
        (
            {
                "total_time": 1e308,
                "average_lap": 1e308,
                "fastest_lap": 1e308,
                "slowest_lap": 1e308,
                "total_laps": 2,
            },
            "Race statistics exceed numeric limits",
        ),
    ],
)
def test_race_statistics_invalid(kwargs: dict[str, object], match: str) -> None:
    with pytest.raises(ValueError, match=match):
        RaceStatistics(**kwargs)  # type: ignore[arg-type]


def test_pit_stop_result_valid() -> None:
    laps = _sample_laps()
    stats = calculate_race_statistics(laps)
    result = PitStopResult(lap_times=laps, statistics=stats, pit_lap=3)
    assert result.lap_times == laps
    assert result.statistics == stats
    assert result.pit_lap == 3


def test_pit_stop_result_frozen() -> None:
    result = simulate_pit_stop(base_lap_time=80.0, box_lap=2, degradation=0.1)
    with pytest.raises(AttributeError):
        result.pit_lap = 1  # type: ignore[misc]


def test_pit_stop_result_invalid_statistics_type() -> None:
    with pytest.raises(TypeError, match="Expected RaceStatistics instance"):
        PitStopResult(
            lap_times=(80.0,),
            statistics="not-stats",  # type: ignore[arg-type]
            pit_lap=1,
        )


@pytest.mark.parametrize(
    ("lap_times", "pit_lap", "make_stats", "match"),
    [
        (
            _sample_laps(),
            2,
            None,
            "Pit lap must match simulated lap count",
        ),
        (
            _sample_laps(),
            3,
            lambda: RaceStatistics(
                total_time=160.0,
                average_lap=80.0,
                fastest_lap=80.0,
                slowest_lap=80.0,
                total_laps=2,
            ),
            "Statistics lap count does not match pit lap",
        ),
        (
            _sample_laps(),
            3,
            lambda: RaceStatistics(
                total_time=math.fsum(_sample_laps()) + 1.0,
                average_lap=(math.fsum(_sample_laps()) + 1.0) / 3,
                fastest_lap=79.0,
                slowest_lap=81.0,
                total_laps=3,
            ),
            "Statistics do not match lap times",
        ),
        (
            _sample_laps(),
            3,
            lambda: RaceStatistics(
                total_time=math.fsum(_sample_laps()),
                average_lap=math.fsum(_sample_laps()) / 3,
                fastest_lap=79.5,
                slowest_lap=80.2,
                total_laps=3,
            ),
            "Fastest lap does not match lap times",
        ),
        (
            _sample_laps(),
            3,
            lambda: RaceStatistics(
                total_time=math.fsum(_sample_laps()),
                average_lap=math.fsum(_sample_laps()) / 3,
                fastest_lap=80.0,
                slowest_lap=81.0,
                total_laps=3,
            ),
            "Slowest lap does not match lap times",
        ),
    ],
)
def test_pit_stop_result_inconsistent_fields(
    lap_times: tuple[float, ...],
    pit_lap: int,
    make_stats: Callable[[], RaceStatistics] | None,
    match: str,
) -> None:
    stats = make_stats() if make_stats is not None else calculate_race_statistics(lap_times)
    with pytest.raises(ValueError, match=match):
        PitStopResult(lap_times=lap_times, statistics=stats, pit_lap=pit_lap)


# ==================================================
# DOMAIN CALCULATIONS & SIMULATION TESTS
# ==================================================


def test_calculate_lap_times_default_degradation() -> None:
    laps = calculate_lap_times(base_lap_time=90.0, box_lap=4)
    assert len(laps) == 4
    assert laps == pytest.approx((90.0, 90.08, 90.16, 90.24))


def test_calculate_lap_times_explicit_zero_degradation() -> None:
    laps = calculate_lap_times(base_lap_time=78.5, box_lap=3, degradation=0.0)
    assert laps == pytest.approx((78.5, 78.5, 78.5))


def test_calculate_lap_times_custom_degradation_and_config() -> None:
    cfg = PitStopConfig(default_degradation=0.5, min_lap=2, max_lap=10)
    laps = calculate_lap_times(base_lap_time=75.0, box_lap=3, degradation=0.25, config=cfg)
    assert laps == pytest.approx((75.0, 75.25, 75.5))


@pytest.mark.parametrize(
    ("base_lap_time", "box_lap", "degradation", "config", "match"),
    [
        (0.0, 3, None, PitStopConfig(), "Base lap time must be greater than zero"),
        (-10.0, 3, None, PitStopConfig(), "Base lap time must be greater than zero"),
        (True, 3, None, PitStopConfig(), "Base lap time must be a numeric value"),
        (math.nan, 3, None, PitStopConfig(), "Base lap time must be finite"),
        (math.inf, 3, None, PitStopConfig(), "Base lap time must be finite"),
        (80.0, 0, None, PitStopConfig(), "Pit lap must be between 1 and 100"),
        (80.0, 101, None, PitStopConfig(), "Pit lap must be between 1 and 100"),
        (80.0, 2, None, PitStopConfig(min_lap=3, max_lap=10), "Pit lap must be between 3 and 10"),
        (80.0, 11, None, PitStopConfig(min_lap=3, max_lap=10), "Pit lap must be between 3 and 10"),
        (80.0, 3, -0.1, PitStopConfig(), "Tire degradation cannot be negative"),
        (80.0, 3, math.nan, PitStopConfig(), "Tire degradation must be finite"),
        (80.0, 3, math.inf, PitStopConfig(), "Tire degradation must be finite"),
    ],
)
def test_calculate_lap_times_validation_errors(
    base_lap_time: object,
    box_lap: object,
    degradation: object,
    config: PitStopConfig,
    match: str,
) -> None:
    with pytest.raises(ValueError, match=match):
        calculate_lap_times(
            base_lap_time=base_lap_time,  # type: ignore[arg-type]
            box_lap=box_lap,  # type: ignore[arg-type]
            degradation=degradation,  # type: ignore[arg-type]
            config=config,
        )


@pytest.mark.parametrize(
    ("base_lap_time", "box_lap", "degradation"),
    [
        (1e308, 2, 1e308),
        (1.79e308, 2, 1e308),
    ],
)
def test_calculate_lap_times_fsum_intermediate_overflow(
    base_lap_time: float,
    box_lap: int,
    degradation: float,
) -> None:
    with pytest.raises(OverflowError, match="intermediate overflow in fsum"):
        calculate_lap_times(
            base_lap_time=base_lap_time,
            box_lap=box_lap,
            degradation=degradation,
        )


def test_calculate_race_statistics_accepts_list_and_returns_consistent_stats() -> None:
    stats = calculate_race_statistics([82.0, 81.0, 83.0])
    assert stats.total_laps == 3
    assert stats.total_time == pytest.approx(246.0)
    assert stats.average_lap == pytest.approx(82.0)
    assert stats.fastest_lap == pytest.approx(81.0)
    assert stats.slowest_lap == pytest.approx(83.0)


def test_calculate_race_statistics_overflow_raises_value_error() -> None:
    with pytest.raises(ValueError, match="Total race time exceeds numeric limits"):
        calculate_race_statistics((1e308, 1e308))


def test_calculate_lap_times_invalid_config_type() -> None:
    with pytest.raises(TypeError, match="Expected PitStopConfig instance"):
        calculate_lap_times(80.0, 3, config="bad-config")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("bad_laps", "match"),
    [
        ([], "Lap times cannot be empty"),
        ("80.0", "Lap times must be a numeric sequence"),
        (b"80.0", "Lap times must be a numeric sequence"),
        (bytearray(b"80.0"), "Lap times must be a numeric sequence"),
        ((80.0 for _ in range(3)), "Lap times must be a sequence"),
        ([80.0] * (MAX_SIMULATION_LAPS + 1), "Maximum supported laps:"),
        ([80.0, math.inf], "Lap time must be finite"),
        ([1e308, 1e308], "Total race time exceeds numeric limits"),
    ],
)
def test_calculate_race_statistics_invalid_sequences(bad_laps: object, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        calculate_race_statistics(bad_laps)  # type: ignore[arg-type]


def test_simulate_pit_stop_end_to_end() -> None:
    result = simulate_pit_stop(base_lap_time=80.0, box_lap=3, degradation=0.1)
    assert isinstance(result, PitStopResult)
    assert result.pit_lap == 3
    assert result.lap_times == pytest.approx((80.0, 80.1, 80.2))
    assert result.statistics.total_time == pytest.approx(240.3)
    assert result.statistics.average_lap == pytest.approx(80.1)
    assert result.statistics.fastest_lap == pytest.approx(80.0)
    assert result.statistics.slowest_lap == pytest.approx(80.2)
    assert result.statistics.total_laps == 3


# ==================================================
# PRESENTATION TESTS
# ==================================================


def test_display_lap_times_standalone_output(capsys: pytest.CaptureFixture[str]) -> None:
    display_lap_times([81.25, 82.0])
    captured = capsys.readouterr().out
    assert "--- PIT STOP SIMULATION ---" in captured
    assert "Lap   1: 81.250 s" in captured
    assert "Lap   2: 82.000 s" in captured


def test_display_lap_times_alignment_up_to_hundreds(capsys: pytest.CaptureFixture[str]) -> None:
    display_lap_times([80.0] * 100)
    captured = capsys.readouterr().out
    assert "Lap   1: 80.000 s" in captured
    assert "Lap  10: 80.000 s" in captured
    assert "Lap 100: 80.000 s" in captured


def test_display_race_statistics_standalone_output(capsys: pytest.CaptureFixture[str]) -> None:
    stats = calculate_race_statistics((80.0, 81.0))
    display_race_statistics(stats)
    captured = capsys.readouterr().out
    assert "--- RACE STATISTICS ---" in captured
    assert "Total laps:   2" in captured
    assert "Total time:   161.000 s" in captured
    assert "Average lap:  80.500 s" in captured
    assert "Fastest lap:  80.000 s" in captured
    assert "Slowest lap:  81.000 s" in captured


def test_display_functions_output(capsys: pytest.CaptureFixture[str]) -> None:
    result = simulate_pit_stop(base_lap_time=80.0, box_lap=2, degradation=0.5)
    display_result(result)
    captured = capsys.readouterr().out
    assert "--- PIT STOP SIMULATION ---" in captured
    assert "Lap   1: 80.000 s" in captured
    assert "Lap   2: 80.500 s" in captured
    assert "--- RACE STATISTICS ---" in captured
    assert "Total laps:   2" in captured
    assert "Total time:   160.500 s" in captured
    assert "Average lap:  80.250 s" in captured
    assert "Fastest lap:  80.000 s" in captured
    assert "Slowest lap:  80.500 s" in captured
    assert "BOX! Entering pit lane on lap 2." in captured


def test_display_race_statistics_type_error() -> None:
    with pytest.raises(TypeError, match="Expected RaceStatistics instance"):
        display_race_statistics("invalid")  # type: ignore[arg-type]


def test_display_result_type_error() -> None:
    with pytest.raises(TypeError, match="Expected PitStopResult instance"):
        display_result("invalid")  # type: ignore[arg-type]


def test_display_lap_times_empty_and_invalid_type() -> None:
    with pytest.raises(ValueError, match="Lap times cannot be empty"):
        display_lap_times([])
    with pytest.raises(ValueError, match="Lap times must be a sequence"):
        display_lap_times(123)  # type: ignore[arg-type]


# ==================================================
# USER INTERFACE (`problem`) TESTS
# ==================================================


def test_problem_valid_input_returns_result(capsys: pytest.CaptureFixture[str]) -> None:
    inputs = iter(["85.5", "3"])
    outputs: list[str] = []
    res = problem(
        PitStopConfig(default_degradation=0.1, min_lap=1, max_lap=10),
        input_fn=lambda _prompt: next(inputs),
        output_fn=outputs.append,
    )
    assert isinstance(res, PitStopResult)
    assert res.pit_lap == 3
    assert res.lap_times == pytest.approx((85.5, 85.6, 85.7))
    assert outputs == []
    assert "BOX! Entering pit lane on lap 3." in capsys.readouterr().out


def test_problem_default_config_works() -> None:
    inputs = iter(["90.0", "2"])
    outputs: list[str] = []
    res = problem(
        config=None,
        input_fn=lambda _prompt: next(inputs),
        output_fn=outputs.append,
    )
    assert isinstance(res, PitStopResult)
    assert res.lap_times == pytest.approx((90.0, 90.08))
    assert outputs == []


def test_problem_retries_after_invalid_input_then_succeeds() -> None:
    inputs = iter(["abc", "80.0", "0", "80.0", "2.5", "80.0", "2"])
    outputs: list[str] = []
    res = problem(
        input_fn=lambda _prompt: next(inputs),
        output_fn=outputs.append,
    )
    assert isinstance(res, PitStopResult)
    assert res.pit_lap == 2
    assert len(outputs) == 3
    assert outputs[0].startswith("Invalid input:")
    assert "Pit lap must be between 1 and 100." in outputs[1]
    assert outputs[2].startswith("Invalid input:")


def test_problem_prompts_passed_to_input_fn() -> None:
    prompts: list[str] = []
    inputs = iter(["82.0", "1"])

    def fake_input(prompt: str) -> str:
        prompts.append(prompt)
        return next(inputs)

    res = problem(input_fn=fake_input, output_fn=lambda _msg: None)
    assert isinstance(res, PitStopResult)
    assert prompts == [
        "Enter base lap time (s): ",
        "Which lap to go to BOX? ",
    ]


def test_problem_enforces_custom_config_bounds() -> None:
    inputs = iter(["80.0", "2", "80.0", "5"])
    outputs: list[str] = []
    cfg = PitStopConfig(min_lap=4, max_lap=8)
    res = problem(
        config=cfg,
        input_fn=lambda _prompt: next(inputs),
        output_fn=outputs.append,
    )
    assert isinstance(res, PitStopResult)
    assert res.pit_lap == 5
    assert len(outputs) == 1
    assert "Pit lap must be between 4 and 8." in outputs[0]


def test_problem_handles_overflow_input_and_retries() -> None:
    inputs = iter(["1e308", "2", "80.0", "1"])
    outputs: list[str] = []
    res = problem(
        input_fn=lambda _prompt: next(inputs),
        output_fn=outputs.append,
    )
    assert isinstance(res, PitStopResult)
    assert res.pit_lap == 1
    assert len(outputs) == 1
    assert outputs[0].startswith("Invalid input:")


@pytest.mark.parametrize(
    ("exc", "expected_msg"),
    [
        (EOFError(), "Input stream closed."),
        (KeyboardInterrupt(), "Pit stop simulation interrupted."),
    ],
)
def test_problem_handles_eof_and_keyboard_interrupt(
    exc: BaseException,
    expected_msg: str,
) -> None:
    outputs: list[str] = []

    def raise_exc(_prompt: str) -> str:
        raise exc

    res = problem(input_fn=raise_exc, output_fn=outputs.append)
    assert res is None
    assert outputs == [expected_msg]


def test_problem_invalid_config_type() -> None:
    with pytest.raises(TypeError, match="Expected PitStopConfig instance"):
        problem(config="bad")  # type: ignore[arg-type]