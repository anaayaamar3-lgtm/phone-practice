"""Creates the tables and adds the 4 tasks and their 20 steps.

Run once with:  python setup_db.py
Re-running it refreshes the tasks and steps but keeps every saved attempt.
"""
import sqlite3
import sys

import database

# The 4 tasks and their 20 steps. Each step stores the screen to show,
# the instruction, the name of the correct button, and the written clue.
# All steps were checked by completing every task in the app.
TASKS = [
    # (id, title, app, description, story, done_message)
    (1, "Call a family member", "WhatsApp",
     "Make a voice call to Ali on WhatsApp.",
     "It's Ali's birthday. Let's call to wish him happy birthday.",
     "You made the call all by yourself."),
    (2, "See family photos", "Facebook",
     "Look at the photos Maya shared on Facebook.",
     "Your granddaughter Maya shared photos from her school trip. Let's have a look.",
     "You found and liked Maya's photos."),
    (3, "Read an email", "Mail",
     "Open and read an email in the Mail app.",
     "The Health Centre sent you an email about your appointment. Let's read it.",
     "You opened the email and read the letter."),
    (4, "Reply to a message", "WhatsApp",
     "Type a reply to Sara on WhatsApp.",
     "Sara sent you a message asking how you are. Let's write back.",
     "You typed and sent a reply to Sara."),
]

STEPS = [
    # (task_id, step_number, screen, instruction, correct_button, hint, expected_text)
    (1, 1, "home", "Tap the WhatsApp app.", "app_whatsapp",
     "Look for the green square with the word WhatsApp under it.", None),
    (1, 2, "wa_chats", "Tap Ali's chat.", "chat_ali",
     "Look for Ali's name in the list of chats.", None),
    (1, 3, "wa_chat_ali", "Tap the phone button at the top to call Ali.", "call_button",
     "At the top, next to Ali's name, there is a small phone. Tap it.", None),
    (1, 4, "wa_call", "Ali answered! Tap Speaker so you can hear him clearly.", "btn_speaker",
     "Look at the round buttons near the bottom. Tap the one that says Speaker.", None),
    (1, 5, "wa_call_speaker", "Say happy birthday, then tap the red button to end the call.", "end_call",
     "The red button at the bottom ends the call.", None),

    (2, 1, "home", "Tap the Facebook app.", "app_facebook",
     "Look for the blue square with the word Facebook under it.", None),
    (2, 2, "fb_feed", "Tap Maya's post to open it.", "post_maya",
     "Look for Maya's name and her school trip photos.", None),
    (2, 3, "fb_post", "Tap the first photo to see it bigger.", "photo_1",
     "The first photo is the one on the left.", None),
    (2, 4, "fb_photo_1", "Tap the arrow on the right to see the next photo.", "next_photo",
     "The arrow pointing right is on the right-hand side of the photo.", None),
    (2, 5, "fb_photo_2", "Tap Like to show Maya you enjoyed her photos.", "like_button",
     "Look under the photo for the button with a thumbs up.", None),

    (3, 1, "home", "Tap the Mail app.", "app_mail",
     "Look for the light blue square with the word Mail under it.", None),
    (3, 2, "mail_inbox", "Tap the email from the Health Centre.", "email_health",
     "Look for the words Health Centre in your list of emails.", None),
    (3, 3, "mail_email", "The email has a letter with it. Tap the letter to open it.", "attachment",
     "Below the message there is a box with a paper symbol. Tap it.", None),
    (3, 4, "mail_letter", "Read the letter. When you have finished, tap Done.", "letter_done",
     "Done is at the top of the screen.", None),
    (3, 5, "mail_email", "Tap Inbox at the top to go back to your emails.", "back_inbox",
     "Look at the top left for the word Inbox with an arrow.", None),

    (4, 1, "home", "Tap the WhatsApp app.", "app_whatsapp",
     "Look for the green square with the word WhatsApp under it.", None),
    (4, 2, "wa_chats_sara", "Tap Sara's chat. She has a new message.", "chat_sara",
     "Sara's chat has a green circle with the number 1.", None),
    (4, 3, "wa_chat_sara", "Tap the message box at the bottom to start writing.", "message_box",
     "The long white box at the bottom says Message. Tap it.", None),
    (4, 4, "wa_typing", "Type I am fine in the box, then tap Send.", "send_button",
     "Type the three words I am fine, then tap the green Send button.", "I am fine"),
    (4, 5, "wa_chat_sara_sent", "Your reply is sent! Tap the back arrow to go back to your chats.", "back_chats",
     "The back arrow is at the top left, next to Sara's name.", None),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id           INTEGER PRIMARY KEY,
    title        TEXT NOT NULL,
    app          TEXT NOT NULL CHECK (app IN ('WhatsApp', 'Facebook', 'Mail')),
    description  TEXT NOT NULL,
    story        TEXT NOT NULL,
    done_message TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS steps (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id        INTEGER NOT NULL REFERENCES tasks(id),
    step_number    INTEGER NOT NULL CHECK (step_number BETWEEN 1 AND 5),
    screen         TEXT NOT NULL,
    instruction    TEXT NOT NULL,
    correct_button TEXT NOT NULL,
    hint           TEXT NOT NULL,   -- the written clue
    expected_text  TEXT,
    UNIQUE (task_id, step_number)
);

CREATE TABLE IF NOT EXISTS attempts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id      INTEGER NOT NULL REFERENCES tasks(id),
    started_at   TEXT NOT NULL,
    clues_used   INTEGER NOT NULL DEFAULT 0,
    show_me_used INTEGER NOT NULL DEFAULT 0,
    mistakes     INTEGER NOT NULL DEFAULT 0,
    time_taken   INTEGER NOT NULL DEFAULT 0,  -- seconds
    finished     INTEGER NOT NULL DEFAULT 0   -- 1 = finished, 0 = left early
);
"""


def create_tables(conn):
    # The steps table is rebuilt every time from STEPS below; attempts are never touched.
    conn.execute("DROP TABLE IF EXISTS steps")
    conn.executescript(SCHEMA)


def add_tasks(conn):
    # Parameterised queries: values are passed separately, never pasted into the SQL.
    conn.executemany(
        "INSERT OR REPLACE INTO tasks (id, title, app, description, story, done_message) "
        "VALUES (?, ?, ?, ?, ?, ?)", TASKS)
    conn.execute("DELETE FROM steps")
    conn.executemany(
        "INSERT INTO steps (task_id, step_number, screen, instruction, correct_button, "
        "hint, expected_text) VALUES (?, ?, ?, ?, ?, ?, ?)", STEPS)


def setup(db_path=None):
    conn = sqlite3.connect(db_path or database.DB_PATH)
    try:
        create_tables(conn)
        add_tasks(conn)
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else database.DB_PATH
    setup(path)
    print(f"Database ready: {path}")
