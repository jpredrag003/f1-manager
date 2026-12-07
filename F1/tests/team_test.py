# tests/team_test.py

import pytest

from modules.team import (
    MAX_DRIVERS,
    MIN_DRIVERS,
    REQUIRED_DRIVER_LABELS,
    _valid_name,
    _normalize_name,
    _normalized_names,
    _unique_names,
    _valid_team,
    _get_driver,
    _get_optional_name,
    _get_optional_driver,
    _display_team,
    _confirm_team,
    _build_team,
    manage_team,
)


# ==================================================
# FIXTURES
# ==================================================

@pytest.fixture
def valid_team():
    return [
        "Alice",
        "Bob",
        "Charlie",
    ]


# ==================================================
# CONFIGURATION TESTS
# ==================================================

def test_min_drivers():
    assert MIN_DRIVERS == len(REQUIRED_DRIVER_LABELS)


def test_max_drivers():
    assert MAX_DRIVERS == 5


def test_required_driver_labels():
    assert REQUIRED_DRIVER_LABELS == (
        "First driver",
        "Second driver",
        "Test driver",
    )


# ==================================================
# NAME VALIDATION TESTS
# ==================================================

@pytest.mark.parametrize(
    "name",
    [
        "Alice",
        "Bob Smith",
        "Driver 1",
        "John-Doe",
        "123",
    ],
)
def test_valid_name(name):
    assert _valid_name(name) is True


@pytest.mark.parametrize(
    "name",
    [
        "",
        " ",
        "   ",
        None,
        123,
        [],
        {},
        (),
        False,
    ],
)
def test_invalid_name(name):
    assert _valid_name(name) is False


# ==================================================
# NAME NORMALIZATION TESTS
# ==================================================

def test_normalize_name():
    assert _normalize_name(" Alice ") == "alice"


def test_normalize_name_casefold():
    assert _normalize_name("ALICE") == "alice"


def test_normalize_name_whitespace():
    assert _normalize_name("  Bob Smith  ") == "bob smith"


def test_normalize_name_unicode():
    assert _normalize_name("Straße") == "strasse"


def test_normalized_names():
    drivers = ["Alice", "Bob", "Charlie"]

    assert _normalized_names(drivers) == {
        "alice",
        "bob",
        "charlie",
    }


def test_normalized_names_with_whitespace():
    drivers = [" Alice ", " Bob ", " Charlie "]

    assert _normalized_names(drivers) == {
        "alice",
        "bob",
        "charlie",
    }


# ==================================================
# UNIQUE NAME TESTS
# ==================================================

def test_unique_names():
    drivers = ["Alice", "Bob", "Charlie"]

    assert _unique_names(drivers) is True


def test_duplicate_names():
    drivers = ["Alice", "Bob", "Alice"]

    assert _unique_names(drivers) is False


def test_duplicate_names_different_case():
    drivers = ["Alice", "ALICE"]

    assert _unique_names(drivers) is False


def test_duplicate_names_with_whitespace():
    drivers = ["Alice", " Bob ", "Bob"]

    assert _unique_names(drivers) is False


def test_duplicate_names_unicode():
    drivers = ["Straße", "STRASSE"]

    assert _unique_names(drivers) is False


def test_unique_names_empty_list():
    assert _unique_names([]) is True


# ==================================================
# TEAM VALIDATION TESTS
# ==================================================

def test_valid_team(valid_team):
    assert _valid_team(valid_team) is True


def test_valid_team_with_maximum_drivers():
    drivers = [
        "Alice",
        "Bob",
        "Charlie",
        "David",
        "Eve",
    ]

    assert _valid_team(drivers) is True


def test_team_with_too_few_drivers():
    drivers = ["Alice", "Bob"]

    assert _valid_team(drivers) is False


def test_team_with_too_many_drivers():
    drivers = [
        "Alice",
        "Bob",
        "Charlie",
        "David",
        "Eve",
        "Frank",
    ]

    assert _valid_team(drivers) is False


def test_team_with_empty_name():
    drivers = [
        "Alice",
        "Bob",
        "",
    ]

    assert _valid_team(drivers) is False


def test_team_with_whitespace_name():
    drivers = [
        "Alice",
        "Bob",
        "   ",
    ]

    assert _valid_team(drivers) is False


def test_team_with_duplicate_names():
    drivers = [
        "Alice",
        "Bob",
        "alice",
    ]

    assert _valid_team(drivers) is False


def test_team_with_non_string_name():
    drivers = [
        "Alice",
        "Bob",
        123,
    ]

    assert _valid_team(drivers) is False


@pytest.mark.parametrize(
    "drivers",
    [
        None,
        (),
        {},
        "Alice",
        123,
        set(),
    ],
)
def test_team_must_be_list(drivers):
    assert _valid_team(drivers) is False


def test_empty_team():
    assert _valid_team([]) is False

# ==================================================
# DRIVER INPUT TESTS
# ==================================================

def test_get_driver_valid_input(monkeypatch):
    monkeypatch.setattr(
        "builtins.input",
        lambda _: "David",
    )

    result = _get_driver(
        "Driver: ",
        ["Alice", "Bob"],
    )

    assert result == "David"


def test_get_driver_rejects_empty_input(monkeypatch):
    inputs = iter([
        "",
        "   ",
        "David",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    result = _get_driver(
        "Driver: ",
        ["Alice", "Bob"],
    )

    assert result == "David"


def test_get_driver_rejects_duplicate(monkeypatch):
    inputs = iter([
        "alice",
        "David",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    result = _get_driver(
        "Driver: ",
        ["Alice", "Bob"],
    )

    assert result == "David"


def test_get_driver_strips_whitespace(monkeypatch):
    monkeypatch.setattr(
        "builtins.input",
        lambda _: "  David  ",
    )

    result = _get_driver(
        "Driver: ",
        [],
    )

    assert result == "David"


def test_get_driver_rejects_unicode_duplicate(monkeypatch):
    inputs = iter([
        "STRASSE",
        "David",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    result = _get_driver(
        "Driver: ",
        ["Straße"],
    )

    assert result == "David"


# ==================================================
# OPTIONAL DRIVER INPUT TESTS
# ==================================================

def test_get_optional_name_valid(monkeypatch):
    monkeypatch.setattr(
        "builtins.input",
        lambda _: "David",
    )

    result = _get_optional_name(
        "Driver: ",
        ["Alice", "Bob"],
    )

    assert result == "David"


def test_get_optional_name_empty(monkeypatch):
    monkeypatch.setattr(
        "builtins.input",
        lambda _: "",
    )

    result = _get_optional_name(
        "Driver: ",
        ["Alice", "Bob"],
    )

    assert result is None


def test_get_optional_name_duplicate(monkeypatch):
    inputs = iter([
        "ALICE",
        "David",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    result = _get_optional_name(
        "Driver: ",
        ["Alice", "Bob"],
    )

    assert result == "David"


def test_get_optional_name_whitespace(monkeypatch):
    monkeypatch.setattr(
        "builtins.input",
        lambda _: "   ",
    )

    result = _get_optional_name(
        "Driver: ",
        ["Alice", "Bob"],
    )

    assert result is None


def test_get_optional_driver(monkeypatch):
    monkeypatch.setattr(
        "builtins.input",
        lambda _: "David",
    )

    result = _get_optional_driver(
        ["Alice", "Bob", "Charlie"],
    )

    assert result == "David"


def test_get_optional_driver_empty(monkeypatch):
    monkeypatch.setattr(
        "builtins.input",
        lambda _: "",
    )

    result = _get_optional_driver(
        ["Alice", "Bob", "Charlie"],
    )

    assert result is None

# ==================================================
# DISPLAY TESTS
# ==================================================

def test_display_team(capsys, valid_team):
    _display_team(valid_team)

    output = capsys.readouterr().out

    assert "CURRENT DRIVER CONFIGURATION" in output
    assert "1. Alice" in output
    assert "2. Bob" in output
    assert "3. Charlie" in output
    assert "Total drivers: 3" in output


def test_display_team_maximum_drivers(capsys):
    drivers = [
        "Alice",
        "Bob",
        "Charlie",
        "David",
        "Eve",
    ]

    _display_team(drivers)

    output = capsys.readouterr().out

    assert "Total drivers: 5" in output
    assert "5. Eve" in output


def test_display_team_separator(capsys, valid_team):
    _display_team(valid_team)

    output = capsys.readouterr().out

    assert "-" * 40 in output


# ==================================================
# CONFIRMATION TESTS
# ==================================================

@pytest.mark.parametrize(
    "answer",
    [
        "y",
        "Y",
        "yes",
        "YES",
        " Yes ",
    ],
)
def test_confirm_team_yes(monkeypatch, answer):
    monkeypatch.setattr(
        "builtins.input",
        lambda _: answer,
    )

    assert _confirm_team() is True


@pytest.mark.parametrize(
    "answer",
    [
        "n",
        "N",
        "no",
        "NO",
        " No ",
    ],
)
def test_confirm_team_no(monkeypatch, answer):
    monkeypatch.setattr(
        "builtins.input",
        lambda _: answer,
    )

    assert _confirm_team() is False


def test_confirm_team_invalid_input(monkeypatch, capsys):
    inputs = iter([
        "maybe",
        "invalid",
        "y",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    assert _confirm_team() is True

    output = capsys.readouterr().out

    assert output.count("Please enter 'y' or 'n'.") == 2


# ==================================================
# TEAM CONSTRUCTION TESTS
# ==================================================

def test_build_team_required_drivers(monkeypatch):
    inputs = iter([
        "Alice",
        "Bob",
        "Charlie",
        "",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    result = _build_team()

    assert result == [
        "Alice",
        "Bob",
        "Charlie",
    ]


def test_build_team_with_optional_drivers(monkeypatch):
    inputs = iter([
        "Alice",
        "Bob",
        "Charlie",
        "David",
        "Eve",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    result = _build_team()

    assert result == [
        "Alice",
        "Bob",
        "Charlie",
        "David",
        "Eve",
    ]


def test_build_team_stops_on_empty_optional_input(monkeypatch):
    inputs = iter([
        "Alice",
        "Bob",
        "Charlie",
        "David",
        "",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    result = _build_team()

    assert result == [
        "Alice",
        "Bob",
        "Charlie",
        "David",
    ]


def test_build_team_rejects_duplicate_optional_driver(monkeypatch):
    inputs = iter([
        "Alice",
        "Bob",
        "Charlie",
        "alice",
        "David",
        "",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    result = _build_team()

    assert result == [
        "Alice",
        "Bob",
        "Charlie",
        "David",
    ]


def test_build_team_maximum_drivers_no_extra_input(monkeypatch):
    inputs = iter([
        "Alice",
        "Bob",
        "Charlie",
        "David",
        "Eve",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    result = _build_team()

    assert len(result) == MAX_DRIVERS

    assert result == [
        "Alice",
        "Bob",
        "Charlie",
        "David",
        "Eve",
    ]


def test_build_team_rejects_duplicate_required_driver(monkeypatch):
    inputs = iter([
        "Alice",
        "alice",
        "Bob",
        "Charlie",
        "",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    result = _build_team()

    assert result == [
        "Alice",
        "Bob",
        "Charlie",
    ]

# ==================================================
# TEAM MANAGEMENT TESTS
# ==================================================

def test_manage_team_success(monkeypatch, valid_team, capsys):
    inputs = iter([
        "David",
        "Eve",
        "Frank",
        "",
        "y",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    original_team = valid_team.copy()

    result = manage_team(valid_team)

    assert result == [
        "David",
        "Eve",
        "Frank",
    ]

    assert valid_team == original_team

    output = capsys.readouterr().out

    assert "TEAM MANAGEMENT" in output
    assert "Team configuration successfully updated!" in output


def test_manage_team_rejected(monkeypatch, valid_team, capsys):
    inputs = iter([
        "David",
        "Eve",
        "Frank",
        "",
        "n",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    result = manage_team(valid_team)

    assert result is None

    output = capsys.readouterr().out

    assert "Team changes discarded." in output


def test_manage_team_invalid_initial_configuration():
    invalid_team = [
        "Alice",
        "Bob",
    ]

    with pytest.raises(
        ValueError,
        match="Invalid initial driver configuration",
    ):
        manage_team(invalid_team)


def test_manage_team_duplicate_initial_configuration():
    invalid_team = [
        "Alice",
        "Bob",
        "alice",
    ]

    with pytest.raises(ValueError):
        manage_team(invalid_team)


@pytest.mark.parametrize(
    "invalid_team",
    [
        [],
        None,
        ["Alice", "Bob"],
        ["Alice", "Bob", "Alice"],
        ["Alice", "Bob", ""],
        ["Alice", "Bob", "Charlie", "David", "Eve", "Frank"],
    ],
)
def test_manage_team_rejects_invalid_initial_team(invalid_team):
    with pytest.raises(ValueError):
        manage_team(invalid_team)


def test_manage_team_rejects_invalid_generated_team(
    monkeypatch,
    valid_team,
):
    monkeypatch.setattr(
        "modules.team._build_team",
        lambda: ["Alice"],
    )

    with pytest.raises(
        ValueError,
        match="Generated team configuration is invalid",
    ):
        manage_team(valid_team)


def test_manage_team_does_not_modify_original(monkeypatch, valid_team):
    original_team = valid_team.copy()

    inputs = iter([
        "David",
        "Eve",
        "Frank",
        "",
        "y",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    manage_team(valid_team)

    assert valid_team == original_team


def test_manage_team_returns_new_list(monkeypatch, valid_team):
    inputs = iter([
        "David",
        "Eve",
        "Frank",
        "",
        "y",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    result = manage_team(valid_team)

    assert result is not valid_team


def test_manage_team_returns_none_when_rejected(
    monkeypatch,
    valid_team,
):
    inputs = iter([
        "David",
        "Eve",
        "Frank",
        "",
        "n",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    assert manage_team(valid_team) is None


def test_manage_team_returns_copy_with_same_values(
    monkeypatch,
    valid_team,
):
    inputs = iter([
        "David",
        "Eve",
        "Frank",
        "",
        "y",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    result = manage_team(valid_team)

    assert result == ["David", "Eve", "Frank"]
    assert result is not None
    assert result is not valid_team

# ==================================================
# INTERRUPTION TESTS
# ==================================================

@pytest.mark.parametrize(
    "exception",
    [
        KeyboardInterrupt,
        EOFError,
    ],
)
def test_manage_team_interruption(
    monkeypatch,
    valid_team,
    capsys,
    exception,
):
    def interrupt(_):
        raise exception

    monkeypatch.setattr(
        "builtins.input",
        interrupt,
    )

    result = manage_team(valid_team)

    assert result is None

    output = capsys.readouterr().out

    assert "Team management cancelled." in output


def test_manage_team_interruption_during_confirmation(
    monkeypatch,
    valid_team,
    capsys,
):
    inputs = iter([
        "David",
        "Eve",
        "Frank",
        "",
    ])

    def mock_input(_):
        try:
            return next(inputs)
        except StopIteration:
            raise KeyboardInterrupt

    monkeypatch.setattr(
        "builtins.input",
        mock_input,
    )

    result = manage_team(valid_team)

    assert result is None

    output = capsys.readouterr().out

    assert "Team management cancelled." in output


def test_manage_team_eof_during_confirmation(
    monkeypatch,
    valid_team,
    capsys,
):
    inputs = iter([
        "David",
        "Eve",
        "Frank",
        "",
    ])

    def mock_input(_):
        try:
            return next(inputs)
        except StopIteration:
            raise EOFError

    monkeypatch.setattr(
        "builtins.input",
        mock_input,
    )

    result = manage_team(valid_team)

    assert result is None

    output = capsys.readouterr().out

    assert "Team management cancelled." in output
