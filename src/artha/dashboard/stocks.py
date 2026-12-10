"""Generate compact static data files for the dashboard Stock Explorer."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote


def build_stock_explorer_data(*, features_path: Path, output_root: Path) -> int:
    with features_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError(f"Feature dataset is empty: {features_path}")
    by_symbol: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        by_symbol[row["symbol"]].append(row)

    output_root.mkdir(parents=True, exist_ok=True)
    index: list[dict[str, object]] = []
    for symbol, history in sorted(by_symbol.items()):
        history.sort(key=lambda row: row["session_date"])
        wealth = 1.0
        points: list[dict[str, object]] = []
        for row in history:
            daily_return = float(row["return_1d"])
            wealth *= 1.0 + daily_return
            points.append(
                {
                    "date": row["session_date"],
                    "series": row["series"],
                    "raw": [
                        float(row["open"]),
                        float(row["high"]),
                        float(row["low"]),
                        float(row["close"]),
                    ],
                    "adjusted": [
                        float(row.get("adjusted_open") or row["open"]),
                        float(row.get("adjusted_high") or row["high"]),
                        float(row.get("adjusted_low") or row["low"]),
                        float(row.get("adjusted_close") or row["close"]),
                    ],
                    "volume": float(row.get("adjusted_volume") or row["volume"]),
                    "return": daily_return,
                    "wealth": wealth,
                    "action": row.get("corporate_action_on_session", ""),
                }
            )
        filename = f"{quote(symbol, safe='')}.json"
        (output_root / filename).write_text(
            json.dumps({"symbol": symbol, "candles": points}, separators=(",", ":")),
            encoding="utf-8",
        )
        index.append(
            {
                "symbol": symbol,
                "file": filename,
                "sessions": len(points),
                "start_date": points[0]["date"],
                "end_date": points[-1]["date"],
                "period_return": wealth - 1.0,
                "last_close": points[-1]["adjusted"][3],
                "last_series": points[-1]["series"],
            }
        )
    (output_root / "index.json").write_text(
        json.dumps(index, separators=(",", ":")), encoding="utf-8"
    )
    return len(index)
