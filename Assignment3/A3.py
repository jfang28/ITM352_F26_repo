import json
from pathlib import Path

from flask import Flask, redirect, render_template, request, session, url_for

DATA_DIR = Path(__file__).resolve().parent
QUESTION_FILE = DATA_DIR / "questions.json"
SCORE_FILE = DATA_DIR / "scores.json"

with QUESTION_FILE.open(encoding="utf-8") as question_file:
    questions = json.load(question_file)

app = Flask(__name__)
app.secret_key = "development-only-change-this"


def load_category_scores():
    with SCORE_FILE.open(encoding="utf-8") as score_file:
        category_scores = json.load(score_file)
    if not isinstance(category_scores, dict):
        raise ValueError("The category scores file must contain a JSON object.")
    return category_scores


def save_category_scores(category_scores):
    with SCORE_FILE.open("w", encoding="utf-8") as score_file:
        json.dump(category_scores, score_file, indent=2)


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
        session["category"] = category
        start_quiz()
        return redirect(url_for("quiz"))

    return render_template("category_selection.html", categories=questions)


def start_quiz():
    session["score"] = 0
    session["question_index"] = 0
    session["hints_used"] = 0
    session["hint_index"] = 0
    session["feedback"] = ""
    session["answered"] = False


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
    return f"Incorrect. The correct answer is {answer_text}."


@app.route("/quiz", methods=["GET", "POST"])
def quiz():
    category = session.get("category")
    if category not in questions:
        return redirect(url_for("category_selection"))
    quiz_questions = list(questions[category].values())
    if "question_index" not in session:
        return redirect(url_for("category_selection"))
    if session["question_index"] >= len(quiz_questions):
        return redirect(url_for("result"))

    question_index = session["question_index"]
    question = quiz_questions[question_index]

    if request.method == "POST":
        if request.form.get("action") == "continue":
            if not session.get("answered"):
                return redirect(url_for("quiz"))
            session["question_index"] += 1
            session["hint_index"] = 0
            session["feedback"] = ""
            session["answered"] = False
            if session["question_index"] >= len(quiz_questions):
                return redirect(url_for("result"))
            return redirect(url_for("quiz"))

        if session.get("answered"):
            return redirect(url_for("quiz"))

        if request.form.get("action") == "hint":
            hint_index = session["hint_index"]
            if hint_index < len(question["hint"]):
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
        feedback=session["feedback"],
        answered=session["answered"],
    )


@app.route("/result")
def result():
    category = session.get("category")
    if category not in questions:
        return redirect(url_for("category_selection"))
    total_questions = len(questions[category])
    if session.get("question_index") != total_questions:
        return redirect(url_for("quiz"))
    category_scores = load_category_scores()
    category_scores[category] = session["score"]
    save_category_scores(category_scores)
    return render_template(
        "result.html",
        category=category,
        score=session["score"],
        total_questions=total_questions,
        hints_used=session["hints_used"],
    )


if __name__ == "__main__":
    app.run(debug=True)
