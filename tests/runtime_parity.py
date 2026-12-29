"""Print deterministic allocations, reports, and snapshots for comparison.

Run with the checkout under test on PYTHONPATH and a scratch working directory.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

import main
from config import SCHEDULED_STRATEGIES, SCHEDULED_STRATEGY_WEIGHTS
from services.data_service import DataService, YahooPriceProvider


def run_fixture(output_dir: Path) -> dict:
    dates = pd.bdate_range("2024-01-01", "2025-12-31")
    periods = np.arange(len(dates), dtype=float)
    clock = datetime(2026, 1, 15, 9, 30, tzinfo=ZoneInfo("Asia/Seoul"))
    metrics = []
    reports = []

    def fetch(tickers: list[str]) -> pd.DataFrame:
        slopes = {"SPY": 0.08, "XLK": 0.12, "XLC": 0.06, "XLU": -0.03}
        slopes["TIP"] = 0.04 if clock.month == 1 else -0.04
        return pd.DataFrame(
            {
                (ticker, "Adj Close"): 100 + periods * slopes.get(ticker, 0.01)
                for ticker in tickers
            },
            index=dates,
        )

    def financial_data(tickers: str) -> tuple:
        values, evaluation_date = service._fetch_financial_data(
            tickers, "yahoo"
        )
        metrics.append({"evaluation_date": evaluation_date, "values": values})
        return values

    with (
        patch.object(DataService, "_initialize_fred"),
        patch.object(YahooPriceProvider, "fetch", side_effect=fetch),
        patch.object(main, "get_financial_data", side_effect=financial_data),
        patch.object(main, "validate_config", return_value=True),
        patch.object(main, "load_tickers", return_value=["SPY", "XLK", "XLC"]),
        patch.object(
            main,
            "SCHEDULED_LATEST_RESULT_PATH",
            str(output_dir / "latest.json"),
        ),
        patch.object(
            main, "SCHEDULED_HISTORY_DIR", str(output_dir / "history")
        ),
        patch.object(main, "get_execution_now", side_effect=lambda: clock),
        patch("execution_output.get_execution_now", side_effect=lambda: clock),
        patch(
            "strategies.korean_all_weather_strategy.get_execution_now",
            side_effect=lambda: clock,
        ),
        patch("portfolio.CommunicationService") as telegram,
    ):
        service = DataService()
        telegram.return_value.send_message.side_effect = (
            lambda report: reports.append(report) or True
        )
        main.main()
        clock = clock.replace(month=7)
        main.main()

    history = {
        path.name: json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((output_dir / "history").glob("*.json"))
    }
    assert len(reports) == len(history) == 2
    assert len(metrics) == 4
    assert all(
        all(
            snapshot["strategies"][strategy]
            for strategy in SCHEDULED_STRATEGIES
        )
        for snapshot in history.values()
    )
    return {
        "weights": SCHEDULED_STRATEGY_WEIGHTS,
        "market_metrics": metrics,
        "reports": reports,
        "history": history,
        "latest": json.loads(
            (output_dir / "latest.json").read_text(encoding="utf-8")
        ),
    }


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    with TemporaryDirectory() as directory:
        print(
            json.dumps(
                run_fixture(Path(directory)),
                ensure_ascii=False,
                sort_keys=True,
            )
        )
