"""Persistence helpers for job-market skill snapshots."""

from datetime import date
from pathlib import Path

import pandas as pd


SNAPSHOT_COLUMNS = ["date", "job_title", "skill", "frequency_pct"]


def _normalize_job_title(job_title: str) -> str:
    return " ".join(job_title.split()).casefold()


def _read_snapshots(filepath: Path) -> pd.DataFrame:
    if not filepath.exists() or filepath.stat().st_size == 0:
        return pd.DataFrame(columns=SNAPSHOT_COLUMNS)

    snapshots = pd.read_csv(filepath)
    missing_columns = set(SNAPSHOT_COLUMNS).difference(snapshots.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"Snapshot file is missing required columns: {missing}")
    if snapshots.empty:
        return pd.DataFrame(columns=SNAPSHOT_COLUMNS)

    snapshots = snapshots.loc[:, SNAPSHOT_COLUMNS].copy()
    job_titles = snapshots["job_title"].astype("string")
    if job_titles.isna().any():
        raise ValueError("Snapshot file contains an empty job_title")
    parsed_dates = pd.to_datetime(snapshots["date"], errors="raise")
    if parsed_dates.isna().any():
        raise ValueError("Snapshot file contains an empty date")
    snapshots["date"] = parsed_dates.dt.strftime("%Y-%m-%d")
    snapshots["job_title"] = job_titles.map(_normalize_job_title)
    snapshots["skill"] = snapshots["skill"].astype("string").str.strip()
    snapshots["frequency_pct"] = pd.to_numeric(
        snapshots["frequency_pct"], errors="raise"
    )

    if (
        snapshots["job_title"].isna().any()
        or snapshots["job_title"].eq("").any()
        or snapshots["skill"].isna().any()
        or snapshots["skill"].eq("").any()
        or snapshots["frequency_pct"].isna().any()
    ):
        raise ValueError("Snapshot file contains missing required values")
    return snapshots


def save_snapshot(
    job_title: str,
    market_weights_df: pd.DataFrame,
    filepath: str = "data/snapshots.csv",
) -> None:
    """Save today's skill frequencies, replacing this title's earlier snapshot."""
    normalized_title = _normalize_job_title(job_title)
    if not normalized_title:
        raise ValueError("job_title must not be empty")
    if not isinstance(market_weights_df, pd.DataFrame):
        raise TypeError("market_weights_df must be a pandas DataFrame")

    if "frequency_pct" in market_weights_df.columns:
        frequency_column = "frequency_pct"
    elif "weight_pct" in market_weights_df.columns:
        frequency_column = "weight_pct"
    else:
        raise ValueError(
            "market_weights_df must contain frequency_pct or weight_pct"
        )

    required_columns = {"skill", frequency_column}
    missing_columns = required_columns.difference(market_weights_df.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"market_weights_df is missing required columns: {missing}")

    current_snapshot = market_weights_df.loc[
        :, ["skill", frequency_column]
    ].rename(columns={frequency_column: "frequency_pct"})
    current_snapshot["skill"] = current_snapshot["skill"].astype("string").str.strip()
    if current_snapshot["skill"].isna().any() or current_snapshot["skill"].eq("").any():
        raise ValueError("market_weights_df contains an empty skill")
    current_snapshot["frequency_pct"] = pd.to_numeric(
        current_snapshot["frequency_pct"], errors="raise"
    )
    if current_snapshot["frequency_pct"].isna().any():
        raise ValueError("market_weights_df contains an empty frequency_pct")

    snapshot_date = date.today().isoformat()
    current_snapshot.insert(0, "job_title", normalized_title)
    current_snapshot.insert(0, "date", snapshot_date)
    current_snapshot = current_snapshot.loc[:, SNAPSHOT_COLUMNS]

    path = Path(filepath)
    existing_snapshots = _read_snapshots(path)
    keep_existing = (existing_snapshots["job_title"] != normalized_title) | (
        existing_snapshots["date"] != snapshot_date
    )
    # A title has one snapshot per day; refresh today's rows without touching
    # other titles or earlier dates.
    updated_snapshots = pd.concat(
        [existing_snapshots.loc[keep_existing], current_snapshot],
        ignore_index=True,
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    updated_snapshots.to_csv(path, index=False, columns=SNAPSHOT_COLUMNS)


def get_historical_trends(
    job_title: str, top_n: int = 5, filepath: str = "data/snapshots.csv"
) -> dict:
    """Return date-aligned frequency series for skills leading in the latest snapshot."""
    if top_n < 0:
        raise ValueError("top_n must be non-negative")

    normalized_title = _normalize_job_title(job_title)
    if not normalized_title:
        raise ValueError("job_title must not be empty")

    snapshots = _read_snapshots(Path(filepath))
    job_snapshots = snapshots.loc[
        snapshots["job_title"] == normalized_title
    ]
    if job_snapshots.empty:
        return {"dates": [], "series": {}}

    grouped = (
        job_snapshots.groupby(["date", "skill"], as_index=False, sort=True)[
            "frequency_pct"
        ]
        .sum()
    )
    dates = sorted(grouped["date"].unique().tolist())
    latest_date = dates[-1]
    latest_skills = grouped.loc[grouped["date"] == latest_date].sort_values(
        ["frequency_pct", "skill"], ascending=[False, True], kind="stable"
    )
    top_skills = latest_skills["skill"].drop_duplicates().head(top_n).tolist()

    # Fill missing dates with zero so every trend series shares the same x-axis.
    series = {}
    for skill in top_skills:
        values_by_date = grouped.loc[grouped["skill"] == skill].set_index("date")[
            "frequency_pct"
        ]
        series[str(skill)] = [
            float(values_by_date.get(snapshot_date, 0.0)) for snapshot_date in dates
        ]

    return {"dates": dates, "series": series}
