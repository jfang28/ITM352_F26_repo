"""spaCy phrase matching and TF-IDF weighting for normalized job skills."""

import re
import unicodedata
from collections import Counter

import pandas as pd
import spacy
from sklearn.feature_extraction.text import TfidfVectorizer
from spacy.matcher import PhraseMatcher


_NLP = spacy.blank("en")
TFIDF_COLUMNS = ["skill", "postings_count", "weight_pct", "tfidf_score"]


def _normalize_layout(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text)
    return re.sub(
        r"(?<=\w)-[ \t]*\r?\n[ \t]*(?=\w)",
        "-",
        normalized,
    )


def _build_phrase_matcher(synonym_map: dict) -> PhraseMatcher:
    if not isinstance(synonym_map, dict):
        raise TypeError("synonym_map must be a dictionary")

    matcher = PhraseMatcher(_NLP.vocab, attr="LOWER")
    # Store canonical names as matcher labels so aliases return one skill.
    for canonical_skill, aliases in synonym_map.items():
        if not isinstance(canonical_skill, str) or not canonical_skill.strip():
            raise ValueError("Canonical skill names must be non-empty strings")
        if isinstance(aliases, str):
            aliases = [aliases]
        if not isinstance(aliases, (list, tuple, set)):
            raise ValueError(f"Aliases for {canonical_skill!r} must be a list")

        phrases = {canonical_skill.strip().casefold()}
        for alias in aliases:
            if not isinstance(alias, str) or not alias.strip():
                raise ValueError(
                    f"Aliases for {canonical_skill!r} must be non-empty strings"
                )
            phrases.add(alias.strip().casefold())

        patterns = [
            _NLP.make_doc(_normalize_layout(phrase))
            for phrase in phrases
        ]
        matcher.add(canonical_skill, patterns)
    return matcher


def _extract_from_matcher(text: str, matcher: PhraseMatcher) -> set[str]:
    document = _NLP.make_doc(_normalize_layout(text))
    return {
        _NLP.vocab.strings[match[0]]
        for match in matcher(document)
    }


def extract_skills_spacy(text: str, synonym_map: dict) -> set[str]:
    """Return canonical skills found by a case-insensitive spaCy phrase matcher.

    Pass a flat skill map, such as the result of
    ``industries.select_skill_library`` for a job title.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    matcher = _build_phrase_matcher(synonym_map)
    return _extract_from_matcher(text, matcher)


def _skill_tokens(document: str) -> list[str]:
    return [skill for skill in document.split("\n") if skill]


def _empty_weights(total_postings: int) -> pd.DataFrame:
    weights = pd.DataFrame(columns=TFIDF_COLUMNS).astype(
        {
            "postings_count": "int64",
            "weight_pct": "float64",
            "tfidf_score": "float64",
        }
    )
    weights.attrs["total_postings_analyzed"] = total_postings
    return weights


def compute_tfidf_weights(
    job_postings: list[dict], synonym_map: dict
) -> pd.DataFrame:
    """Weight recognized skills by inverse document frequency across postings."""
    if not isinstance(job_postings, list):
        raise TypeError("job_postings must be a list")
    matcher = _build_phrase_matcher(synonym_map)
    total_postings = len(job_postings)
    skill_sets = []

    for posting in job_postings:
        if not isinstance(posting, dict):
            raise TypeError("Each job posting must be a dictionary")
        description = posting.get("description", "")
        if description is None:
            description = ""
        if not isinstance(description, str):
            raise TypeError("Each job posting description must be a string")
        skill_sets.append(_extract_from_matcher(description, matcher))

    counts = Counter(skill for skills in skill_sets for skill in skills)
    if not counts:
        return _empty_weights(total_postings)

    vocabulary = {
        skill: index
        for index, skill in enumerate(sorted(counts, key=str.casefold))
    }
    documents = [
        "\n".join(sorted(skills, key=str.casefold)) for skills in skill_sets
    ]
    vectorizer = TfidfVectorizer(
        tokenizer=_skill_tokens,
        preprocessor=None,
        token_pattern=None,
        lowercase=False,
        norm=None,
        vocabulary=vocabulary,
    )
    # Each document contains recognized skills only, preventing unrelated words
    # from influencing IDF weights.
    tfidf_matrix = vectorizer.fit_transform(documents)

    rows = []
    for skill, index in vocabulary.items():
        column_values = tfidf_matrix.getcol(index).data
        tfidf_score = (
            float(column_values.mean()) if column_values.size else 0.0
        )
        postings_count = counts[skill]
        rows.append(
            {
                "skill": skill,
                "postings_count": postings_count,
                "weight_pct": postings_count / total_postings * 100.0,
                "tfidf_score": tfidf_score,
            }
        )

    weights = pd.DataFrame(rows, columns=TFIDF_COLUMNS)
    weights = weights.sort_values(
        ["tfidf_score", "postings_count", "skill"],
        ascending=[False, False, True],
        kind="stable",
    ).reset_index(drop=True)
    weights.attrs["total_postings_analyzed"] = total_postings
    return weights
