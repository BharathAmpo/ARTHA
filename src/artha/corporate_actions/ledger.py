"""Official NSE corporate-action ledger ingestion and normalization."""

from __future__ import annotations

import csv
import json
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener

PAGE_URL = "https://www.nseindia.com/companies-listing/corporate-filings-actions"
API_URL = "https://www.nseindia.com/api/corporates-corporateActions"
ANNOUNCEMENTS_API_URL = "https://www.nseindia.com/api/corporate-announcements"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 Chrome/131.0 Safari/537.36"
)
FIELDS = (
    "symbol",
    "isin",
    "company",
    "series",
    "action_type",
    "purpose",
    "ex_date",
    "record_date",
    "face_value",
    "ratio_new",
    "ratio_existing",
    "cash_amount",
    "announced_date",
    "announcement_source_url",
    "source_url",
    "retrieved_at",
)


def _parse_nse_date(value: str | None) -> str:
    if not value or value == "-":
        return ""
    return datetime.strptime(value, "%d-%b-%Y").date().isoformat()


def _first_decimal(patterns: tuple[str, ...], text: str) -> str:
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return str(Decimal(match.group(1)))
    return ""


def classify_purpose(purpose: str) -> tuple[str, str, str, str]:
    """Return action type, new ratio, existing ratio and cash amount."""
    lower = purpose.lower()
    ratio = re.search(r"(\d+)\s*:\s*(\d+)", purpose)
    ratio_new = ratio.group(1) if ratio else ""
    ratio_existing = ratio.group(2) if ratio else ""
    cash_amount = ""

    if "bonus" in lower and any(
        instrument in lower
        for instrument in ("ncrps", "preference share", "debenture", "warrant")
    ):
        return "other", "", "", cash_amount
    if "bonus" in lower:
        return "bonus", ratio_new, ratio_existing, cash_amount
    if any(word in lower for word in ("split", "sub-division", "sub division")):
        amounts = re.findall(
            r"(?:rs\.?|re|inr)\s*(\d+(?:\.\d+)?)", purpose, re.IGNORECASE
        )
        if len(amounts) >= 2:
            old_face, new_face = (Decimal(amounts[-2]), Decimal(amounts[-1]))
            if new_face > 0:
                ratio_new = str(int(old_face / new_face))
                ratio_existing = "1"
        return "split", ratio_new, ratio_existing, cash_amount
    if "dividend" in lower:
        cash_amount = _first_decimal(
            (
                r"(?:rs\.?|inr)\s*(\d+(?:\.\d+)?)\s*(?:per|/-)",
                r"(?:dividend).*?(?:rs\.?|inr)\s*(\d+(?:\.\d+)?)",
                r"(?:re)\s*(\d+(?:\.\d+)?)\s*per",
            ),
            purpose,
        )
        return "dividend", "", "", cash_amount
    if "right" in lower:
        return "rights", ratio_new, ratio_existing, cash_amount
    if "demerger" in lower or "spin" in lower:
        return "demerger", ratio_new, ratio_existing, cash_amount
    if "merger" in lower or "amalgamation" in lower:
        return "merger", ratio_new, ratio_existing, cash_amount
    if "interest" in lower:
        return "interest", "", "", cash_amount
    return "other", ratio_new, ratio_existing, cash_amount


def normalize_actions(
    payload: bytes,
    *,
    universe_symbols: frozenset[str],
    source_url: str,
    retrieved_at: str,
    known_announcements: dict[tuple[str, str, str], tuple[str, str]] | None = None,
) -> list[dict[str, str]]:
    records = json.loads(payload)
    if not isinstance(records, list):
        raise TypeError("NSE corporate-action response is not a list")
    known_announcements = known_announcements or {}
    rows: list[dict[str, str]] = []
    for record in records:
        symbol = str(record.get("symbol", "")).strip()
        series = str(record.get("series", "")).strip()
        if symbol not in universe_symbols or series != "EQ":
            continue
        purpose = str(record.get("subject", "")).strip()
        action_type, ratio_new, ratio_existing, cash_amount = classify_purpose(purpose)
        ex_date = _parse_nse_date(record.get("exDate"))
        known_date, known_url = known_announcements.get(
            (symbol, action_type, ex_date), ("", "")
        )
        row = {
            "symbol": symbol,
            "isin": str(record.get("isin", "")).strip(),
            "company": str(record.get("comp", "")).strip(),
            "series": series,
            "action_type": action_type,
            "purpose": purpose,
            "ex_date": ex_date,
            "record_date": _parse_nse_date(record.get("recDate")),
            "face_value": str(record.get("faceVal", "")).strip(),
            "ratio_new": ratio_new,
            "ratio_existing": ratio_existing,
            "cash_amount": cash_amount,
            "announced_date": known_date,
            "announcement_source_url": known_url,
            "source_url": source_url,
            "retrieved_at": retrieved_at,
        }
        rows.append(row)
    rows.sort(key=lambda row: (row["ex_date"], row["symbol"], row["purpose"]))
    return rows


def load_known_announcements(
    path: Path | None,
) -> dict[tuple[str, str, str], tuple[str, str]]:
    if path is None or not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as handle:
        return {
            (
                row["symbol"].strip(),
                row["action_type"].strip().lower(),
                row["ex_date"].strip(),
            ): (
                row.get("announced_date", "").strip(),
                row.get("source_url", "").strip(),
            )
            for row in csv.DictReader(handle)
        }


def _enrich_announcement_dates(
    rows: list[dict[str, str]], *, opener: object, headers: dict[str, str]
) -> None:
    for row in rows:
        if row["action_type"] not in {"bonus", "split"} or row["announced_date"]:
            continue
        ex_date = date.fromisoformat(row["ex_date"])
        query = urlencode(
            {
                "index": "equities",
                "from_date": (ex_date - timedelta(days=365)).strftime("%d-%m-%Y"),
                "to_date": ex_date.strftime("%d-%m-%Y"),
                "symbol": row["symbol"],
            }
        )
        url = f"{ANNOUNCEMENTS_API_URL}?{query}"
        response = opener.open(
            Request(url, headers={**headers, "Referer": PAGE_URL}), timeout=60
        )
        announcements = json.loads(response.read())
        keywords = (
            ("bonus",) if row["action_type"] == "bonus" else ("split", "sub-division", "sub division")
        )
        matches: list[tuple[datetime, str]] = []
        for item in announcements:
            searchable = " ".join(
                (str(item.get("desc", "")), str(item.get("attchmntText", "")))
            ).lower()
            if not any(keyword in searchable for keyword in keywords):
                continue
            announced = datetime.strptime(item["an_dt"], "%d-%b-%Y %H:%M:%S")
            if announced.date() <= ex_date:
                matches.append((announced, str(item.get("attchmntFile", ""))))
        if matches:
            announced, attachment = min(matches)
            row["announced_date"] = announced.date().isoformat()
            row["announcement_source_url"] = attachment or url


def fetch_corporate_action_ledger(
    *,
    start_date: date,
    end_date: date,
    universe_path: Path,
    output_path: Path,
    known_actions_path: Path | None = None,
    membership_changes_path: Path | None = None,
) -> list[dict[str, str]]:
    if end_date < start_date:
        raise ValueError("end_date must be on or after start_date")
    with universe_path.open(newline="", encoding="utf-8") as handle:
        universe_symbols = {row["symbol"].strip() for row in csv.DictReader(handle)}
    if membership_changes_path is not None:
        with membership_changes_path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                universe_symbols.add(row["removed_symbol"].strip())
                universe_symbols.add(row["added_symbol"].strip())
    query = urlencode(
        {
            "index": "equities",
            "from_date": start_date.strftime("%d-%m-%Y"),
            "to_date": end_date.strftime("%d-%m-%Y"),
        }
    )
    source_url = f"{API_URL}?{query}"
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json,text/plain,*/*"}
    opener = build_opener(HTTPCookieProcessor(CookieJar()))
    opener.open(Request(PAGE_URL, headers=headers), timeout=30).read()
    response = opener.open(
        Request(source_url, headers={**headers, "Referer": PAGE_URL}), timeout=60
    )
    payload = response.read()
    retrieved_at = datetime.now(UTC).isoformat()
    rows = normalize_actions(
        payload,
        universe_symbols=frozenset(universe_symbols),
        source_url=source_url,
        retrieved_at=retrieved_at,
        known_announcements=load_known_announcements(known_actions_path),
    )
    _enrich_announcement_dates(rows, opener=opener, headers=headers)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    raw_path = output_path.with_suffix(".source.json")
    raw_path.write_bytes(payload)
    return rows
