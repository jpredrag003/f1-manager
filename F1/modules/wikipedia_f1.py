# modules/wikipedia_f1.py

from __future__ import annotations

import html
import json
import logging
import math
import re
import urllib.error
import urllib.parse
import urllib.request
from contextlib import AbstractContextManager
from typing import Any, Callable, Protocol, cast

from modules.race import RaceRecord, RaceRepositoryError


class SupportsHttpResponse(AbstractContextManager["SupportsHttpResponse"], Protocol):
    """Minimalni interfejs HTTP odgovora koji podržava kontekstni menadžer i čitanje."""

    headers: object
    status: int

    def read(self, size: int | None = ..., /) -> bytes: ...


class UrlOpenCallable(Protocol):
    """Pozivivi interfejs kompatibilan sa urllib.request.urlopen i test fake funkcijama."""

    def __call__(
        self,
        url: urllib.request.Request | str,
        *,
        timeout: float = ...,
    ) -> SupportsHttpResponse: ...


class WikipediaF1Error(RaceRepositoryError):
    """Greška pri preuzimanju ili parsiranju podataka sa Vikipedije."""


class WikipediaF1Repository:
    """Izvor istorijskih F1 podataka sa Vikipedije."""

    API_URL = "https://en.wikipedia.org/w/api.php"
    _LAP_RECORD_ROW_RE = re.compile(
        r"<th\b[^>]*>.*?Lap record.*?</th>\s*<td\b[^>]*>(.*?)</td>",
        flags=re.IGNORECASE | re.DOTALL,
    )
    _TAG_RE = re.compile(r"<[^>]+>")
    _WHITESPACE_RE = re.compile(r"\s+")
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
            raise ValueError("Neispravan konstruktor zapisa trke.")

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
            raise ValueError("Neispravan timeout.")

        if (
            isinstance(max_response_bytes, bool)
            or not isinstance(max_response_bytes, int)
            or max_response_bytes < 1
        ):
            raise ValueError("Neispravno ograničenje veličine odgovora.")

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
                raise WikipediaF1Error(f"Neočekivan HTTP status kod: {status}.")

    def _read_response_bytes(self, response: Any) -> bytes:
        self._validate_http_status(response)

        content_type = self._extract_content_type(getattr(response, "headers", None))
        if "json" not in content_type.casefold():
            self.logger.warning(
                "Neočekivan Content-Type sa Vikipedije: %r",
                content_type,
            )
            raise WikipediaF1Error("Neočekivan tip odgovora sa Vikipedije.")

        read_fn = getattr(response, "read", None)
        if not callable(read_fn):
            raise WikipediaF1Error("Neispravan objekat HTTP odgovora.")

        raw_data = read_fn(self.max_response_bytes + 1)
        if not isinstance(raw_data, (bytes, bytearray)):
            raise WikipediaF1Error("Neočekivan format tela odgovora sa Vikipedije.")

        if len(raw_data) > self.max_response_bytes:
            self.logger.warning(
                "Odgovor sa Vikipedije premašuje limit (%d bajtova).",
                self.max_response_bytes,
            )
            raise WikipediaF1Error("Odgovor sa Vikipedije je prevelik.")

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
            self.logger.error("Mrežna greška pri pozivu ka Vikipediji: %s", exc)
            raise WikipediaF1Error(f"Mrežna greška ka Vikipediji: {exc}") from exc
        except (TimeoutError, OSError) as exc:
            self.logger.error("HTTP/IO greška pri pozivu ka Vikipediji: %s", exc)
            raise WikipediaF1Error(f"HTTP greška ka Vikipediji: {exc}") from exc
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            self.logger.error("Neispravan JSON ili dekodovanje odgovora sa Vikipedije.")
            raise WikipediaF1Error("Neispravan JSON odgovor sa Vikipedije.") from exc

        if not isinstance(payload, dict):
            self.logger.error("JSON odgovor sa Vikipedije nije objekat.")
            raise WikipediaF1Error("Neispravna struktura JSON odgovora.")

        return payload

    def search_page_title(self, track: str) -> str | None:
        """Pronalazi najrelevantniji naslov stranice na Vikipediji za zadatu stazu."""
        clean_track = self._validate_non_empty_str(
            track,
            "Naziv staze ne može biti prazan.",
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
        """Preuzima parsirani HTML sadržaj stranice sa Vikipedije."""
        clean_title = self._validate_non_empty_str(
            title,
            "Naslov stranice ne može biti prazan.",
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
                "Stranica '%s' nema parsirani HTML sadržaj.",
                clean_title,
            )
            raise WikipediaF1Error("Vikipedija stranica nema parsirani tekst.")

        return html_content

    @classmethod
    def _clean_html_text(cls, fragment: str) -> str:
        no_tags = cls._TAG_RE.sub(" ", fragment)
        unescaped = html.unescape(no_tags)
        return cls._WHITESPACE_RE.sub(" ", unescaped).strip()

    @classmethod
    def _extract_year(cls, cleaned_text: str, lap_time: str) -> str:
        """Pokušava da pronađe godinu neposredno uz vreme kruga, inače poslednju godinu."""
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
        """
        Izvlači osnovne podatke o najbržem krugu iz infobox-a ako su prisutni.
        Bezbedno vraća praznu listu ako infobox nema očekivano polje.
        """
        clean_track = self._validate_non_empty_str(
            track,
            "Naziv staze ne može biti prazan.",
        )
        clean_title = self._validate_non_empty_str(
            page_title,
            "Naslov stranice ne može biti prazan.",
        )

        lap_match = self._LAP_RECORD_ROW_RE.search(page_html)
        if not lap_match:
            return []

        cleaned = self._clean_html_text(lap_match.group(1))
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
        """Implementira RecordsProvider interfejs za simulator trke."""
        clean_track = self._validate_non_empty_str(
            track,
            "Naziv staze ne može biti prazan.",
        )

        try:
            self.logger.info("Pretražujem Vikipediju za stazu: %s", clean_track)
            page_title = self.search_page_title(clean_track)
            if page_title is None:
                self.logger.warning(
                    "Nije pronađena Vikipedija stranica za: %s",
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
                "Preuzeto %d zapisa sa Vikipedije za '%s'.",
                len(records),
                page_title,
            )
            return tuple(records)
        except WikipediaF1Error:
            self.logger.exception("Neuspešno preuzimanje podataka sa Vikipedije.")
            return ()