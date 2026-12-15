"""Market skill weighting and candidate readiness calculations."""

import pandas as pd

if __package__:
    from .parser import normalize_skills
else:
    from parser import normalize_skills


MARKET_WEIGHT_COLUMNS = ["skill", "postings_count", "weight_pct"]


def compute_market_weights(
    job_postings: list[dict], synonym_map: dict
) -> pd.DataFrame:
    """Compute each skill's document frequency across normalized job postings."""
    skill_counts = {}
    total_postings = len(job_postings)

    for posting in job_postings:
        if not isinstance(posting, dict):
            raise TypeError("Each job posting must be a dictionary")
        description = posting.get("description", "")
        if description is None:
            description = ""
        if not isinstance(description, str):
            raise TypeError("Each job posting description must be a string")
        for skill in normalize_skills(description, synonym_map):
            skill_counts[skill] = skill_counts.get(skill, 0) + 1

    if total_postings:
        rows = [
            {
                "skill": skill,
                "postings_count": count,
                "weight_pct": count / total_postings * 100.0,
            }
            for skill, count in skill_counts.items()
        ]
    else:
        rows = []
    market_weights = pd.DataFrame(rows, columns=MARKET_WEIGHT_COLUMNS)
    if market_weights.empty:
        market_weights = market_weights.astype(
            {"postings_count": "int64", "weight_pct": "float64"}
        )
    else:
        market_weights = market_weights.sort_values(
            ["weight_pct", "skill"],
            ascending=[False, True],
            kind="stable",
        ).reset_index(drop=True)
    market_weights.attrs["total_postings_analyzed"] = total_postings
    return market_weights


def _normalized_skill_set(user_skills: set[str]) -> set[str]:
    return {" ".join(skill.split()).casefold() for skill in user_skills}


def _infer_total_postings(market_weights_df: pd.DataFrame) -> int:
    recorded_total = market_weights_df.attrs.get("total_postings_analyzed")
    if recorded_total is not None:
        return int(recorded_total)
    if market_weights_df.empty or "postings_count" not in market_weights_df.columns:
        return 0

    counts = pd.to_numeric(market_weights_df["postings_count"], errors="raise")
    weights = pd.to_numeric(market_weights_df["weight_pct"], errors="raise")
    estimates = [
        round(int(count) * 100.0 / float(weight))
        for count, weight in zip(counts, weights)
        if weight > 0
    ]
    return max(estimates, default=int(counts.max()))


def calculate_readiness(
    user_skills: set[str], market_weights_df: pd.DataFrame
) -> dict:
    """Calculate weighted skill coverage and list matched and missing skills."""
    if not isinstance(user_skills, set):
        raise TypeError("user_skills must be a set")
    if not isinstance(market_weights_df, pd.DataFrame):
        raise TypeError("market_weights_df must be a pandas DataFrame")

    required_columns = {"skill", "postings_count", "weight_pct"}
    missing_columns = required_columns.difference(market_weights_df.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"market_weights_df is missing required columns: {missing}")

    total_postings = _infer_total_postings(market_weights_df)
    if market_weights_df.empty:
        return {
            "readiness_score": 0.0,
            "matched_skills": [],
            "missing_skills": [],
            "total_postings_analyzed": total_postings,
        }

    weights = pd.to_numeric(market_weights_df["weight_pct"], errors="raise")
    if weights.isna().any() or (weights < 0).any() or (weights > 100).any():
        raise ValueError("weight_pct values must be between 0 and 100")
    skills = market_weights_df["skill"].astype("string").str.strip()
    if skills.isna().any() or skills.eq("").any():
        raise ValueError("market_weights_df contains an empty skill")

    normalized_user_skills = _normalized_skill_set(user_skills)
    rows = []
    for skill, weight in zip(skills, weights):
        rows.append(
            {
                "skill": str(skill),
                "weight_pct": float(weight),
                "matched": " ".join(str(skill).split()).casefold()
                in normalized_user_skills,
            }
        )
    rows.sort(key=lambda row: (-row["weight_pct"], row["skill"].casefold()))

    total_weight = sum(row["weight_pct"] for row in rows)
    matched_weight = sum(
        row["weight_pct"] for row in rows if row["matched"]
    )
    readiness_score = (
        matched_weight / total_weight * 100.0 if total_weight > 0 else 0.0
    )
    matched_skills = [
        {"skill": row["skill"], "weight_pct": row["weight_pct"]}
        for row in rows
        if row["matched"]
    ]
    missing_skills = [
        {"skill": row["skill"], "weight_pct": row["weight_pct"]}
        for row in rows
        if not row["matched"]
    ]
    return {
        "readiness_score": round(float(readiness_score), 1),
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "total_postings_analyzed": total_postings,
    }
