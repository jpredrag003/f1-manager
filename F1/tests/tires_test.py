# tests/tires_test.py

import pytest

from modules.tires import (
    COMPOUND_WEAR_MULTIPLIERS,
    TireWearStep,
    validate_wear_parameters,
    simulate_tire_wear,
    display_tire_simulation,
    tire_simulation,
)


# --------------------------------------------------
# COMPOUND_WEAR_MULTIPLIERS
# --------------------------------------------------

def test_compound_wear_multipliers():
    assert COMPOUND_WEAR_MULTIPLIERS["soft"] == 1.35
    assert COMPOUND_WEAR_MULTIPLIERS["medium"] == 1.0
    assert COMPOUND_WEAR_MULTIPLIERS["hard"] == 0.75
    assert COMPOUND_WEAR_MULTIPLIERS["intermediate"] == 1.15
    assert COMPOUND_WEAR_MULTIPLIERS["wet"] == 1.05


def test_compound_wear_multipliers_are_immutable():
    with pytest.raises(TypeError):
        COMPOUND_WEAR_MULTIPLIERS["soft"] = 2.0  # type: ignore[index]


# --------------------------------------------------
# VALIDATE_WEAR_PARAMETERS
# --------------------------------------------------

@pytest.mark.parametrize(
    "compound, expected",
    [
        ("soft", "soft"),
        ("MEDIUM", "medium"),
        (" Hard ", "hard"),
        ("INTERMEDIATE", "intermediate"),
        ("Wet", "wet"),
    ],
)
def test_validate_wear_parameters_valid_compounds(compound, expected):
    result = validate_wear_parameters(10, 5.0, compound)
    assert result == expected


@pytest.mark.parametrize(
    "laps",
    [0, -1, -10, 1.5, True, "10", None],
)
def test_validate_invalid_laps(laps):
    with pytest.raises(ValueError, match="Laps must be a positive integer"):
        validate_wear_parameters(laps, 5.0, "medium")


@pytest.mark.parametrize(
    "base_wear",
    [-1, float("inf"), float("-inf"), float("nan"), "5", None, True],
)
def test_validate_invalid_base_wear(base_wear):
    with pytest.raises(ValueError, match="Base wear per lap"):
        validate_wear_parameters(10, base_wear, "medium")


@pytest.mark.parametrize(
    "track_factor",
    [0, -1, float("inf"), float("-inf"), float("nan"), "1", None, True],
)
def test_validate_invalid_track_factor(track_factor):
    with pytest.raises(ValueError, match="Track factor"):
        validate_wear_parameters(
            10,
            5.0,
            "medium",
            track_factor=track_factor,
        )


@pytest.mark.parametrize(
    "max_wear",
    [0, -1, float("inf"), float("-inf"), float("nan"), "100", None, True],
)
def test_validate_invalid_max_wear(max_wear):
    with pytest.raises(ValueError, match="Max wear"):
        validate_wear_parameters(
            10,
            5.0,
            "medium",
            max_wear=max_wear,
        )


@pytest.mark.parametrize(
    "compound",
    ["", "   ", "unknown", "MED", None, 123],
)
def test_validate_invalid_compound(compound):
    with pytest.raises(ValueError):
        validate_wear_parameters(10, 5.0, compound)


def test_validate_unsupported_compound_message():
    with pytest.raises(ValueError, match="Unsupported compound"):
        validate_wear_parameters(10, 5.0, "ultra")


# --------------------------------------------------
# SIMULATE_TIRE_WEAR
# --------------------------------------------------

def test_simulate_tire_wear_default_parameters():
    steps = simulate_tire_wear()

    assert len(steps) == 15
    assert steps[0] == TireWearStep(1, 6.5, "medium")
    assert steps[-1].lap == 15
    assert steps[-1].wear_percent == 97.5


@pytest.mark.parametrize(
    "compound, expected",
    [
        ("soft", 13.5),
        ("medium", 10.0),
        ("hard", 7.5),
        ("intermediate", 11.5),
        ("wet", 10.5),
    ],
)
def test_simulate_different_compounds(compound, expected):
    steps = simulate_tire_wear(
        laps=1,
        base_wear_per_lap=10,
        compound=compound,
    )

    assert steps[0].wear_percent == expected
    assert steps[0].compound == compound


def test_simulate_tire_wear_cumulative():
    steps = simulate_tire_wear(
        laps=5,
        base_wear_per_lap=10,
        compound="medium",
    )

    assert [step.wear_percent for step in steps] == [
        10.0,
        20.0,
        30.0,
        40.0,
        50.0,
    ]


def test_simulate_tire_wear_stops_at_max_wear():
    steps = simulate_tire_wear(
        laps=20,
        base_wear_per_lap=30,
        compound="medium",
        max_wear=100,
    )

    assert len(steps) == 4
    assert steps[-1].wear_percent == 100.0
    assert steps[-1].lap == 4


def test_simulate_tire_wear_respects_max_wear():
    steps = simulate_tire_wear(
        laps=10,
        base_wear_per_lap=25,
        max_wear=60,
    )

    assert steps[-1].wear_percent == 60.0
    assert len(steps) == 3


def test_simulate_zero_wear():
    steps = simulate_tire_wear(
        laps=5,
        base_wear_per_lap=0,
        compound="medium",
    )

    assert len(steps) == 5
    assert all(step.wear_percent == 0.0 for step in steps)


def test_simulate_custom_track_factor():
    steps = simulate_tire_wear(
        laps=3,
        base_wear_per_lap=10,
        compound="medium",
        track_factor=2.0,
    )

    assert [step.wear_percent for step in steps] == [
        20.0,
        40.0,
        60.0,
    ]


def test_simulate_custom_max_wear():
    steps = simulate_tire_wear(
        laps=10,
        base_wear_per_lap=10,
        max_wear=25,
    )

    assert [step.wear_percent for step in steps] == [
        10.0,
        20.0,
        25.0,
    ]


def test_simulate_rounds_to_two_decimal_places():
    steps = simulate_tire_wear(
        laps=2,
        base_wear_per_lap=1.234,
        compound="medium",
    )

    assert steps[0].wear_percent == 1.23
    assert steps[1].wear_percent == 2.47


def test_simulate_returns_tire_wear_steps():
    steps = simulate_tire_wear(laps=3)

    assert all(isinstance(step, TireWearStep) for step in steps)


def test_tire_wear_step_is_immutable():
    step = TireWearStep(1, 10.0, "medium")

    with pytest.raises(AttributeError):
        setattr(step, "lap", 2)


def test_simulate_invalid_laps():
    with pytest.raises(ValueError):
        simulate_tire_wear(laps=0)


# --------------------------------------------------
# DISPLAY_TIRE_SIMULATION
# --------------------------------------------------

def test_display_tire_simulation(capsys):
    steps = [
        TireWearStep(1, 10.0, "medium"),
        TireWearStep(2, 20.5, "soft"),
    ]

    display_tire_simulation(steps)

    captured = capsys.readouterr()

    assert "Tire wear simulation:" in captured.out
    assert "Lap  1" in captured.out
    assert "Medium" in captured.out
    assert "10.00%" in captured.out
    assert "Soft" in captured.out
    assert "20.50%" in captured.out


def test_display_empty_simulation(capsys):
    display_tire_simulation([])

    captured = capsys.readouterr()

    assert "Tire wear simulation:" in captured.out
    assert "No simulation steps to display." in captured.out


@pytest.mark.parametrize(
    "steps",
    ["invalid", b"invalid", 123, None],
)
def test_display_invalid_sequence(steps):
    with pytest.raises(TypeError, match="Steps must be a sequence"):
        display_tire_simulation(steps)


def test_display_invalid_step_element():
    invalid_steps = [
        TireWearStep(1, 10.0, "medium"),
        "invalid",
    ]

    with pytest.raises(TypeError, match="All elements"):
        display_tire_simulation(invalid_steps)  # type: ignore[arg-type]


# --------------------------------------------------
# TIRE_SIMULATION
# --------------------------------------------------

def test_tire_simulation_returns_steps_and_prints(capsys):
    steps = tire_simulation(
        laps=3,
        base_wear_per_lap=10,
        compound="medium",
    )

    captured = capsys.readouterr()

    assert len(steps) == 3
    assert steps[-1].wear_percent == 30.0
    assert "Tire wear simulation:" in captured.out
    assert "30.00%" in captured.out


def test_tire_simulation_uses_default_parameters(capsys):
    steps = tire_simulation()

    captured = capsys.readouterr()

    assert len(steps) == 15
    assert "Tire wear simulation:" in captured.out
    assert "97.50%" in captured.out


def test_tire_simulation_propagates_validation_error():
    with pytest.raises(ValueError):
        tire_simulation(laps=-1)
