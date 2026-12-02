import json
import random
import time
from pathlib import Path

from flask import Flask, abort, redirect, render_template, request, session, url_for

QUIZ_TIME_LIMIT_SECONDS = 150
LEADERBOARD_NAME_MAX_LENGTH = 10
DATA_DIR = Path(__file__).resolve().parent
QUESTION_FILE = DATA_DIR / "questions.json"
SCORE_FILE = DATA_DIR / "scores.json"
LEADERBOARD_FILE = DATA_DIR / "leaderboard.json"

# Load the question bank once; each attempt keeps its randomized order in the session.
with QUESTION_FILE.open(encoding="utf-8") as question_file:
    questions = json.load(question_file)

app = Flask(__name__)
app.secret_key = "development-only-change-this"


# Load and save per-category last-attempt and highest scores.
def load_category_scores():
    with SCORE_FILE.open(encoding="utf-8") as score_file:
        stored_scores = json.load(score_file)
    if not isinstance(stored_scores, dict):
        raise ValueError("The category scores file must contain a JSON object.")

    category_scores = {}
    for category, scores in stored_scores.items():
        if isinstance(scores, int):
            category_scores[category] = {
                "most_recent": scores,
                "highest": scores,
            }
        elif isinstance(scores, dict):
            most_recent = scores.get("most_recent")
            highest = scores.get("highest", most_recent)
            if not isinstance(most_recent, int) or not isinstance(highest, int):
                raise ValueError(
                    f"Scores for {category} must contain integer most_recent "
                    "and highest values."
                )
            category_scores[category] = {
                "most_recent": most_recent,
                "highest": highest,
            }
        else:
            raise ValueError(f"Scores for {category} must be an integer or object.")
    return category_scores


def save_category_scores(category_scores):
    with SCORE_FILE.open("w", encoding="utf-8") as score_file:
        json.dump(category_scores, score_file, indent=2)


# Validate persisted leaderboard data before it is used.
def load_leaderboard():
    with LEADERBOARD_FILE.open(encoding="utf-8") as leaderboard_file:
        leaderboard = json.load(leaderboard_file)
    if not isinstance(leaderboard, list):
        raise ValueError("The leaderboard file must contain a JSON array.")

    required_fields = {
        "id",
        "name",
        "category",
        "score",
        "total_questions",
        "time_taken",
        "completed_at",
    }
    for entry in leaderboard:
        if not isinstance(entry, dict) or not required_fields.issubset(entry):
            raise ValueError("Each leaderboard entry must contain all required fields.")
        if (
            not isinstance(entry["id"], int)
            or not isinstance(entry["name"], str)
            or not isinstance(entry["category"], str)
            or not isinstance(entry["score"], int)
            or not isinstance(entry["total_questions"], int)
            or not isinstance(entry["time_taken"], int)
            or not isinstance(entry["completed_at"], (int, float))
        ):
            raise ValueError("Leaderboard entries contain invalid values.")
    return leaderboard


def save_leaderboard(leaderboard):
    with LEADERBOARD_FILE.open("w", encoding="utf-8") as leaderboard_file:
        json.dump(leaderboard, leaderboard_file, indent=2)


# Rank higher scores first, using faster completion as the tie-breaker.
def rank_leaderboard(leaderboard):
    return sorted(
        leaderboard,
        key=lambda entry: (
            -entry["score"],
            entry["time_taken"],
            entry["completed_at"],
        ),
    )


def find_leaderboard_rank(leaderboard, entry_id):
    return next(
        (rank for rank, entry in enumerate(leaderboard, start=1) if entry["id"] == entry_id),
        None,
    )


# Render the dashboard with each category's score summary.
@app.route("/")
def index():
    return render_template(
        "index.html",
        categories=questions,
        category_scores=load_category_scores(),
        category_question_counts={
            category: len(category_questions)
            for category, category_questions in questions.items()
        },
    )


# Validate the selected category and start a fresh quiz attempt.
@app.route("/categories", methods=["GET", "POST"])
def category_selection():
    if request.method == "POST":
        category = request.form.get("category", "")
        if category not in questions:
            return render_template(
                "category_selection.html",
                categories=questions,
                error="Please select a valid category.",
            ), 400
        start_quiz(category)
        return redirect(url_for("quiz"))

    return render_template("category_selection.html", categories=questions)


# Reset quiz state and randomize questions and options for this attempt.
def start_quiz(category):
    session["category"] = category
    session.pop("leaderboard_entry_id", None)
    session.pop("leaderboard_name", None)
    session["quiz_started_at"] = time.time()
    session["quiz_deadline"] = (
        session["quiz_started_at"] + QUIZ_TIME_LIMIT_SECONDS
    )
    session.pop("quiz_completed_at", None)
    session["quiz_timed_out"] = False
    session["score"] = 0
    session["question_index"] = 0
    session["hints_used"] = 0
    session["hint_index"] = 0
    session["feedback"] = ""
    session["answered"] = False
    question_order = list(questions[category])
    random.shuffle(question_order)
    session["question_order"] = question_order
    session["option_orders"] = {}
    for question_key in question_order:
        option_order = list(range(len(questions[category][question_key]["options"])))
        random.shuffle(option_order)
        session["option_orders"][question_key] = option_order


# Compare the submitted option with the correct answer and update the score.
def grade_answer(question, answer):
    correct_answer = question["answer"].split(":", 1)[0].strip().upper()
    if answer == correct_answer:
        session["score"] += 1
        return "Correct!"

    answer_text = next(
        option.split(":", 1)[1].strip()
        for option in question["options"]
        if option.split(":", 1)[0].strip().upper() == correct_answer
    )
    return f"The correct answer is {answer_text}."


# Choose result feedback based on accuracy, completion time, and timeout status.
def generate_result_feedback(score, total_questions, time_taken, timed_out):
    accuracy = score / total_questions
    if score == total_questions:
        if timed_out:
            return "Perfect accuracy! You answered every question correctly, though time ran out before the quiz ended."
        if time_taken < 75:
            return "Perfect score and a quick finish! You answered every question correctly in under 75 seconds."
        return "Perfect score! You answered every question correctly. Try to finish a little faster next time."

    if timed_out:
        if accuracy >= 0.8:
            return "Excellent accuracy, but time ran out. Try to keep that accuracy at a quicker pace."
        if accuracy >= 0.6:
            return "You showed good progress, but time ran out. Review missed answers and try to work faster."
        return "Time ran out before you reached 60% accuracy. Keep practicing and work steadily."

    if time_taken < 75:
        if accuracy >= 0.8:
            return "Excellent work! You scored at least 80% and finished quickly."
        if accuracy >= 0.6:
            return "Nice pace! Review missed answers to improve your accuracy."
        return "You finished quickly, but accuracy was below 60%. Take more time with each question."

    if accuracy >= 0.8:
        return "Strong accuracy! Try to complete the quiz a little faster next time."
    if accuracy >= 0.6:
        return "Good effort. Review missed answers and work on improving both accuracy and speed."
    return "Keep practicing to improve your accuracy, and use your time carefully."


# Enforce the quiz deadline and handle answers, hints, and question progression.
@app.route("/quiz", methods=["GET", "POST"])
def quiz():
    category = session.get("category")
    if category not in questions:
        return redirect(url_for("category_selection"))
    if (
        "question_index" not in session
        or "question_order" not in session
        or "option_orders" not in session
        or "quiz_deadline" not in session
    ):
        return redirect(url_for("category_selection"))
    question_order = session["question_order"]
    quiz_questions = [
        questions[category][question_key] for question_key in question_order
    ]
    if session["question_index"] >= len(quiz_questions):
        return redirect(url_for("result"))

    if time.time() >= session["quiz_deadline"]:
        session["question_index"] = len(quiz_questions)
        session["quiz_completed_at"] = session["quiz_deadline"]
        session["quiz_timed_out"] = True
        session["feedback"] = "Time is up. The quiz has ended."
        session.pop("quiz_deadline", None)
        return redirect(url_for("result"))

    question_index = session["question_index"]
    question_key = question_order[question_index]
    question = dict(quiz_questions[question_index])
    question["options"] = [
        question["options"][option_index]
        for option_index in session["option_orders"][question_key]
    ]

    if request.method == "POST":
        if request.form.get("action") == "timeout":
            return redirect(url_for("quiz"))

        if request.form.get("action") == "continue":
            if not session.get("answered"):
                return redirect(url_for("quiz"))
            session["question_index"] += 1
            session["hint_index"] = 0
            session["feedback"] = ""
            session["answered"] = False
            if session["question_index"] >= len(quiz_questions):
                session["quiz_completed_at"] = time.time()
                session["quiz_timed_out"] = False
                session.pop("quiz_deadline", None)
                return redirect(url_for("result"))
            return redirect(url_for("quiz"))

        if session.get("answered"):
            return redirect(url_for("quiz"))

        if request.form.get("action") == "hint":
            hint_index = session["hint_index"]
            if session["hints_used"] == 0 and hint_index < len(question["hint"]):
                session["hint_index"] = hint_index + 1
                session["hints_used"] += 1
            return redirect(url_for("quiz"))

        answer = request.form.get("answer", "").strip().upper()
        valid_answers = [option.split(":", 1)[0] for option in question["options"]]
        if answer not in valid_answers:
            session["feedback"] = "Please choose one of the available answers."
            return redirect(url_for("quiz"))

        session["feedback"] = grade_answer(question, answer)
        session["answered"] = True
        return redirect(url_for("quiz"))

    return render_template(
        "quiz.html",
        question=question,
        category=category,
        question_number=question_index + 1,
        total_questions=len(quiz_questions),
        hints=question["hint"][:session["hint_index"]],
        hints_remaining=len(question["hint"]) - session["hint_index"],
        hint_used=session["hints_used"] > 0,
        feedback=session["feedback"],
        answered=session["answered"],
        time_remaining=max(0, session["quiz_deadline"] - time.time()),
    )


# Record the completed attempt and handle optional leaderboard submission.
@app.route("/result", methods=["GET", "POST"])
def result():
    category = session.get("category")
    if category not in questions:
        return redirect(url_for("category_selection"))
    total_questions = len(questions[category])
    if session.get("question_index") != total_questions:
        return redirect(url_for("quiz"))
    quiz_started_at = session.get("quiz_started_at")
    if not isinstance(quiz_started_at, (int, float)):
        return redirect(url_for("category_selection"))
    quiz_completed_at = session.get("quiz_completed_at")
    if not isinstance(quiz_completed_at, (int, float)):
        quiz_completed_at = time.time()
        session["quiz_completed_at"] = quiz_completed_at
    time_taken = max(0, int(quiz_completed_at - quiz_started_at))
    time_taken_minutes, time_taken_seconds = divmod(time_taken, 60)
    quiz_timed_out = session.get("quiz_timed_out", False)
    result_feedback = generate_result_feedback(
        session["score"],
        total_questions,
        time_taken,
        quiz_timed_out,
    )

    category_scores = load_category_scores()
    score = session["score"]
    previous_highest = category_scores.get(category, {}).get("highest", score)
    category_scores[category] = {
        "most_recent": score,
        "highest": max(score, previous_highest),
    }
    save_category_scores(category_scores)

    name_error = None
    submitted_name = ""
    if request.method == "POST":
        if session.get("leaderboard_entry_id"):
            return redirect(url_for("result"))
        submitted_name = request.form.get("name", "").strip()
        if not submitted_name or len(submitted_name) > LEADERBOARD_NAME_MAX_LENGTH:
            name_error = (
                f"Enter a name between 1 and {LEADERBOARD_NAME_MAX_LENGTH} characters."
            )
        else:
            leaderboard = load_leaderboard()
            entry_id = max(
                (entry["id"] for entry in leaderboard),
                default=0,
            ) + 1
            leaderboard.append(
                {
                    "id": entry_id,
                    "name": submitted_name,
                    "category": category,
                    "score": score,
                    "total_questions": total_questions,
                    "time_taken": time_taken,
                    "completed_at": quiz_completed_at,
                }
            )
            save_leaderboard(leaderboard)
            session["leaderboard_entry_id"] = entry_id
            session["leaderboard_name"] = submitted_name
            return redirect(url_for("result"))

    leaderboard_entry_id = session.get("leaderboard_entry_id")
    ranked_category_leaderboard = rank_leaderboard(
        [
            entry
            for entry in load_leaderboard()
            if entry["category"] == category
        ]
    )
    return render_template(
        "result.html",
        category=category,
        score=session["score"],
        total_questions=total_questions,
        hints_used=session["hints_used"],
        time_taken_minutes=time_taken_minutes,
        time_taken_seconds=time_taken_seconds,
        quiz_timed_out=quiz_timed_out,
        result_feedback=result_feedback,
        name_error=name_error,
        submitted_name=submitted_name,
        leaderboard_entry_id=leaderboard_entry_id,
        category_leaderboard_rank=find_leaderboard_rank(
            ranked_category_leaderboard, leaderboard_entry_id
        ),
        category_leaderboard_total=len(ranked_category_leaderboard),
        leaderboard_name=session.get("leaderboard_name"),
    )


# Display a category's top ten scores and the current user's rank.
@app.route("/leaderboard", defaults={"category": None})
@app.route("/leaderboard/<category>")
def leaderboard(category):
    if category is not None and category not in questions:
        abort(404)
    ranked_leaderboard = (
        rank_leaderboard(
            [
                entry
                for entry in load_leaderboard()
                if entry["category"] == category
            ]
        )
        if category is not None
        else []
    )
    current_entry_id = session.get("leaderboard_entry_id")
    return render_template(
        "leaderboard.html",
        top_entries=ranked_leaderboard[:10],
        total_entries=len(ranked_leaderboard),
        current_entry_id=current_entry_id,
        current_rank=find_leaderboard_rank(ranked_leaderboard, current_entry_id),
        current_name=session.get("leaderboard_name"),
        category=category,
        categories=questions,
    )


# Start the local development server when this module is run directly.
if __name__ == "__main__":
    app.run(debug=True)
