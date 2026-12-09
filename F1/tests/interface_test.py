# tests/interface_test.py

from __future__ import annotations

import importlib
import importlib.util
import sys
import types
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

import pytest


class _StubEngineMode(str, Enum):
    RACE = "RACE"
    QUALY = "QUALY"
    ECO = "ECO"


@dataclass
class _StubBolideConfig:
    tires: str = "medium"


@dataclass
class _StubFuelResult:
    fuel_per_lap: float = 1.8
    total_fuel: float = 90.0


@dataclass
class _StubRaceConfig:
    records_file: Path = Path("records.csv")
    results_file: Path = Path("results.txt")
    number_of_drivers: int = 5
    min_time: float = 0.001
    max_time: float = 10000.0
    encoding: str = "utf-8"
    api_timeout: float = 20.0


class _StubJolpicaRaceRepository:
    def __init__(self, logger: Any, timeout: float = 20.0, max_response_bytes: int = 5_000_000) -> None:
        self.logger = logger
        self.timeout = timeout
        self.max_response_bytes = max_response_bytes

    def load_records(self, track: str) -> tuple[Any, ...]:
        return ()


class _StubRaceRepository:
    def __init__(self, config: Any, logger: Any) -> None:
        self.config = config
        self.logger = logger

    def load_records(self, track: str) -> tuple[Any, ...]:
        return ()


class _StubFallbackRecordsProvider:
    def __init__(self, primary: Any, fallback: Any, logger: Any) -> None:
        self.primary = primary
        self.fallback = fallback
        self.logger = logger

    def load_records(self, track: str) -> tuple[Any, ...]:
        return self.fallback.load_records(track)


def _validate_driver_names_stub(drivers: Any) -> tuple[str, ...]:
    if isinstance(drivers, (str, bytes, bytearray)) or not isinstance(drivers, (list, tuple)):
        raise TypeError("Invalid drivers.")
    if not drivers:
        raise ValueError("Empty drivers.")
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in drivers:
        if not isinstance(item, str) or not item.strip():
            raise ValueError("Invalid driver name.")
        stripped = item.strip()
        key = stripped.casefold()
        if key in seen:
            raise ValueError("Duplicate driver.")
        seen.add(key)
        cleaned.append(stripped)
    return tuple(cleaned)


@pytest.fixture
def sim_module(monkeypatch: pytest.MonkeyPatch):
    """Loads `interface` with isolated `modules.*` stubs per test."""
    project_root = Path(__file__).resolve().parent.parent
    monkeypatch.syspath_prepend(str(project_root))

    modules_spec: dict[str, dict[str, Any]] = {
        "modules": {},
        "modules.driver_validation": {
            "validate_driver_names": _validate_driver_names_stub,
        },
        "modules.tires": {
            "TireWearStep": dict,
            "tire_simulation": lambda *a, **kw: (),
        },
        "modules.weather": {
            "normalize_weather_data": lambda data: {},
            "tires": lambda *a, **kw: None,
        },
        "modules.box": {"problem": lambda *a, **kw: None},
        "modules.engine": {
            "EngineMode": _StubEngineMode,
            "mode": lambda *a, **kw: None,
        },
        "modules.bolide": {
            "BolideConfig": _StubBolideConfig,
            "bolide": lambda *a, **kw: None,
        },
        "modules.team": {"manage_team": lambda drivers: list(drivers)},
        "modules.fuel": {
            "FuelResult": _StubFuelResult,
            "fuel": lambda *a, **kw: None,
        },
        "modules.fastlap": {
            "fastlap": lambda drivers: {d: 80.0 for d in drivers},
            "display_fastlap": lambda results: None,
        },
        "modules.race": {
            "FallbackRecordsProvider": _StubFallbackRecordsProvider,
            "JolpicaRaceRepository": _StubJolpicaRaceRepository,
            "RaceConfig": _StubRaceConfig,
            "RaceRepository": _StubRaceRepository,
            "race": lambda *a, **kw: (),
        },
        "modules.comptetition": {
            "analytics": lambda ours, comp: {
                "common": sorted(ours & comp),
                "exclusive": sorted(ours - comp),
                "competition_only": sorted(comp - ours),
            }
        },
        "modules.qualifying": {"analytics": lambda *a, **kw: None},
        "modules.consumption": {"consumption": lambda *a, **kw: None},
    }

    for mod_name, attrs in modules_spec.items():
        is_pkg = mod_name == "modules"
        stub = types.ModuleType(mod_name)
        stub.__spec__ = importlib.util.spec_from_loader(
            mod_name,
            loader=None,
            is_package=is_pkg,
        )
        if is_pkg:
            stub.__path__ = [str(project_root / "modules")]
        for attr_name, attr_val in attrs.items():
            setattr(stub, attr_name, attr_val)
        monkeypatch.setitem(sys.modules, mod_name, stub)

    monkeypatch.delitem(sys.modules, "interface", raising=False)
    return importlib.import_module("interface")


def test_main_keyboard_interrupt_before_run(
    sim_module: types.ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    cfg = sim_module.AppConfig(base_dir=tmp_path)
    monkeypatch.setattr(sim_module, "AppConfig", lambda: cfg)
    monkeypatch.setattr(
        sim_module.Simulator,
        "get_input",
        staticmethod(lambda _prompt: (_ for _ in ()).throw(KeyboardInterrupt())),
    )

    sim_module.main()
    out = capsys.readouterr().out
    assert "Program terminated." in out


def test_main_unexpected_error_logs_critical(
    sim_module: types.ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    cfg = sim_module.AppConfig(base_dir=tmp_path)
    monkeypatch.setattr(sim_module, "AppConfig", lambda: cfg)
    monkeypatch.setattr(
        sim_module.Simulator,
        "get_input",
        staticmethod(lambda _prompt: (_ for _ in ()).throw(RuntimeError("boom"))),
    )

    sim_module.main()
    out = capsys.readouterr().out
    assert "Critical error!" in out