import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import A3


class JsonDataTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.score_file = Path(self.temp_dir.name) / "scores.json"
        self.leaderboard_file = Path(self.temp_dir.name) / "leaderboard.json"
        self.score_file.write_text("{}", encoding="utf-8")
        self.leaderboard_file.write_text("[]", encoding="utf-8")
        file_patch = patch.multiple(
            A3,
            SCORE_FILE=self.score_file,
            LEADERBOARD_FILE=self.leaderboard_file,
        )
        file_patch.start()
        self.addCleanup(file_patch.stop)

    def test_load_scores_normalizes_legacy_and_current_formats(self):
        self.score_file.write_text(
            json.dumps({
                "Geography": 3,
                "Physics": {"most_recent": 2, "highest": 4},
            }),
            encoding="utf-8",
        )

        self.assertEqual(
            A3.load_category_scores(),
            {
                "Geography": {"most_recent": 3, "highest": 3},
                "Physics": {"most_recent": 2, "highest": 4},
            },
        )

    def test_load_scores_rejects_invalid_data(self):
        self.score_file.write_text("[]", encoding="utf-8")
        with self.assertRaises(ValueError):
            A3.load_category_scores()

        self.score_file.write_text(
            json.dumps({"Geography": {"most_recent": "bad", "highest": 3}}),
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
            A3.load_category_scores()

    def test_save_scores_round_trips(self):
        scores = {"Geography": {"most_recent": 2, "highest": 4}}
        A3.save_category_scores(scores)
        self.assertEqual(A3.load_category_scores(), scores)

    def test_load_leaderboard_validates_and_round_trips(self):
        entries = [{
            "id": 1,
            "name": "Jordan",
            "category": "Geography",
            "score": 4,
            "total_questions": 5,
            "time_taken": 90,
            "completed_at": 123.5,
        }]
        A3.save_leaderboard(entries)
        self.assertEqual(A3.load_leaderboard(), entries)

        self.leaderboard_file.write_text('{"not": "a list"}', encoding="utf-8")
        with self.assertRaises(ValueError):
            A3.load_leaderboard()

        self.leaderboard_file.write_text('[{"id": 1}]', encoding="utf-8")
        with self.assertRaises(ValueError):
            A3.load_leaderboard()

    def test_rank_and_rank_lookup(self):
        entries = [
            {"id": 1, "score": 4, "time_taken": 80, "completed_at": 1},
            {"id": 2, "score": 5, "time_taken": 100, "completed_at": 2},
            {"id": 3, "score": 5, "time_taken": 90, "completed_at": 3},
            {"id": 4, "score": 5, "time_taken": 90, "completed_at": 2},
        ]

        ranked = A3.rank_leaderboard(entries)

        self.assertEqual([entry["id"] for entry in ranked], [4, 3, 2, 1])
        self.assertEqual(A3.find_leaderboard_rank(ranked, 2), 3)
        self.assertIsNone(A3.find_leaderboard_rank(ranked, 99))


class QuizLogicTests(unittest.TestCase):
    def test_start_quiz_initializes_state_and_randomizes_items(self):
        category = next(iter(A3.questions))
        question_keys = list(A3.questions[category])
        with A3.app.test_request_context("/"):
            with patch.object(A3.random, "shuffle", side_effect=lambda values: values.reverse()):
                A3.start_quiz(category)

            self.assertEqual(A3.session["category"], category)
            self.assertEqual(A3.session["score"], 0)
            self.assertEqual(A3.session["hints_used"], 0)
            self.assertEqual(A3.session["question_order"], question_keys[::-1])
            for key, question in A3.questions[category].items():
                self.assertEqual(
                    A3.session["option_orders"][key],
                    list(range(len(question["options"])))[::-1],
                )

    def test_grade_answer_updates_score_and_reveals_correct_answer(self):
        question = {"answer": "A", "options": ["A: Alpha", "B: Beta"]}
        with A3.app.test_request_context("/"):
            A3.session["score"] = 2
            self.assertEqual(A3.grade_answer(question, "A"), "Correct!")
            self.assertEqual(A3.session["score"], 3)

            self.assertEqual(
                A3.grade_answer(question, "B"),
                "The correct answer is Alpha.",
            )
            self.assertEqual(A3.session["score"], 3)

    def test_feedback_covers_perfect_accuracy_speed_and_timeout(self):
        self.assertIn(
            "Perfect score and a quick finish",
            A3.generate_result_feedback(5, 5, 30, False),
        )
        self.assertIn(
            "Perfect accuracy",
            A3.generate_result_feedback(5, 5, 150, True),
        )
        self.assertIn(
            "Strong accuracy",
            A3.generate_result_feedback(4, 5, 90, False),
        )
        self.assertIn(
            "time ran out",
            A3.generate_result_feedback(3, 5, 150, True),
        )


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.score_file = Path(self.temp_dir.name) / "scores.json"
        self.leaderboard_file = Path(self.temp_dir.name) / "leaderboard.json"
        self.score_file.write_text("{}", encoding="utf-8")
        self.leaderboard_file.write_text("[]", encoding="utf-8")
        file_patch = patch.multiple(
            A3,
            SCORE_FILE=self.score_file,
            LEADERBOARD_FILE=self.leaderboard_file,
        )
        file_patch.start()
        self.addCleanup(file_patch.stop)
        self.client = A3.app.test_client()
        self.category = next(iter(A3.questions))

    def seed_active_quiz(self, deadline=None, question_index=0, answered=False):
        question_keys = list(A3.questions[self.category])
        hinted_key = next(
            key for key in question_keys if A3.questions[self.category][key]["hint"]
        )
        question_keys.remove(hinted_key)
        question_keys.insert(0, hinted_key)
        option_orders = {
            key: list(range(len(A3.questions[self.category][key]["options"])))
            for key in question_keys
        }
        now = time.time()
        with self.client.session_transaction() as quiz_session:
            quiz_session.update({
                "category": self.category,
                "question_order": question_keys,
                "option_orders": option_orders,
                "question_index": question_index,
                "quiz_deadline": now + 120 if deadline is None else deadline,
                "quiz_started_at": now,
                "quiz_timed_out": False,
                "score": 0,
                "hints_used": 0,
                "hint_index": 0,
                "feedback": "",
                "answered": answered,
            })
        return question_keys

    def seed_completed_quiz(self, score=3):
        now = time.time()
        with self.client.session_transaction() as quiz_session:
            quiz_session.update({
                "category": self.category,
                "question_index": len(A3.questions[self.category]),
                "quiz_started_at": now - 90,
                "quiz_completed_at": now,
                "quiz_timed_out": False,
                "score": score,
                "hints_used": 1,
            })

    def test_home_and_category_selection_routes(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/categories").status_code, 200)

        response = self.client.post(
            "/categories",
            data={"category": "not-a-category"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Please select a valid category", response.data)

    def test_category_selection_starts_shuffled_quiz(self):
        with patch.object(A3.random, "shuffle", side_effect=lambda values: values.reverse()):
            response = self.client.post(
                "/categories",
                data={"category": self.category},
                follow_redirects=True,
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Question 1 of", response.data)
        with self.client.session_transaction() as quiz_session:
            self.assertEqual(quiz_session["question_order"], list(A3.questions[self.category])[::-1])
            self.assertEqual(quiz_session["score"], 0)

    def test_quiz_without_state_redirects_to_categories(self):
        response = self.client.get("/quiz")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/categories", response.location)

    def test_quiz_rejects_invalid_and_duplicate_answers(self):
        question_keys = self.seed_active_quiz()
        response = self.client.post("/quiz", data={"answer": "invalid"})
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as quiz_session:
            self.assertIn("choose one of the available answers", quiz_session["feedback"])
            self.assertFalse(quiz_session["answered"])

        question = A3.questions[self.category][question_keys[0]]
        correct = question["answer"].split(":", 1)[0].strip().upper()
        self.client.post("/quiz", data={"answer": correct})
        with self.client.session_transaction() as quiz_session:
            first_score = quiz_session["score"]
            self.assertTrue(quiz_session["answered"])

        self.client.post("/quiz", data={"answer": correct})
        with self.client.session_transaction() as quiz_session:
            self.assertEqual(quiz_session["score"], first_score)

    def test_hint_can_only_be_used_once(self):
        self.seed_active_quiz()
        self.client.post("/quiz", data={"action": "hint"})
        self.client.post("/quiz", data={"action": "hint"})

        with self.client.session_transaction() as quiz_session:
            self.assertEqual(quiz_session["hints_used"], 1)
            self.assertEqual(quiz_session["hint_index"], 1)

    def test_timeout_redirects_to_result_and_records_state(self):
        self.seed_active_quiz(deadline=time.time() - 1)

        response = self.client.get("/quiz")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/result", response.location)
        with self.client.session_transaction() as quiz_session:
            self.assertTrue(quiz_session["quiz_timed_out"])
            self.assertEqual(
                quiz_session["question_index"],
                len(A3.questions[self.category]),
            )
            self.assertNotIn("quiz_deadline", quiz_session)

    def test_continue_advances_after_answer(self):
        question_keys = self.seed_active_quiz()
        key = question_keys[0]
        correct = A3.questions[self.category][key]["answer"].split(":", 1)[0].strip()
        self.client.post("/quiz", data={"answer": correct})
        self.client.post("/quiz", data={"action": "continue"})

        with self.client.session_transaction() as quiz_session:
            self.assertEqual(quiz_session["question_index"], 1)
            self.assertFalse(quiz_session["answered"])

    def test_result_saves_score_and_accepts_name(self):
        self.score_file.write_text(
            json.dumps({self.category: {"most_recent": 2, "highest": 4}}),
            encoding="utf-8",
        )
        self.seed_completed_quiz(score=3)

        response = self.client.post("/result", data={"name": "  Alex  "})

        self.assertEqual(response.status_code, 302)
        self.assertIn("/result", response.location)
        self.assertEqual(
            A3.load_category_scores()[self.category],
            {"most_recent": 3, "highest": 4},
        )
        saved_entry = A3.load_leaderboard()[0]
        self.assertEqual(saved_entry["name"], "Alex")
        self.assertEqual(saved_entry["category"], self.category)

    def test_result_rejects_overlong_name(self):
        self.seed_completed_quiz()

        response = self.client.post(
            "/result",
            data={"name": "A" * (A3.LEADERBOARD_NAME_MAX_LENGTH + 1)},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Enter a name between", response.data)
        self.assertEqual(A3.load_leaderboard(), [])

    def test_leaderboard_filters_category_and_limits_to_ten(self):
        entries = [
            {
                "id": index + 1,
                "name": f"Player-{index:02d}",
                "category": self.category,
                "score": 50 + index,
                "total_questions": 5,
                "time_taken": 60,
                "completed_at": index,
            }
            for index in range(12)
        ]
        entries.append({
            "id": 13,
            "name": "Other Category",
            "category": "Other",
            "score": 1000,
            "total_questions": 5,
            "time_taken": 1,
            "completed_at": 13,
        })
        A3.save_leaderboard(entries)

        response = self.client.get(f"/leaderboard/{self.category}")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Player-11", response.data)
        self.assertIn(b"Player-02", response.data)
        self.assertNotIn(b"Player-01", response.data)
        self.assertNotIn(b"Other Category", response.data)

    def test_unknown_leaderboard_category_returns_404(self):
        self.assertEqual(self.client.get("/leaderboard/not-a-category").status_code, 404)


if __name__ == "__main__":
    unittest.main()
