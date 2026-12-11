"""The pages of Phone Practice and what happens on each tap."""
import os
import secrets
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, abort, redirect, render_template, request, session, url_for

import database
import hints
import setup_db

load_dotenv()

WRONG_TAP_MESSAGE = "Not quite, {thing}Try again."
EMPTY_REPLY_MESSAGE = "The box is empty. Type I am fine, then tap Send."
WRONG_REPLY_MESSAGE = "Not quite. Check the words say I am fine, then tap Send."
MAX_REPLY_LENGTH = 200

# Friendly names for buttons, so a wrong tap can say what was tapped.
BUTTON_NAMES = {
    "chat_sara": "Sara's chat", "chat_ali": "Ali's chat", "chat_family": "the Family group",
    "chat_work": "the Work chat", "app_whatsapp": "WhatsApp", "app_facebook": "Facebook",
    "app_mail": "Mail", "app_camera": "the Camera", "app_photos": "Photos",
    "app_phone": "the Phone app", "app_messages": "Messages", "app_clock": "the Clock",
    "app_settings": "Settings", "video_call": "the video call button",
    "btn_mute": "the Mute button", "btn_video": "the video button",
    "post_shop": "the Garden Centre post", "email_bank": "the email from the bank",
    "email_tom": "Tom's email",
}


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(16),
        DATABASE=database.DB_PATH,
    )
    if test_config:
        app.config.update(test_config)

    database.DB_PATH = app.config["DATABASE"]
    setup_db.setup(app.config["DATABASE"])   # safe to run every start: attempts are kept

    register_routes(app)
    app.jinja_env.globals["format_time"] = format_time
    return app


# ---------- helpers ----------

def format_time(seconds):
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds} second" + ("" if seconds == 1 else "s")
    minutes = round(seconds / 60)
    return f"{minutes} minute" + ("" if minutes == 1 else "s")


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def compare_attempts(this, last):
    """Builds the 'compared with last time' sentences, worded to show improvement."""
    if last is None:
        return ["Practise again to see how you improve."]
    lines = []
    for column, word in (("clues_used", "clue"), ("mistakes", "mistake")):
        before, now = last[column], this[column]
        if now < before:
            lines.append(f"You used {plural(before, word)} last time and only {now} this time."
                         if column == "clues_used" else
                         f"You made {plural(before, word)} last time and only {now} this time.")
        elif now == before == 0:
            lines.append(f"No {word}s needed, again. Brilliant!")
        elif now == before:
            lines.append(f"{plural(now, word).capitalize()} this time, the same as last time.")
        else:
            lines.append(f"{plural(now, word).capitalize()} this time ({before} last time). "
                         "Keep practising, it gets easier.")
    if this["time_taken"] < last["time_taken"]:
        lines.append(f"You were quicker: {format_time(this['time_taken'])}, "
                     f"down from {format_time(last['time_taken'])}.")
    return lines


def current_play():
    return session.get("play")


def new_play(task_id):
    session["play"] = {
        "task_id": task_id,
        "step": 1,
        "started_at": datetime.now().isoformat(timespec="seconds"),
        "clues": 0,           # clues asked for in this attempt
        "show_me_count": 0,   # times "Show me" was used
        "mistakes": 0,        # wrong taps and wrong replies
        "step_clues": 0,      # clues asked for on the current step
        "show_me": False,     # is "Show me" lighting up a button right now?
        "clue": None,
        "message": None,
        "repeat": database.has_finished_before(task_id),
    }


def seconds_since(started_at):
    return max(0, int((datetime.now() - datetime.fromisoformat(started_at)).total_seconds()))


def finish_play(play, finished):
    attempt_id = database.save_attempt(
        play["task_id"], play["started_at"], play["clues"], play["show_me_count"],
        play["mistakes"], seconds_since(play["started_at"]), finished)
    session.pop("play", None)
    return attempt_id


def show_me_allowed(play):
    """Less help next time: on a repeat attempt, 'Show me' only after one clue on this step."""
    return (not play["repeat"]) or play["step_clues"] >= 1


def move_on(play):
    """Right answer: go to the next step, or finish after the last one."""
    total = database.count_steps(play["task_id"])
    if play["step"] >= total:
        attempt_id = finish_play(play, finished=True)
        return redirect(url_for("done", attempt_id=attempt_id))
    play.update(step=play["step"] + 1, step_clues=0, show_me=False, clue=None, message=None)
    session["play"] = play
    return redirect(url_for("step"))


def wrong_tap(play, message):
    play["mistakes"] += 1
    play["message"] = message
    session["play"] = play
    return redirect(url_for("step"))


def normalise(text):
    """Ignore capital letters and extra spaces: ' i AM   fine ' -> 'i am fine'."""
    return " ".join((text or "").split()).lower()


# ---------- routes ----------

def register_routes(app):

    @app.get("/")
    def home():
        cards = [(task, database.get_last_attempt(task["id"])) for task in database.get_tasks()]
        return render_template("home.html", cards=cards)

    @app.post("/start/<int:task_id>")
    def start(task_id):
        if database.get_task(task_id) is None:
            abort(404)
        new_play(task_id)
        return redirect(url_for("step"))

    @app.get("/step")
    def step():
        play = current_play()
        if play is None:
            return redirect(url_for("home"))
        task = database.get_task(play["task_id"])
        step = database.get_step(play["task_id"], play["step"])
        total = database.count_steps(play["task_id"])
        return render_template(
            "step.html", task=task, step=step, total=total, play=play,
            percent=round(play["step"] / total * 100),
            highlight=step["correct_button"] if play["show_me"] else None,
            show_me_button=show_me_allowed(play),
        )

    @app.post("/tap")
    def tap():
        play = current_play()
        if play is None:
            return redirect(url_for("home"))
        step = database.get_step(play["task_id"], play["step"])
        tapped = request.form.get("button", "")

        if step["expected_text"]:            # typing step: only /reply can pass it
            return wrong_tap(play, "Type your reply in the box first, then tap Send.")
        if tapped == step["correct_button"]:
            return move_on(play)
        else:
            name = BUTTON_NAMES.get(tapped)
            thing = f"that's {name}. " if name else ""
            return wrong_tap(play, WRONG_TAP_MESSAGE.format(thing=thing))

    @app.post("/reply")
    def reply():
        play = current_play()
        if play is None:
            return redirect(url_for("home"))
        step = database.get_step(play["task_id"], play["step"])
        if not step["expected_text"]:
            return redirect(url_for("step"))
        tapped = request.form.get("button", "send_button")
        if tapped != "send_button":          # tapped something else on the phone
            return wrong_tap(play, "Not quite. Type your reply in the box, then tap Send.")
        typed = request.form.get("reply", "")[:MAX_REPLY_LENGTH]

        if normalise(typed) == "":
            play["message"] = EMPTY_REPLY_MESSAGE      # gentle, not counted as a mistake
            session["play"] = play
            return redirect(url_for("step"))
        if normalise(typed) == normalise(step["expected_text"]):
            return move_on(play)
        return wrong_tap(play, WRONG_REPLY_MESSAGE)

    @app.post("/clue")
    def clue():
        play = current_play()
        if play is None:
            return redirect(url_for("home"))
        step = database.get_step(play["task_id"], play["step"])
        text = hints.get_clue(step)
        play["clues"] += 1
        play["step_clues"] += 1
        play["clue"] = text
        play["message"] = None
        session["play"] = play
        return redirect(url_for("step"))

    @app.post("/show-me")
    def show_me():
        play = current_play()
        if play is None:
            return redirect(url_for("home"))
        if show_me_allowed(play) and not play["show_me"]:
            play["show_me_count"] += 1
            play["show_me"] = True
            play["message"] = None
            session["play"] = play
        return redirect(url_for("step"))

    @app.post("/exit")
    def exit_task():
        play = current_play()
        if play is not None:
            finish_play(play, finished=False)   # saved as "not finished"
        return redirect(url_for("home"))

    @app.get("/done/<int:attempt_id>")
    def done(attempt_id):
        attempt = database.get_attempt(attempt_id)
        if attempt is None or not attempt["finished"]:
            abort(404)
        task = database.get_task(attempt["task_id"])
        last = database.get_previous_attempt(attempt["task_id"], attempt_id)
        return render_template("done.html", task=task, attempt=attempt,
                               comparison=compare_attempts(attempt, last), first_try=last is None)

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("home.html", cards=[], not_found=True), 404


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=True)
