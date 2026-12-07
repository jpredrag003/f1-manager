# tests/engine_test.py

import pytest

from modules.engine import (
    EngineMode,
    ENGINE_MODE_DESCRIPTIONS,
    ENGINE_MODE_PROMPT,
    INVALID_MODE_MESSAGE,
    normalize_engine_mode,
    get_engine_description,
    mode,
)


# ==================================================
# ENGINE MODE NORMALIZATION TESTS
# ==================================================

@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("race", EngineMode.RACE),
        ("qualy", EngineMode.QUALY),
        ("eco", EngineMode.ECO),

        ("RACE", EngineMode.RACE),
        ("QUALY", EngineMode.QUALY),
        ("ECO", EngineMode.ECO),

        ("RaCe", EngineMode.RACE),
        ("QuAlY", EngineMode.QUALY),
        ("EcO", EngineMode.ECO),

        (" race ", EngineMode.RACE),
        (" QUALY ", EngineMode.QUALY),
        (" Eco ", EngineMode.ECO),

        ("\trace", EngineMode.RACE),
        ("race\n", EngineMode.RACE),
        ("\nrace\t", EngineMode.RACE),
    ],
)
def test_normalize_engine_mode_valid(value, expected):
    assert normalize_engine_mode(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "",
        " ",
        "\t",
        "\n",
        "invalid",
        "sport",
        "race mode",
        "qualifying",
        "racing",
        "race!",
        "eco mode",
        None,
        0,
        1,
        123,
        1.5,
        [],
        {},
        (),
        set(),
        True,
        False,
    ],
)
def test_normalize_engine_mode_invalid(value):
    assert normalize_engine_mode(value) is None


def test_normalize_engine_mode_returns_enum():
    result = normalize_engine_mode("race")

    assert isinstance(result, EngineMode)


def test_normalize_engine_mode_is_case_insensitive():
    assert normalize_engine_mode("RACE") == normalize_engine_mode("race")


def test_normalize_engine_mode_strips_whitespace():
    assert normalize_engine_mode("  race  ") == EngineMode.RACE


def test_normalize_engine_mode_does_not_modify_input():
    value = "  RACE  "

    normalize_engine_mode(value)

    assert value == "  RACE  "


# ==================================================
# ENGINE DESCRIPTION TESTS
# ==================================================

@pytest.mark.parametrize(
    ("engine_mode", "expected"),
    [
        ("race", "100% strength"),
        ("qualy", "100% strength + ERS"),
        ("eco", "Fuel economy active"),
    ],
)
def test_get_engine_description_valid(engine_mode, expected):
    assert get_engine_description(engine_mode) == expected


@pytest.mark.parametrize(
    "engine_mode",
    [
        "",
        " ",
        "invalid",
        "sport",
        "race mode",
        None,
        123,
        1.5,
        [],
        {},
        True,
    ],
)
def test_get_engine_description_invalid(engine_mode):
    assert get_engine_description(engine_mode) is None


@pytest.mark.parametrize(
    ("engine_mode", "expected"),
    [
        ("RACE", "100% strength"),
        ("QUALY", "100% strength + ERS"),
        ("ECO", "Fuel economy active"),
        (" RaCe ", "100% strength"),
    ],
)
def test_get_engine_description_normalized_input(
    engine_mode,
    expected,
):
    assert get_engine_description(engine_mode) == expected


# ==================================================
# ENGINE CONFIGURATION TESTS
# ==================================================

def test_engine_mode_values():
    assert EngineMode.RACE.value == "race"
    assert EngineMode.QUALY.value == "qualy"
    assert EngineMode.ECO.value == "eco"


def test_engine_mode_count():
    assert len(EngineMode) == 3


def test_engine_mode_descriptions():
    assert ENGINE_MODE_DESCRIPTIONS == {
        EngineMode.RACE: "100% strength",
        EngineMode.QUALY: "100% strength + ERS",
        EngineMode.ECO: "Fuel economy active",
    }


def test_engine_mode_descriptions_cover_all_modes():
    assert set(ENGINE_MODE_DESCRIPTIONS) == set(EngineMode)


def test_engine_mode_descriptions_are_strings():
    assert all(
        isinstance(description, str)
        for description in ENGINE_MODE_DESCRIPTIONS.values()
    )


def test_engine_mode_descriptions_are_not_empty():
    assert all(
        description.strip()
        for description in ENGINE_MODE_DESCRIPTIONS.values()
    )


def test_invalid_mode_message():
    assert INVALID_MODE_MESSAGE == "Undefined mode"


def test_engine_mode_prompt():
    assert ENGINE_MODE_PROMPT == (
        "Which mode is engine: Race, Qualy or Eco? "
    )


# ==================================================
# USER INTERFACE - VALID INPUT TESTS
# ==================================================

@pytest.mark.parametrize(
    ("user_input", "expected_mode", "expected_output"),
    [
        ("race", "race", "100% strength"),
        ("qualy", "qualy", "100% strength + ERS"),
        ("eco", "eco", "Fuel economy active"),

        ("RACE", "race", "100% strength"),
        ("QUALY", "qualy", "100% strength + ERS"),
        ("ECO", "eco", "Fuel economy active"),

        ("RaCe", "race", "100% strength"),
        ("QuAlY", "qualy", "100% strength + ERS"),
        ("EcO", "eco", "Fuel economy active"),

        (" race ", "race", "100% strength"),
        (" QUALY ", "qualy", "100% strength + ERS"),
        (" Eco ", "eco", "Fuel economy active"),
    ],
)
def test_mode_valid_input(
    user_input,
    expected_mode,
    expected_output,
):
    outputs = []

    def mock_input(prompt):
        assert prompt == ENGINE_MODE_PROMPT
        return user_input

    def mock_output(message):
        outputs.append(message)

    result = mode(
        input_func=mock_input,
        output_func=mock_output,
    )

    assert result == expected_mode
    assert outputs == [expected_output]


# ==================================================
# USER INTERFACE - INVALID INPUT TESTS
# ==================================================

@pytest.mark.parametrize(
    "user_input",
    [
        "",
        " ",
        "\t",
        "\n",
        "invalid",
        "sport",
        "race mode",
        "qualifying",
        "Racing",
        None,
        123,
    ],
)
def test_mode_invalid_input(user_input):
    outputs = []

    def mock_input(prompt):
        assert prompt == ENGINE_MODE_PROMPT
        return user_input

    def mock_output(message):
        outputs.append(message)

    result = mode(
        input_func=mock_input,
        output_func=mock_output,
    )

    assert result is None
    assert outputs == [INVALID_MODE_MESSAGE]


# ==================================================
# USER INTERFACE - RETURN VALUE TESTS
# ==================================================

@pytest.mark.parametrize(
    "user_input",
    [
        "race",
        "qualy",
        "eco",
    ],
)
def test_mode_returns_string(user_input):
    result = mode(
        input_func=lambda _: user_input,
        output_func=lambda _: None,
    )

    assert isinstance(result, str)
    assert result == user_input


def test_mode_invalid_returns_none():
    result = mode(
        input_func=lambda _: "invalid",
        output_func=lambda _: None,
    )

    assert result is None


# ==================================================
# USER INTERFACE - FUNCTION CALL TESTS
# ==================================================

def test_mode_calls_input_once():
    calls = []

    def mock_input(prompt):
        calls.append(prompt)
        return "eco"

    mode(
        input_func=mock_input,
        output_func=lambda _: None,
    )

    assert calls == [ENGINE_MODE_PROMPT]


@pytest.mark.parametrize(
    ("user_input", "expected_output"),
    [
        ("race", "100% strength"),
        ("qualy", "100% strength + ERS"),
        ("eco", "Fuel economy active"),
    ],
)
def test_mode_calls_output_once_for_valid_input(
    user_input,
    expected_output,
):
    outputs = []

    mode(
        input_func=lambda _: user_input,
        output_func=outputs.append,
    )

    assert outputs == [expected_output]


@pytest.mark.parametrize(
    "user_input",
    [
        "",
        "invalid",
        "sport",
    ],
)
def test_mode_calls_output_once_for_invalid_input(user_input):
    outputs = []

    mode(
        input_func=lambda _: user_input,
        output_func=outputs.append,
    )

    assert outputs == [INVALID_MODE_MESSAGE]


def test_mode_input_called_before_output():
    calls = []

    def mock_input(prompt):
        calls.append("input")
        return "race"

    def mock_output(message):
        calls.append("output")

    mode(
        input_func=mock_input,
        output_func=mock_output,
    )

    assert calls == ["input", "output"]


# ==================================================
# USER INTERFACE - EXCEPTION PROPAGATION TESTS
# ==================================================

def test_mode_propagates_input_exception():
    def mock_input(prompt):
        raise RuntimeError("Input failure")

    with pytest.raises(RuntimeError, match="Input failure"):
        mode(
            input_func=mock_input,
            output_func=lambda _: None,
        )


def test_mode_propagates_output_exception():
    def mock_output(message):
        raise RuntimeError("Output failure")

    with pytest.raises(RuntimeError, match="Output failure"):
        mode(
            input_func=lambda _: "race",
            output_func=mock_output,
        )


# ==================================================
# USER INTERFACE - DEFAULT ARGUMENT TESTS
# ==================================================

def test_mode_default_arguments_are_callable():
    defaults = mode.__defaults__

    assert defaults is not None
    assert len(defaults) == 2

    assert callable(defaults[0])
    assert callable(defaults[1])


# ==================================================
# INTEGRATION / CONSISTENCY TESTS
# ==================================================

@pytest.mark.parametrize(
    "engine_mode",
    list(EngineMode),
)
def test_all_engine_modes_have_descriptions(engine_mode):
    assert get_engine_description(engine_mode.value) == (
        ENGINE_MODE_DESCRIPTIONS[engine_mode]
    )


@pytest.mark.parametrize(
    "engine_mode",
    list(EngineMode),
)
def test_all_engine_modes_work_through_ui(engine_mode):
    outputs = []

    result = mode(
        input_func=lambda _: engine_mode.value,
        output_func=outputs.append,
    )

    assert result == engine_mode.value
    assert outputs == [
        ENGINE_MODE_DESCRIPTIONS[engine_mode]
    ]

