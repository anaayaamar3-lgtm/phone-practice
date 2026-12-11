# Phone Practice

A pretend phone that teaches four everyday tasks, step by step. Built with Python Flask,
SQLite, HTML and CSS (no JavaScript), following the build guide.

## Run it on your computer

```
pip install -r requirements.txt
cp .env.example .env        # sets SECRET_KEY
python setup_db.py          # creates app.db with the 4 tasks and 20 steps
python app.py               # open http://localhost:5000
```

Clues are written hints stored in the database. There is no AI and nothing to pay for.

## Run the tests

```
python -m pytest -q tests
```

75 tests cover every stage with normal, boundary and invalid inputs (see `tests/test_app.py`,
one class per build stage).

## Put it online for free (PythonAnywhere)

PythonAnywhere's free account runs one Flask app at `yourname.pythonanywhere.com`, keeps the
SQLite file on disk (so attempts are saved), and needs no card.

1. Sign up for a free "Beginner" account at pythonanywhere.com.
2. Files tab: upload this folder (or the zip) to `/home/yourname/phone-practice`.
3. Bash console: `cd phone-practice && pip install --user flask python-dotenv && python setup_db.py`
4. Web tab: Add a new web app, Manual configuration, Python 3.x.
5. Open the WSGI file it shows and replace its contents with:
   ```python
   import sys
   sys.path.insert(0, "/home/yourname/phone-practice")
   from app import create_app
   application = create_app()
   ```
6. Add a `.env` file with `SECRET_KEY=some-long-random-text`.
7. Press Reload. Free apps must be extended once a month with the button on the Web tab.

## Files

| File | What it does |
|---|---|
| `app.py` | the pages and what happens on each tap |
| `database.py` | saving and loading data (all parameterised queries) |
| `hints.py` | written clues, with the under-25-words and no-jargon check |
| `setup_db.py` | creates the tables and adds the tasks and steps |
| `templates/` | `home.html`, `step.html`, `done.html` |
| `static/style.css` | sizes and colours (text 20px+, buttons 60px+) |

## Code to capture for the report

| # | What | Where |
|---|---|---|
| 1 | Creating the tables, one parameterised query | `setup_db.py` `SCHEMA`; `database.py` `get_step` |
| 2 | Route that checks a tap (if / else) | `app.py` `tap()` |
| 3 | Counting clues, Show me uses and mistakes | `app.py` `new_play()`, `wrong_tap()`, `clue()`, `show_me()` |
| 4 | Saving an attempt; finding the previous one | `database.py` `save_attempt()`, `get_previous_attempt()` |
| 5 | Template logic that highlights for Show me | `templates/step.html` `tap` macro |
| 6 | Clue function: word count, jargon check, fallback | `hints.py` `get_clue()`, `is_good_clue()` |
| 7 | Hiding Show me on repeat attempts | `app.py` `show_me_allowed()` |
| 8 | Typing-step comparison | `app.py` `normalise()` and `reply()` |
| 9 | CSS rules for text and button sizes | `static/style.css` top of file |

## Guesses to check (not in the build guide)

- The wording of 19 of the 20 steps, the stories and the Facebook and Mail phone screens.
- `steps.backup_hint` is called `steps.hint`, since it is now the only clue.
- Extra columns: `tasks.description` and `tasks.done_message` (home card and Well done text),
  `steps.screen` (which phone screen to draw).
- An empty typed reply shows a message but is not counted as a mistake; a wrong reply is.
- Pressing Exit saves the attempt as not finished. Only finished attempts count as
  "done before" and are used for the comparison.
- No AI: you decided clues are written hints, so the guide's AI timeout and Wi-Fi-off tests
  are replaced by checks that every hint is under 25 words with no technical words.
