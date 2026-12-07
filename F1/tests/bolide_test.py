# tests/bolide_test.py

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import FrozenInstanceError
from typing import Any

import pytest

from modules.bolide import BolideConfig, BolideManager, bolide


# ==================================================
# BOLIDE CONFIG TESTS
# ==================================================


def test_bolide_config_valid_and_strips_whitespace() -> None:
    config = BolideConfig(
        engine="  Mercedes AMG F1 M16  ",
        chassis=" W17 ",
        tires=" Soft (C5) ",
    )

    assert config.engine == "Mercedes AMG F1 M16"
    assert config.chassis == "W17"
    assert config.tires == "Soft (C5)"


def test_bolide_config_is_immutable() -> None:
    config = BolideConfig(engine="Ferrari", chassis="SF-26", tires="Medium")

    with pytest.raises(FrozenInstanceError):
        config.engine = "Honda"  # type: ignore[misc]


@pytest.mark.parametrize("empty_value", ["", "   ", "\t\n"])
@pytest.mark.parametrize("field_name", ["engine", "chassis", "tires"])
def test_bolide_config_rejects_empty_fields(
    field_name: str, empty_value: str
) -> None:
    kwargs: dict[str, Any] = {
        "engine": "Ferrari",
        "chassis": "SF-26",
        "tires": "Soft",
        field_name: empty_value,
    }

    with pytest.raises(ValueError, match=f"{field_name.capitalize()} cannot be empty."):
        BolideConfig(**kwargs)


@pytest.mark.parametrize("bad_value", [123, None, ["Ferrari"], ("Soft",)])
@pytest.mark.parametrize("field_name", ["engine", "chassis", "tires"])
def test_bolide_config_rejects_non_string_fields(
    field_name: str, bad_value: Any
) -> None:
    kwargs: dict[str, Any] = {
        "engine": "Ferrari",
        "chassis": "SF-26",
        "tires": "Soft",
        field_name: bad_value,
    }

    with pytest.raises(TypeError, match=f"{field_name.capitalize()} must be a string."):
        BolideConfig(**kwargs)


# ==================================================
# BOLIDE MANAGER INIT & DISPLAY TESTS
# ==================================================


@pytest.mark.parametrize("bad_input_func", [None, "input", 42])
def test_manager_rejects_non_callable_input_func(bad_input_func: Any) -> None:
    with pytest.raises(TypeError, match="input_func must be callable."):
        BolideManager(input_func=bad_input_func)


@pytest.mark.parametrize("bad_output_func", [None, "print", 42])
def test_manager_rejects_non_callable_output_func(bad_output_func: Any) -> None:
    with pytest.raises(TypeError, match="output_func must be callable."):
        BolideManager(output_func=bad_output_func)


def test_manager_display_formats_output_in_expected_order() -> None:
    messages: list[str] = []
    manager = BolideManager(output_func=messages.append)
    config = BolideConfig(
        engine="Red Bull Ford",
        chassis="RB22",
        tires="Hard",
    )

    manager.display(config)

    assert len(messages) == 7
    assert messages[0] == "\n" + "=" * 45
    assert messages[1] == "          BOLIDE CONFIGURATION"
    assert messages[2] == "=" * 45
    assert messages[3] == "Engine:  Red Bull Ford"
    assert messages[4] == "Chassis: RB22"
    assert messages[5] == "Tires:   Hard"
    assert messages[6] == "=" * 45


@pytest.mark.parametrize("invalid_config", ["not a config", None, {"engine": "x"}])
def test_manager_display_rejects_non_bolide_config(invalid_config: Any) -> None:
    manager = BolideManager(output_func=lambda *_: None)

    with pytest.raises(TypeError, match="config must be a BolideConfig instance."):
        manager.display(invalid_config)


# ==================================================
# COLLECT & PUBLIC API TESTS
# ==================================================


def test_manager_collect_retries_on_empty_input_and_records_prompts() -> None:
    answers = iter(["", "   ", "  Honda  ", "\t", "MCL40", "  Intermediates  "])
    prompts_seen: list[str] = []
    outputs: list[str] = []

    def fake_input(prompt: str) -> str:
        prompts_seen.append(prompt)
        return next(answers)

    manager = BolideManager(input_func=fake_input, output_func=outputs.append)
    config = manager.collect()

    assert config == BolideConfig(
        engine="Honda",
        chassis="MCL40",
        tires="Intermediates",
    )
    assert outputs.count("Input cannot be empty!") == 3
    assert prompts_seen == [
        "What engine? ",
        "What engine? ",
        "What engine? ",
        "What chassis? ",
        "What chassis? ",
        "What tires? ",
    ]


def test_manager_collect_raises_type_error_when_input_returns_non_str() -> None:
    answers: Iterator[Any] = iter(["Ferrari", 999])
    manager = BolideManager(
        input_func=lambda _: next(answers),
        output_func=lambda *_: None,
    )

    with pytest.raises(TypeError, match="Input must be a string."):
        manager.collect()


def test_manager_collect_raises_runtime_error_on_exhausted_input() -> None:
    answers = iter(["Ferrari"])
    manager = BolideManager(
        input_func=lambda _: next(answers),
        output_func=lambda *_: None,
    )

    with pytest.raises(RuntimeError, match="generator raised StopIteration"):
        manager.collect()


def test_bolide_end_to_end() -> None:
    inputs = iter(["Alpine", "A526", "Soft"])
    printed: list[str] = []

    result = bolide(
        input_func=lambda _: next(inputs),
        output_func=lambda *args, **_: printed.append(
            " ".join(str(a) for a in args)
        ),
    )

    joined = "\n".join(printed)
    assert isinstance(result, BolideConfig)
    assert result == BolideConfig(engine="Alpine", chassis="A526", tires="Soft")
    assert "Engine:  Alpine" in joined
    assert "Chassis: A526" in joined
    assert "Tires:   Soft" in joined