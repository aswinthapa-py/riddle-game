from flask import Flask, render_template, request, session, redirect
import random
import time
import os
from data.riddles import riddles

app = Flask(__name__)


app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key")

# ---------------- CONFIG ----------------

DIFFICULTY_ATTEMPTS = {
    "easy": 5,
    "medium": 3,
    "hard": 2
}

DIFFICULTY_TIME_LIMIT = {
    "easy": 45,
    "medium": 30,
    "hard": 15
}

# ---------------- ROUTES ----------------

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/restart")
def restart():
    session.clear()
    return redirect("/")


@app.route("/hint")
def hint():
    if session.get("hint_used"):
        return redirect("/start")

    session["hint_used"] = True
    session["score"] = max(0, session.get("score", 0) - 1)
    return redirect("/start")


# ---------------- GAME ----------------

@app.route("/start", methods=["GET", "POST"])
def start():
    message = session.pop("message", None)

    # ---------- NEW GAME ----------
    if "difficulty" in request.args:
        difficulty = request.args.get("difficulty")

        # ✅ FIX 1: validate difficulty
        if difficulty not in DIFFICULTY_ATTEMPTS:
            return redirect("/")

        session.clear()
        session["difficulty"] = difficulty
        session["score"] = 0
        session["used_riddles"] = []

        # endless-mode state
        session["game_active"] = True
        session["total_attempted"] = 0
        session["streak"] = 0
        session["best_streak"] = 0

        return redirect("/next")

    # ---------- SAFETY ----------
    if "current_riddle" not in session:
        return redirect("/next")

    riddle = riddles[session["current_riddle"]]

    
    if "start_time" not in session:
        session["start_time"] = time.time()

    # ---------- TIMER ----------
    time_limit = DIFFICULTY_TIME_LIMIT[session["difficulty"]]
    elapsed = int(time.time() - session["start_time"])
    time_left = max(0, time_limit - elapsed)

    # ---------- IDLE TIMEOUT ----------
    if time_left == 0 and not session.get("show_answer", False):
        if not session.get("timeout_handled", False):
            session["timeout_handled"] = True
            session["attempts"] -= 1
            session["streak"] = 0

            if session["attempts"] > 0:
                session["start_time"] = time.time()
                session["timeout_handled"] = False
                return redirect("/start")

            session["show_answer"] = True
            session["total_attempted"] += 1

    # ---------- ANSWER SUBMISSION ----------
    if request.method == "POST" and not session.get("show_answer", False):
        answer = request.form.get("answer", "").strip().lower()

        if answer == riddle["answer"].lower():
            session["score"] += 1
            session["streak"] += 1
            session["best_streak"] = max(session["best_streak"], session["streak"])
            session["show_answer"] = True
            session["total_attempted"] += 1
        else:
            session["attempts"] -= 1
            session["message"] = "❌ Wrong answer, try again 😊"
            session["streak"] = 0

            if session["attempts"] > 0:
                session["start_time"] = time.time()
                session["timeout_handled"] = False
            else:
                session["show_answer"] = True
                session["total_attempted"] += 1

        return redirect("/start")

    # ---------- RENDER ----------
    return render_template(
        "game.html",
        riddle=riddle,
        score=session["score"],
        attempts=session["attempts"],
        difficulty=session["difficulty"],
        hint_used=session.get("hint_used", False),
        show_answer=session.get("show_answer", False),
        correct_answer=riddle["answer"],
        hint_text=riddle["hint"],
        message=message,
        time_left=time_left
    )


# ---------------- NEXT RIDDLE ----------------

@app.route("/next")
def next_riddle():
    remaining = [
        i for i in range(len(riddles))
        if i not in session.get("used_riddles", [])
    ]

    # endless reshuffle
    if not remaining:
        session["used_riddles"] = []
        return redirect("/next")

    idx = random.choice(remaining)
    session["current_riddle"] = idx
    session.setdefault("used_riddles", []).append(idx)

    session["attempts"] = DIFFICULTY_ATTEMPTS[session["difficulty"]]
    session["hint_used"] = False
    session["show_answer"] = False
    session["timeout_handled"] = False
    session["start_time"] = time.time()

    return redirect("/start")


# ---------------- END GAME ----------------

@app.route("/end-game", methods=["POST"])
def end_game():
    session["game_active"] = False
    return redirect("/result")


# ---------------- RESULT ----------------

@app.route("/result")
def result():
    total = session.get("total_attempted", 0)
    score = session.get("score", 0)
    accuracy = int((score / total) * 100) if total else 0
    difficulty = session.get("difficulty", "easy").capitalize()
    best_streak = session.get("best_streak", 0)

    return render_template(
        "result.html",
        score=score,
        total=total,
        accuracy=accuracy,
        difficulty=difficulty,
        best_streak=best_streak
    )


# ---------------- RUN ----------------

if __name__ == "__main__":
    app.run(debug=True)
