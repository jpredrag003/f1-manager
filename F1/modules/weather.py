# modules/weather.py

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Iterable, Mapping
from functools import lru_cache


TIRE_RECOMMENDATIONS: tuple[tuple[str, str], ...] = (
    ("rain", "Mount wet tires"),
    ("foggy", "Low visibility – drive carefully, medium tires"),
    ("windy", "Monitor conditions – medium tires recommended"),
    ("cold", "Mount hard tires"),
    ("cloudy", "Mount medium tires"),
    ("sunny", "Mount soft tires"),
)

DEFAULT_TIRE_RECOMMENDATION = "Conditions unclear – stay on medium tires"
EOF_MESSAGE = "No weather input provided – stay on medium tires"
WEATHER_PROMPT = "What is the weather like? "

_WHITESPACE_RE = re.compile(r"\s+")
_logger = logging.getLogger("f1_simulator.weather")


def _normalize_text(value: str) -> str:
    """Trim surrounding whitespace, lowercase, and collapse internal whitespace."""
    return _WHITESPACE_RE.sub(" ", value.strip().lower())


def normalize_weather_data(
    data: Mapping[str, object] | None,
) -> dict[str, tuple[str, ...]]:
    """Normalize category keys and extract deduplicated, non-empty keywords."""
    if not isinstance(data, Mapping):
        return {}

    normalized: dict[str, list[str]] = {}

    for raw_key, raw_keywords in data.items():
        if not isinstance(raw_key, str):
            continue

        category = _normalize_text(raw_key)
        if not category:
            continue

        if isinstance(raw_keywords, (str, bytes, bytearray)) or not isinstance(
            raw_keywords, Iterable
        ):
            continue

        keywords = [
            normalized_keyword
            for keyword in raw_keywords
            if isinstance(keyword, str)
            and (normalized_keyword := _normalize_text(keyword))
        ]

        if keywords:
            normalized.setdefault(category, []).extend(keywords)

    return {
        category: tuple(dict.fromkeys(keywords))
        for category, keywords in normalized.items()
    }


@lru_cache(maxsize=256)
def _compile_keyword_pattern(keyword: str) -> re.Pattern[str]:
    """Compile and cache boundary-aware regex pattern for a normalized keyword."""
    return re.compile(rf"(?<!\w){re.escape(keyword)}(?!\w)")


def _matches_keyword(
    normalized_weather: str,
    keyword: str,
    *,
    whole_word: bool = True,
) -> bool:
    """Check whether a normalized keyword matches the normalized weather text."""
    if not keyword:
        return False

    if not whole_word:
        return keyword in normalized_weather

    return _compile_keyword_pattern(keyword).search(normalized_weather) is not None


def recommend_tire(
    weather: str,
    data: Mapping[str, object] | None,
    *,
    whole_word: bool = True,
) -> str:
    """Return a tire recommendation based on weather input and keyword rules.

    Categories are evaluated in strict safety/priority order defined by
    `TIRE_RECOMMENDATIONS` (e.g., rain takes precedence over cold or sunny).
    """
    if not isinstance(whole_word, bool):
        raise TypeError("whole_word must be a bool.")

    if not isinstance(weather, str):
        return DEFAULT_TIRE_RECOMMENDATION

    normalized_weather = _normalize_text(weather)
    if not normalized_weather:
        return DEFAULT_TIRE_RECOMMENDATION

    normalized_data = normalize_weather_data(data)
    if not normalized_data:
        return DEFAULT_TIRE_RECOMMENDATION

    for category, recommendation in TIRE_RECOMMENDATIONS:
        keywords = normalized_data.get(category, ())
        if any(
            _matches_keyword(
                normalized_weather,
                keyword,
                whole_word=whole_word,
            )
            for keyword in keywords
        ):
            return recommendation

    return DEFAULT_TIRE_RECOMMENDATION


def tires(
    data: Mapping[str, object] | None,
    input_func: Callable[[str], str] = input,
    output_func: Callable[[str], None] = print,
    *,
    weather: str | None = None,
    whole_word: bool = True,
    logger: logging.Logger | None = None,
) -> str | None:
    """Resolve weather conditions, emit tire recommendation, and return it."""
    if not isinstance(whole_word, bool):
        raise TypeError("whole_word must be a bool.")

    if not callable(input_func):
        raise TypeError("input_func must be callable.")

    if not callable(output_func):
        raise TypeError("output_func must be callable.")

    if weather is not None and not isinstance(weather, str):
        raise TypeError("weather must be a str or None.")

    if logger is not None and not isinstance(logger, logging.Logger):
        raise TypeError("logger must be a logging.Logger or None.")

    active_logger = logger or _logger

    if not isinstance(data, Mapping) or not data:
        active_logger.warning("Weather data is empty or invalid; fallback rules will be used.")

    if weather is None:
        try:
            weather_input = input_func(WEATHER_PROMPT)
        except EOFError:
            active_logger.warning("EOF received while prompting for weather conditions.")
            output_func(EOF_MESSAGE)
            return None
    else:
        weather_input = weather

    recommendation = recommend_tire(
        weather_input,
        data,
        whole_word=whole_word,
    )
    active_logger.info(
        "Weather resolved | input=%r | recommendation=%r",
        weather_input,
        recommendation,
    )
    output_func(recommendation)
    return recommendation
