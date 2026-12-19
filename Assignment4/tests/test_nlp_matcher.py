"""Tests for spaCy phrase matching and skill-level TF-IDF."""

import json
import unittest
from pathlib import Path

from Assignment4 import analyzer
from Assignment4.industries import select_skill_library
from Assignment4.nlp_matcher import (
    TFIDF_COLUMNS,
    compute_tfidf_weights,
    extract_skills_spacy,
)


with (Path(__file__).parents[1] / "data" / "synonyms.json").open(
    "r", encoding="utf-8"
) as synonyms_file:
    LIBRARY_DATA = json.load(synonyms_file)


class SpacySkillExtractionTests(unittest.TestCase):
    def test_phrase_matcher_handles_case_line_breaks_and_hyphenation(self):
        _, technology_skills = select_skill_library(
            "Software Developer", LIBRARY_DATA
        )
        text = (
            "CROSS-\nFUNCTIONAL\nCOLLABORATION; SQL\nServer; "
            "POWER\nBI; not powerful biography"
        )

        skills = extract_skills_spacy(text, technology_skills)

        self.assertEqual(
            skills,
            {"Cross-functional Collaboration", "SQL", "Power BI"},
        )


class TfidfSkillWeightTests(unittest.TestCase):
    def test_rare_skills_receive_higher_tfidf_and_schema_stays_compatible(self):
        synonym_map = {
            "Generic Skill": ["generic buzzword"],
            "Rare Skill": ["rare phrase"],
        }
        postings = [
            {"description": "generic buzzword rare phrase"},
            {"description": "generic buzzword"},
            {"description": "generic buzzword"},
        ]

        weights = compute_tfidf_weights(postings, synonym_map)

        self.assertEqual(list(weights.columns), TFIDF_COLUMNS)
        self.assertEqual(weights.iloc[0]["skill"], "Rare Skill")
        self.assertGreater(
            weights.iloc[0]["tfidf_score"],
            weights.iloc[1]["tfidf_score"],
        )
        self.assertAlmostEqual(
            weights.loc[weights["skill"] == "Rare Skill", "weight_pct"].iloc[0],
            100 / 3,
        )
        readiness = analyzer.calculate_readiness({"Generic Skill"}, weights)
        self.assertGreater(readiness["readiness_score"], 0)

    def test_no_recognized_skills_returns_typed_empty_frame(self):
        weights = compute_tfidf_weights(
            [{"description": "unrecognized text"}],
            {"SQL": ["sql"]},
        )

        self.assertTrue(weights.empty)
        self.assertEqual(list(weights.columns), TFIDF_COLUMNS)
        self.assertEqual(weights.attrs["total_postings_analyzed"], 1)


if __name__ == "__main__":
    unittest.main()
