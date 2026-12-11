"""Tests for every feature with normal, boundary and invalid inputs."""
import sqlite3

import pytest

import app as app_module
import database
import hints
import setup_db
from conftest import correct, play_through


def page(response):
    return response.get_data(as_text=True)


# ---------- Stage 2: database ----------

class TestDatabase:
    def test_normal_four_tasks_and_twenty_steps(self, app):
        assert len(database.get_tasks()) == 4
        for task in database.get_tasks():
            assert database.count_steps(task["id"]) == 5

    def test_boundary_only_one_typing_step(self, app):
        with database.connect() as conn:
            rows = conn.execute("SELECT task_id, step_number FROM steps WHERE expected_text IS NOT NULL").fetchall()
        assert [tuple(r) for r in rows] == [(4, 4)]

    def test_boundary_rerunning_setup_keeps_attempts(self, app):
        play_through(app.test_client(), 1)
        setup_db.setup(database.DB_PATH)
        with database.connect() as conn:
            assert conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0] == 1

    def test_invalid_step_number_rejected_by_table(self, app):
        with pytest.raises(sqlite3.IntegrityError):
            with database.connect() as conn:
                conn.execute("INSERT INTO steps (task_id, step_number, screen, instruction, "
                             "correct_button, hint) VALUES (1, 6, 'x', 'x', 'x', 'x')")

    def test_invalid_sql_injection_text_is_stored_as_plain_text(self, app):
        attempt_id = database.save_attempt(1, "x'); DROP TABLE attempts;--", 0, 0, 0, 1, True)
        assert database.get_attempt(attempt_id)["started_at"].startswith("x')")
        assert len(database.get_tasks()) == 4


# ---------- Stage 3: home screen ----------

class TestHome:
    def test_normal_shows_four_tasks_with_start(self, client):
        html = page(client.get("/"))
        for title in ("Call a family member", "See family photos", "Read an email", "Reply to a message"):
            assert title in html
        assert html.count(">Start<") == 4

    def test_boundary_not_tried_yet_then_last_result(self, client):
        assert page(client.get("/")).count("Not tried yet") == 4
        play_through(client, 1)
        html = page(client.get("/"))
        assert html.count("Not tried yet") == 3
        assert "Last time: done in" in html

    def test_invalid_task_id_gives_404(self, client):
        assert client.post("/start/99").status_code == 404
        assert client.post("/start/abc").status_code == 404

    def test_invalid_get_on_start_not_allowed(self, client):
        assert client.get("/start/1").status_code == 405


# ---------- Stage 4: checking taps ----------

class TestTaps:
    def test_normal_right_tap_moves_on(self, client):
        client.post("/start/1")
        client.post("/tap", data={"button": "app_whatsapp"})
        assert "Step 2 of 5" in page(client.get("/step"))

    def test_normal_wrong_tap_stays_and_shows_message(self, client):
        client.post("/start/1")
        client.post("/tap", data={"button": "app_whatsapp"})
        html = page(client.post("/tap", data={"button": "chat_sara"}, follow_redirects=True))
        assert "Step 2 of 5" in html
        assert "Not quite, that&#39;s Sara&#39;s chat. Try again." in html

    def test_boundary_wrong_taps_are_counted(self, client):
        client.post("/start/1")
        for _ in range(3):
            client.post("/tap", data={"button": "app_mail"})
        with client.session_transaction() as s:
            assert s["play"]["mistakes"] == 3

    @pytest.mark.parametrize("data", [{}, {"button": ""}, {"button": "not_a_button"}, {"button": "x" * 5000}])
    def test_invalid_tap_values_count_as_wrong_tap(self, client, data):
        client.post("/start/1")
        html = page(client.post("/tap", data=data, follow_redirects=True))
        assert "Step 1 of 5" in html and "Not quite" in html

    def test_invalid_tap_with_no_task_started_goes_home(self, client):
        response = client.post("/tap", data={"button": "app_whatsapp"})
        assert response.status_code == 302 and response.location.endswith("/")

    def test_invalid_step_page_with_no_task_goes_home(self, client):
        assert client.get("/step").location.endswith("/")


# ---------- Stage 5: progress bar ----------

class TestProgress:
    @pytest.mark.parametrize("step, percent", [(1, 20), (2, 40), (3, 60), (4, 80), (5, 100)])
    def test_normal_bar_fills_by_step(self, client, step, percent):
        play_through(client, 1, upto=step - 1) if step > 1 else client.post("/start/1")
        html = page(client.get("/step"))
        assert f"Step {step} of 5" in html
        assert f"width: {percent}%" in html

    def test_boundary_after_last_step_shows_well_done(self, client):
        response = play_through(client, 1)
        assert "/done/" in response.location
        assert "Well done!" in page(client.get(response.location))

    def test_boundary_step_page_after_finishing_goes_home(self, client):
        play_through(client, 1)
        assert client.get("/step").location.endswith("/")


# ---------- Stage 6: saving results ----------

class TestSaving:
    def test_normal_finished_attempt_saved_with_counts(self, client):
        client.post("/start/1")
        client.post("/tap", data={"button": "app_mail"})          # 1 mistake
        client.post("/clue")                                       # 1 clue
        client.post("/show-me")                                    # 1 show me
        for n in range(1, 6):
            client.post("/tap", data={"button": correct(1, n)})
        row = database.get_last_attempt(1)
        assert (row["clues_used"], row["show_me_used"], row["mistakes"], row["finished"]) == (1, 1, 1, 1)

    def test_normal_first_try_message(self, client):
        html = page(client.get(play_through(client, 2).location))
        assert "Practise again to see how you improve." in html

    def test_normal_comparison_with_last_time(self, client):
        client.post("/start/1")
        for _ in range(4):
            client.post("/clue")
        for n in range(1, 6):
            client.post("/tap", data={"button": correct(1, n)})
        client.post("/start/1")
        client.post("/clue")
        for n in range(1, 6):
            response = client.post("/tap", data={"button": correct(1, n)})
        html = page(client.get(response.location))
        assert "You used 4 clues last time and only 1 this time." in html

    def test_boundary_exit_saves_unfinished_attempt(self, client):
        client.post("/start/3")
        client.post("/exit")
        assert database.get_last_attempt(3)["finished"] == 0
        assert "Last time: not finished yet" in page(client.get("/"))

    def test_boundary_unfinished_attempt_not_used_for_comparison(self, client):
        client.post("/start/1")
        client.post("/exit")
        html = page(client.get(play_through(client, 1).location))
        assert "Practise again to see how you improve." in html

    def test_boundary_data_still_there_after_restart(self, client, tmp_path):
        play_through(client, 1)
        restarted = app_module.create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db")})
        assert "Last time: done in" in page(restarted.test_client().get("/"))

    def test_invalid_done_page_for_missing_attempt(self, client):
        assert client.get("/done/999").status_code == 404

    def test_invalid_done_page_for_unfinished_attempt(self, client):
        client.post("/start/1")
        client.post("/exit")
        assert client.get(f"/done/{database.get_last_attempt(1)['id']}").status_code == 404

    def test_compare_wording(self):
        last = {"clues_used": 2, "mistakes": 0, "time_taken": 200}
        this = {"clues_used": 3, "mistakes": 0, "time_taken": 100}
        lines = app_module.compare_attempts(this, last)
        assert "3 clues this time (2 last time). Keep practising, it gets easier." in lines
        assert "No mistakes needed, again. Brilliant!" in lines
        assert any("quicker" in line for line in lines)


# ---------- Stage 7: Show me ----------

class TestShowMe:
    def test_normal_show_me_highlights_correct_button_only(self, client):
        client.post("/start/1")
        client.post("/tap", data={"button": "app_whatsapp"})
        html = page(client.post("/show-me", follow_redirects=True))
        assert 'value="chat_ali"\n        class="tap row show-me"' in html
        assert html.count(" show-me\"") == 1
        assert "Step 2 of 5" in html               # does not move on

    def test_boundary_no_highlight_before_show_me_or_after_next_step(self, client):
        client.post("/start/1")
        assert "tap show-me" not in page(client.get("/step")) and " show-me\"" not in page(client.get("/step"))
        client.post("/show-me")
        client.post("/tap", data={"button": "app_whatsapp"})
        assert " show-me\"" not in page(client.get("/step"))

    def test_boundary_pressing_show_me_twice_counts_once(self, client):
        client.post("/start/1")
        client.post("/show-me")
        client.post("/show-me")
        with client.session_transaction() as s:
            assert s["play"]["show_me_count"] == 1

    def test_invalid_show_me_with_no_task(self, client):
        assert client.post("/show-me").location.endswith("/")


# ---------- Stage 8: clues (written hints, no AI) ----------

class TestClues:
    def test_normal_clue_shows_written_hint_for_this_step(self, client):
        client.post("/start/1")
        client.post("/tap", data={"button": "app_whatsapp"})
        html = page(client.post("/clue", follow_redirects=True))
        assert "Look for Ali&#39;s name in the list of chats." in html
        assert "Step 2 of 5" in html

    def test_normal_every_written_hint_follows_the_rules(self, app):
        with database.connect() as conn:
            rows = conn.execute("SELECT task_id, step_number, hint FROM steps").fetchall()
        assert len(rows) == 20
        for row in rows:
            assert hints.is_good_clue(row["hint"]), tuple(row)

    def test_boundary_clue_on_first_step(self, client):
        client.post("/start/1")
        html = page(client.post("/clue", follow_redirects=True))
        assert "green square" in html and "Step 1 of 5" in html

    def test_boundary_clue_on_last_step(self, client):
        play_through(client, 1, upto=4)
        html = page(client.post("/clue", follow_redirects=True))
        assert "red button" in html and "Step 5 of 5" in html

    def test_boundary_24_words_ok_25_words_too_long(self):
        assert hints.is_good_clue(" ".join(["word"] * 24)) is True
        assert hints.is_good_clue(" ".join(["word"] * 25)) is False

    @pytest.mark.parametrize("hint", ["", "   ", None, "Tap the WhatsApp icon to navigate."])
    def test_invalid_missing_or_technical_hint_uses_general_clue(self, hint):
        assert hints.get_clue({"hint": hint}) == hints.FALLBACK_CLUE

    def test_invalid_broken_step_never_crashes(self):
        assert hints.get_clue(None) == hints.FALLBACK_CLUE
        assert hints.get_clue({}) == hints.FALLBACK_CLUE

    def test_invalid_clue_with_no_task_goes_home(self, client):
        assert client.post("/clue").location.endswith("/")

    def test_normal_clue_counted(self, client):
        client.post("/start/1")
        client.post("/clue")
        client.post("/clue")
        with client.session_transaction() as s:
            assert s["play"]["clues"] == 2 and s["play"]["step_clues"] == 2


# ---------- Stage 9: less help next time ----------

class TestLessHelp:
    def test_normal_first_try_shows_both_buttons(self, client):
        client.post("/start/1")
        html = page(client.get("/step"))
        assert "Give me a clue" in html and ">Show me<" in html

    def test_normal_repeat_shows_only_clue_until_one_clue_used(self, client):
        play_through(client, 1)
        client.post("/start/1")
        html = page(client.get("/step"))
        assert "Give me a clue" in html and ">Show me<" not in html
        assert ">Show me<" in page(client.post("/clue", follow_redirects=True))

    def test_boundary_show_me_hidden_again_on_next_step(self, client):
        play_through(client, 1)
        client.post("/start/1")
        client.post("/clue")
        client.post("/tap", data={"button": "app_whatsapp"})
        assert ">Show me<" not in page(client.get("/step"))

    def test_boundary_unfinished_try_does_not_count_as_done_before(self, client):
        client.post("/start/1")
        client.post("/exit")
        client.post("/start/1")
        assert ">Show me<" in page(client.get("/step"))

    def test_invalid_forced_show_me_on_repeat_is_ignored(self, client):
        play_through(client, 1)
        client.post("/start/1")
        client.post("/show-me")
        with client.session_transaction() as s:
            assert s["play"]["show_me"] is False and s["play"]["show_me_count"] == 0


# ---------- Stage 10: typing step ----------

class TestTyping:
    def reach_typing_step(self, client):
        play_through(client, 4, upto=3)
        assert "Step 4 of 5" in page(client.get("/step"))

    @pytest.mark.parametrize("reply", ["I am fine", " i AM fine ", "I   am\tFINE"])
    def test_normal_and_boundary_matching_replies_move_on(self, client, reply):
        self.reach_typing_step(client)
        client.post("/reply", data={"reply": reply, "button": "send_button"})
        assert "Step 5 of 5" in page(client.get("/step"))

    def test_normal_enter_key_without_button_value_still_sends(self, client):
        self.reach_typing_step(client)
        client.post("/reply", data={"reply": "I am fine"})
        assert "Step 5 of 5" in page(client.get("/step"))

    @pytest.mark.parametrize("reply", ["", "    ", None])
    def test_invalid_empty_reply_shows_message_not_mistake(self, client, reply):
        self.reach_typing_step(client)
        data = {"button": "send_button"} if reply is None else {"reply": reply, "button": "send_button"}
        html = page(client.post("/reply", data=data, follow_redirects=True))
        assert "The box is empty" in html and "Step 4 of 5" in html
        with client.session_transaction() as s:
            assert s["play"]["mistakes"] == 0

    @pytest.mark.parametrize("reply", ["I am fin", "I am fine thanks", "x" * 10000])
    def test_invalid_wrong_reply_stays_and_counts(self, client, reply):
        self.reach_typing_step(client)
        html = page(client.post("/reply", data={"reply": reply, "button": "send_button"}, follow_redirects=True))
        assert "Not quite" in html and "Step 4 of 5" in html
        with client.session_transaction() as s:
            assert s["play"]["mistakes"] == 1

    def test_invalid_other_phone_button_on_typing_step(self, client):
        self.reach_typing_step(client)
        client.post("/reply", data={"reply": "I am fine", "button": "back_chats"})
        assert "Step 4 of 5" in page(client.get("/step"))

    def test_invalid_tap_route_cannot_skip_typing(self, client):
        self.reach_typing_step(client)
        client.post("/tap", data={"button": "send_button"})
        assert "Step 4 of 5" in page(client.get("/step"))

    def test_invalid_reply_on_non_typing_step_ignored(self, client):
        client.post("/start/1")
        client.post("/reply", data={"reply": "I am fine"})
        assert "Step 1 of 5" in page(client.get("/step"))


# ---------- Stage 11: big, clear design ----------

class TestDesign:
    def test_css_sizes(self, client):
        css = page(client.get("/static/style.css"))
        assert "html { font-size: 20px; }" in css
        assert "min-height: 60px;" in css

    def test_no_font_size_below_20px(self, client):
        import re
        css = page(client.get("/static/style.css"))
        sizes = [int(n) for n in re.findall(r"font-size:\s*(\d+)px", css)]
        assert sizes and min(sizes) >= 20

    def test_no_javascript_in_pages(self, client):
        client.post("/start/1")
        for html in (page(client.get("/")), page(client.get("/step"))):
            assert "<script" not in html


# ---------- all 20 steps can be completed ----------

@pytest.mark.parametrize("task_id", [1, 2, 3, 4])
def test_every_task_can_be_finished_and_every_correct_button_is_on_screen(client, task_id):
    client.post(f"/start/{task_id}")
    for n in range(1, 6):
        step = database.get_step(task_id, n)
        html = page(client.get("/step"))
        assert f'value="{step["correct_button"]}"' in html, (task_id, n)
        if step["expected_text"]:
            response = client.post("/reply", data={"reply": step["expected_text"], "button": "send_button"})
        else:
            response = client.post("/tap", data={"button": step["correct_button"]})
    assert "/done/" in response.location
