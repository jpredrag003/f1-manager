# modules/wikipedia_f1.py

from __future__ import annotations

import json
import logging
import math
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from contextlib import AbstractContextManager
from html.parser import HTMLParser
from typing import Any, Protocol, cast

from modules.race import RaceRecord, RaceRepositoryError


class SupportsHttpResponse(AbstractContextManager["SupportsHttpResponse"], Protocol):
    """Minimal HTTP response interface supporting context manager and reading."""

    headers: object
    status: int

    def read(self, size: int | None = ..., /) -> bytes: ...


class UrlOpenCallable(Protocol):
    """Callable compatible with urllib.request.urlopen and test fakes."""

    def __call__(
        self,
        url: urllib.request.Request | str,
        *,
        timeout: float = ...,
    ) -> SupportsHttpResponse: ...


class WikipediaF1Error(RaceRepositoryError):
    """Error while fetching or parsing data from Wikipedia."""


class _LapRecordTableParser(HTMLParser):
    """Parses HTML tables and extracts <td> cell text for rows with 'Lap record' <th>."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._row_stack: list[dict[str, Any]] = []
        self._th_depth = 0
        self._td_stack: list[list[str]] = []
        self._th_chunks: list[str] = []
        self.matched_cells: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_name = tag.lower()
        if tag_name == "tr":
            self._row_stack.append({"matched": False, "cells": []})
        elif tag_name == "th" and self._row_stack:
            if self._th_depth == 0:
                self._th_chunks.clear()
            self._th_depth += 1
        elif tag_name == "td" and self._row_stack:
            self._td_stack.append([])

    def handle_endtag(self, tag: str) -> None:
        tag_name = tag.lower()
        if tag_name == "th" and self._th_depth > 0:
            self._th_depth -= 1
            if self._th_depth == 0:
                header_text = " ".join("".join(self._th_chunks).split()).casefold()
                self._th_chunks.clear()
                if "lap record" in header_text and self._row_stack:
                    self._row_stack[-1]["matched"] = True
        elif tag_name == "td" and self._td_stack:
            finished_chunks = self._td_stack.pop()
            if len(self._td_stack) == 0:
                cell_text = " ".join("".join(finished_chunks).split())
                if cell_text and self._row_stack:
                    self._row_stack[-1]["cells"].append(cell_text)
        elif tag_name == "tr" and self._row_stack:
            row = self._row_stack.pop()
            if row["matched"] and row["cells"]:
                self.matched_cells.append(" ".join(row["cells"]))

    def handle_data(self, data: str) -> None:
        if self._th_depth > 0:
            self._th_chunks.append(data)
        elif self._td_stack:
            self._td_stack[-1].append(data)


class WikipediaF1Repository:
    """Historical Formula 1 circuit records source backed by Wikipedia."""

    API_URL = "https://en.wikipedia.org/w/api.php"
    _LAP_TIME_RE = re.compile(r"\b(?:\d+:\d+\.\d+|\d+\.\d+)\b")
    _YEAR_RE = re.compile(r"\b(?:19\d\d|20\d\d)\b")

    def __init__(
        self,
        logger: logging.Logger,
        timeout: float = 20.0,
        max_response_bytes: int = 5_000_000,
        urlopen: UrlOpenCallable | None = None,
        record_factory: Callable[..., RaceRecord] = RaceRecord,
    ) -> None:
        self._validate_init_params(timeout, max_response_bytes)
        if not callable(record_factory):
            raise ValueError("Invalid race record factory (konstruktor).")

        self.logger = logger
        self.timeout = float(timeout)
        self.max_response_bytes = max_response_bytes
        self._record_factory = record_factory
        self._urlopen: UrlOpenCallable = (
            urlopen
            if urlopen is not None
            else cast(UrlOpenCallable, urllib.request.urlopen)
        )

    @staticmethod
    def _validate_init_params(timeout: float, max_response_bytes: int) -> None:
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError("Invalid timeout.")

        if (
            isinstance(max_response_bytes, bool)
            or not isinstance(max_response_bytes, int)
            or max_response_bytes < 1
        ):
            raise ValueError("Invalid response size limit (ograničenje veličine).")

    @staticmethod
    def _validate_non_empty_str(value: str, error_message: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(error_message)
        return value.strip()

    def _build_api_url(self, params: dict[str, str]) -> str:
        query = urllib.parse.urlencode(params)
        return f"{self.API_URL}?{query}"

    @staticmethod
    def _extract_content_type(headers: object) -> str:
        if headers is None:
            return ""
        getter = getattr(headers, "get", None)
        if callable(getter):
            value = getter("Content-Type", "")
            return "" if value is None else str(value)
        return ""

    @staticmethod
    def _validate_http_status(response: Any) -> None:
        status = getattr(response, "status", None)
        if isinstance(status, int) and not isinstance(status, bool):
            if status < 200 or status >= 300:
                raise WikipediaF1Error(f"Unexpected HTTP status code: {status}.")

    def _read_response_bytes(self, response: Any) -> bytes:
        self._validate_http_status(response)

        content_type = self._extract_content_type(getattr(response, "headers", None))
        if "json" not in content_type.casefold():
            self.logger.warning(
                "Unexpected Content-Type from Wikipedia: %r",
                content_type,
            )
            raise WikipediaF1Error("Unexpected response type (tip odgovora) from Wikipedia.")

        read_fn = getattr(response, "read", None)
        if not callable(read_fn):
            raise WikipediaF1Error("Invalid HTTP response object.")

        raw_data = read_fn(self.max_response_bytes + 1)
        if not isinstance(raw_data, (bytes, bytearray)):
            raise WikipediaF1Error("Unexpected response body format from Wikipedia.")

        if len(raw_data) > self.max_response_bytes:
            self.logger.warning(
                "Wikipedia response exceeded limit (%d bytes).",
                self.max_response_bytes,
            )
            raise WikipediaF1Error("Wikipedia response is too large.")

        return bytes(raw_data)

    def _request_json(self, params: dict[str, str]) -> dict[str, Any]:
        url = self._build_api_url(params)
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "F1RaceSimulator/4.0 (educational project)",
                "Accept": "application/json",
            },
        )

        try:
            with self._urlopen(request, timeout=self.timeout) as response:
                raw_data = self._read_response_bytes(response)
            payload = json.loads(raw_data.decode("utf-8"))
        except WikipediaF1Error:
            raise
        except urllib.error.URLError as exc:
            self.logger.error("Network error calling Wikipedia: %s", exc)
            raise WikipediaF1Error(f"Mrežna greška calling Wikipedia: {exc}") from exc
        except (TimeoutError, OSError) as exc:
            self.logger.error("HTTP/IO error calling Wikipedia: %s", exc)
            raise WikipediaF1Error(f"HTTP error calling Wikipedia: {exc}") from exc
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            self.logger.error("Invalid JSON or encoding in Wikipedia response.")
            raise WikipediaF1Error("Invalid JSON odgovor from Wikipedia.") from exc

        if not isinstance(payload, dict):
            self.logger.error("Wikipedia JSON response is not a JSON object.")
            raise WikipediaF1Error("Invalid JSON response structure.")

        return payload

    def search_page_title(self, track: str) -> str | None:
        """Finds the most relevant Wikipedia page title for the given track."""
        clean_track = self._validate_non_empty_str(
            track,
            "Track name cannot be empty.",
        )

        payload = self._request_json(
            {
                "action": "query",
                "list": "search",
                "srsearch": f"{clean_track} Formula One circuit",
                "srlimit": "1",
                "format": "json",
            }
        )

        query_block = payload.get("query")
        if not isinstance(query_block, dict):
            return None

        results = query_block.get("search")
        if not isinstance(results, list) or not results:
            return None

        first_result = results[0]
        if not isinstance(first_result, dict):
            return None

        title = first_result.get("title")
        return title.strip() if isinstance(title, str) and title.strip() else None

    def fetch_page_html(self, title: str) -> str:
        """Fetches parsed HTML content for a Wikipedia page."""
        clean_title = self._validate_non_empty_str(
            title,
            "Page title cannot be empty.",
        )

        payload = self._request_json(
            {
                "action": "parse",
                "page": clean_title,
                "prop": "text",
                "format": "json",
            }
        )

        parse_block = payload.get("parse")
        text_block = parse_block.get("text") if isinstance(parse_block, dict) else None
        html_content = text_block.get("*") if isinstance(text_block, dict) else None

        if not isinstance(html_content, str) or not html_content.strip():
            self.logger.warning(
                "Page '%s' has no parsed HTML content.",
                clean_title,
            )
            raise WikipediaF1Error("Wikipedia page has no parsirani tekst.")

        return html_content

    @classmethod
    def _extract_lap_record_cell(cls, page_html: str) -> str | None:
        """Extracts cleaned cell text from the 'Lap record' row without crossing row boundaries."""
        if not isinstance(page_html, str) or not page_html.strip():
            return None

        parser = _LapRecordTableParser()
        parser.feed(page_html)
        parser.close()

        if not parser.matched_cells:
            return None
        return parser.matched_cells[0]

    @classmethod
    def _extract_year(cls, cleaned_text: str, lap_time: str) -> str:
        """Extracts year near lap time, falling back to the last year in text."""
        after_time = cleaned_text.split(lap_time, maxsplit=1)[-1]
        years_after = cls._YEAR_RE.findall(after_time)
        if years_after:
            return years_after[0]

        all_years = cls._YEAR_RE.findall(cleaned_text)
        return all_years[-1] if all_years else "Unknown"

    def parse_fastest_lap_summary(
        self,
        page_html: str,
        track: str,
        page_title: str,
    ) -> list[RaceRecord]:
        """Extracts fastest lap summary from HTML infobox rows using <tr>/<th>/<td>."""
        clean_track = self._validate_non_empty_str(
            track,
            "Track name cannot be empty.",
        )
        clean_title = self._validate_non_empty_str(
            page_title,
            "Page title cannot be empty.",
        )

        cleaned = self._extract_lap_record_cell(page_html)
        if not cleaned:
            return []

        time_match = self._LAP_TIME_RE.search(cleaned)
        if not time_match:
            return []

        lap_time = time_match.group(0)
        year = self._extract_year(cleaned, lap_time)

        return [
            self._record_factory(
                track=clean_title,
                grand_prix=clean_track,
                time=lap_time,
                driver="Wikipedia Infobox",
                team="Unknown",
                year=year,
            )
        ]

    def load_records(self, track: str) -> tuple[RaceRecord, ...]:
        """Implements RecordsProvider for the race simulator."""
        clean_track = self._validate_non_empty_str(
            track,
            "Track name cannot be empty.",
        )

        try:
            self.logger.info("Searching Wikipedia for track: %s", clean_track)
            page_title = self.search_page_title(clean_track)
            if page_title is None:
                self.logger.warning(
                    "Wikipedia page not found for: %s",
                    clean_track,
                )
                return ()

            page_html = self.fetch_page_html(page_title)
            records = self.parse_fastest_lap_summary(
                page_html=page_html,
                track=clean_track,
                page_title=page_title,
            )
            self.logger.info(
                "Retrieved %d records from Wikipedia for '%s'.",
                len(records),
                page_title,
            )
            return tuple(records)
        except WikipediaF1Error:
            self.logger.exception("Failed to retrieve records from Wikipedia.")
            return ()