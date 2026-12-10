"""Extract Nifty 500 changes from official NSE Indices press releases."""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import date
from html.parser import HTMLParser
from itertools import zip_longest
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from pypdf import PdfReader


class _ReleaseLinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            self._href = dict(attrs).get("href")
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href is not None:
            self.links.append((self._href, " ".join("".join(self._text).split())))
            self._href = None
            self._text = []


def _download_text(source_url: str) -> str:
    request = Request(source_url, headers={"User-Agent": "ARTHA research/0.1"})
    with urlopen(request, timeout=60) as response:
        payload = response.read()
    reader = PdfReader(io.BytesIO(payload))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _effective_date(title: str) -> date | None:
    match = re.search(
        r"(?:w\.e\.f\.?|effective from)\s*([A-Za-z]+)\s+(\d{1,2}),?\s+(20\d{2})",
        title,
        re.IGNORECASE,
    )
    if not match:
        return None
    month = {
        name: index
        for index, name in enumerate(
            ("", "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
        )
    }[match.group(1).lower()]
    return date(int(match.group(3)), month, int(match.group(2)))


def parse_nifty500_section(text: str) -> tuple[list[str], list[str]]:
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    heading = re.compile(
        r"(?:\d+|[a-z])\)\s*Nifty\s+.+$",
        re.IGNORECASE,
    )
    nifty500_heading = re.compile(
        r"(?:\d+|[a-z])\)\s*Nifty\s*500(?:\s+Index)?$",
        re.IGNORECASE,
    )
    candidates = [
        index for index, line in enumerate(lines) if nifty500_heading.search(line)
    ]
    if not candidates:
        raise ValueError("Press release has no Nifty 500 section")
    sections: list[list[str]] = []
    for start in candidates:
        end = next(
            (
                index
                for index in range(start + 1, len(lines))
                if heading.search(lines[index])
            ),
            len(lines),
        )
        candidate = lines[start + 1 : end]
        candidate_text = "\n".join(candidate).lower()
        if re.search(
            r"(?:companies|company|scrips|scrip)\s+(?:are|is)\s+being excluded",
            candidate_text,
        ) or re.search(
            r"(?:companies|company|scrips|scrip)\s+(?:are|is)\s+being included",
            candidate_text,
        ):
            sections.append(candidate)
    if not sections:
        raise ValueError("Press release has no Nifty 500 replacement section")
    removed: list[str] = []
    added: list[str] = []
    for section in sections:
        target: list[str] | None = None
        for line in section:
            lower = line.lower()
            if re.search(
                r"(?:companies|company|scrips|scrip)\s+(?:are|is)\s+being excluded",
                lower,
            ):
                target = removed
                continue
            if re.search(
                r"(?:companies|company|scrips|scrip)\s+(?:are|is)\s+being included",
                lower,
            ):
                target = added
                continue
            if target is None or line.startswith(("Sr. No.", "Note")):
                continue
            match = re.match(r"^\d+\s+.+\s+([A-Z0-9&-]+)(?:\*|#)?$", line)
            if match:
                target.append(match.group(1))
    if not removed and not added:
        raise ValueError(
            f"Unbalanced Nifty 500 extraction: removed={len(removed)}, added={len(added)}"
        )
    return removed, added


def extract_release(*, effective_date: date, source_url: str, output_path: Path) -> Path:
    text = _download_text(source_url)
    removed, added = parse_nifty500_section(text)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["effective_date", "removed_symbol", "added_symbol", "source_url"],
        )
        writer.writeheader()
        for removed_symbol, added_symbol in zip_longest(removed, added, fillvalue=""):
            writer.writerow(
                {
                    "effective_date": effective_date.isoformat(),
                    "removed_symbol": removed_symbol,
                    "added_symbol": added_symbol,
                    "source_url": source_url,
                }
            )
    return output_path


def scan_release_archive(
    *, start_year: int, end_year: int, output_directory: Path, inventory_path: Path
) -> Path:
    """Extract standard Nifty 500 replacements and inventory manual-review releases."""
    archive_url = "https://www.niftyindices.com/press-release"
    request = Request(archive_url, headers={"User-Agent": "ARTHA research/0.1"})
    with urlopen(request, timeout=60) as response:
        html = response.read().decode("utf-8", errors="replace")
    parser = _ReleaseLinkParser()
    parser.feed(html)
    output_directory.mkdir(parents=True, exist_ok=True)
    inventory: list[dict[str, str]] = []
    ignored_terms = ("SME", "IPO", "Fixed Income", "Bond", "Shariah")
    for href, title in parser.links:
        announced = re.search(r"ind_prs\d{4}(20\d{2})", href, re.IGNORECASE)
        if not announced or not start_year <= int(announced.group(1)) <= end_year:
            continue
        if not re.search(
            r"replacement|exclusion|corporate adjustment|change in (?:the )?.*indices",
            title,
            re.IGNORECASE,
        ):
            continue
        if any(term.lower() in title.lower() for term in ignored_terms):
            continue
        source_url = urljoin(archive_url, href)
        effective = _effective_date(title)
        text: str | None = None
        if effective is None:
            try:
                text = _download_text(source_url)
            except (OSError, ValueError) as exc:
                inventory.append(
                    {"title": title, "url": source_url, "status": f"manual_download: {exc}"}
                )
                continue
            effective = _effective_date(text)
            if effective is None:
                inventory.append({"title": title, "url": source_url, "status": "manual_date"})
                continue
        try:
            if text is None:
                text = _download_text(source_url)
            removed, added = parse_nifty500_section(text)
        except ValueError as exc:
            inventory.append({"title": title, "url": source_url, "status": f"manual: {exc}"})
            continue
        stem = Path(href).stem.lower()
        output = output_directory / f"{effective.isoformat()}-{stem}.csv"
        with output.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["effective_date", "removed_symbol", "added_symbol", "source_url"])
            writer.writeheader()
            for removed_symbol, added_symbol in zip_longest(
                removed, added, fillvalue=""
            ):
                writer.writerow({"effective_date": effective.isoformat(), "removed_symbol": removed_symbol, "added_symbol": added_symbol, "source_url": source_url})
        inventory.append({"title": title, "url": source_url, "status": "extracted", "output": output.as_posix()})
    inventory_path.parent.mkdir(parents=True, exist_ok=True)
    inventory_path.write_text(json.dumps(inventory, indent=2), encoding="utf-8")
    return inventory_path


def merge_release_ledgers(
    *, release_directory: Path, included_paths: tuple[Path, ...], output_path: Path
) -> Path:
    """Merge extracted release CSVs into one sorted, de-duplicated audit ledger."""
    fieldnames = ["effective_date", "removed_symbol", "added_symbol", "source_url"]
    rows: dict[tuple[str, str, str], str] = {}
    paths = tuple(sorted(release_directory.rglob("*.csv"))) + included_paths
    for path in paths:
        with path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                values = tuple(row[field].strip() for field in fieldnames)
                date.fromisoformat(values[0])
                if (not values[1] and not values[2]) or not values[3]:
                    raise ValueError(f"Incomplete membership row in {path}: {row}")
                rows[values[:3]] = values[3]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(fieldnames)
        writer.writerows((*key, source_url) for key, source_url in sorted(rows.items()))
    return output_path


def apply_membership_overrides(
    *, ledger_path: Path, overrides_path: Path, output_path: Path
) -> Path:
    """Apply audited revocations and symbol migrations to an extracted ledger."""
    fieldnames = ["effective_date", "removed_symbol", "added_symbol", "source_url"]
    rows: dict[tuple[str, str, str], str] = {}
    with ledger_path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            key = tuple(row[field].strip() for field in fieldnames[:3])
            rows[key] = row["source_url"].strip()
    with overrides_path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            key = tuple(row[field].strip() for field in fieldnames[:3])
            if row["operation"].strip().lower() == "revoke":
                if key not in rows:
                    raise ValueError(f"Cannot revoke missing membership row: {key}")
                rows.pop(key)
            elif row["operation"].strip().lower() == "add":
                rows[key] = row["source_url"].strip()
            else:
                raise ValueError(f"Unknown membership override operation: {row['operation']}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(fieldnames)
        writer.writerows((*key, source_url) for key, source_url in sorted(rows.items()))
    return output_path
