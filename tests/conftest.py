import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_module  # noqa: E402
import database  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    return app_module.create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db"),
                                  "SECRET_KEY": "test"})


@pytest.fixture
def client(app):
    return app.test_client()


def correct(task_id, step_number):
    return database.get_step(task_id, step_number)["correct_button"]


def play_through(client, task_id, upto=5):
    """Starts a task and taps the right button on steps 1..upto. Returns the last response."""
    client.post(f"/start/{task_id}")
    response = None
    for n in range(1, upto + 1):
        step = database.get_step(task_id, n)
        if step["expected_text"]:
            response = client.post("/reply", data={"reply": step["expected_text"], "button": "send_button"})
        else:
            response = client.post("/tap", data={"button": step["correct_button"]})
    return response
