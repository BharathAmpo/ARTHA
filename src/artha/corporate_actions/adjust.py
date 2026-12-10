"""Auditable split and bonus adjustment for daily candles."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path


@dataclass(frozen=True, slots=True)
class CorporateAction:
    symbol: str
    action_type: str
    ex_date: date
    announced_date: date | None
    ratio_new: int
    ratio_existing: int
    source_url: str

    @property
    def adjustment_factor(self) -> Decimal:
        if self.action_type not in {"bonus", "split"}:
            raise ValueError(f"Unsupported corporate action: {self.action_type}")
        if self.ratio_new <= 0 or self.ratio_existing <= 0:
            raise ValueError("Corporate-action ratios must be positive")
        if self.action_type == "bonus":
            return Decimal(self.ratio_new + self.ratio_existing) / Decimal(
                self.ratio_existing
            )
        return Decimal(self.ratio_new) / Decimal(self.ratio_existing)


def load_actions(
    path: Path, additional_path: Path | None = None
) -> tuple[CorporateAction, ...]:
    actions_by_key: dict[tuple[str, str, date], CorporateAction] = {}
    for source_path in (path, additional_path):
        if source_path is None:
            continue
        with source_path.open(newline="", encoding="utf-8") as handle:
            actions = tuple(
                CorporateAction(
                symbol=row["symbol"].strip(),
                action_type=row["action_type"].strip().lower(),
                ex_date=date.fromisoformat(row["ex_date"]),
                announced_date=(
                    date.fromisoformat(row["announced_date"])
                    if row.get("announced_date", "").strip()
                    else None
                ),
                ratio_new=int(row["ratio_new"]),
                ratio_existing=int(row["ratio_existing"]),
                source_url=row["source_url"].strip(),
            )
                for row in csv.DictReader(handle)
                if row["action_type"].strip().lower() in {"bonus", "split"}
                and not (
                    row["action_type"].strip().lower() == "bonus"
                    and any(
                        instrument in row.get("purpose", "").lower()
                        for instrument in (
                            "ncrps",
                            "preference share",
                            "debenture",
                            "warrant",
                        )
                    )
                )
            )
        for action in actions:
            actions_by_key[(action.symbol, action.action_type, action.ex_date)] = action
    actions = tuple(actions_by_key.values())
    for action in actions:
        if action.announced_date is not None and action.announced_date > action.ex_date:
            raise ValueError(f"{action.symbol}: announcement cannot follow ex-date")
        _ = action.adjustment_factor
    return actions


def adjust_candles(
    input_path: Path,
    actions_path: Path,
    output_path: Path,
    known_actions_path: Path | None = None,
) -> int:
    actions = load_actions(actions_path, known_actions_path)
    by_symbol: dict[str, list[CorporateAction]] = {}
    for action in actions:
        by_symbol.setdefault(action.symbol, []).append(action)

    with input_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError(f"Input dataset is empty: {input_path}")

    for row in rows:
        session_date = date.fromisoformat(row["session_date"])
        symbol_actions = by_symbol.get(row["symbol"], [])
        price_factor = Decimal(1)
        previous_close_factor = Decimal(1)
        action_names: list[str] = []
        for action in symbol_actions:
            factor = action.adjustment_factor
            if session_date < action.ex_date:
                price_factor *= factor
            if session_date <= action.ex_date:
                previous_close_factor *= factor
            if session_date == action.ex_date:
                action_names.append(
                    f"{action.action_type}:{action.ratio_new}:{action.ratio_existing}"
                )

        for field in ("open", "high", "low", "close"):
            row[f"adjusted_{field}"] = Decimal(row[field]) / price_factor
        row["adjusted_previous_close"] = (
            Decimal(row["previous_close"]) / previous_close_factor
        )
        row["adjusted_volume"] = Decimal(row["volume"]) * price_factor
        row["price_adjustment_factor"] = price_factor
        row["corporate_action_on_session"] = ";".join(action_names)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)

