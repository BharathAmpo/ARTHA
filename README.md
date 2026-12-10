# ARTHA

ARTHA is a personal, research-first quantitative trading and investment platform for Indian equities.

The project will eventually contain three independent engines:

- Intraday trading
- Swing and short-term trading
- Long-term investing

All engines will share validated market data and central risk controls, while keeping separate models, strategies, performance records, and capital limits.

## Safety boundary

ARTHA currently performs research and simulation only. It must not place real-money orders. Paper trading, realistic backtesting, human approval, and an emergency shutdown mechanism are required before broker execution is considered.

## Current phase

Phase 0 — project foundation and requirements.

See [docs/PROJECT_REQUIREMENTS.md](docs/PROJECT_REQUIREMENTS.md), [docs/ROADMAP.md](docs/ROADMAP.md), and [docs/DEVELOPMENT_CHECKLIST.md](docs/DEVELOPMENT_CHECKLIST.md).

## Local setup

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m pytest
```

## Initial command

```powershell
artha status
```

