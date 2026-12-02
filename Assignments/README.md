# Assignments

Python assignments for the GenAI training, organised by day.

| Day | File | What it does |
|-----|------|--------------|
| 2 | `assignment2_grade_manager.py` | Command-line Student Grade Manager |
| 3 | `assignment3_cricbuzz_score.py` | Reads the latest live cricket score from Cricbuzz with Playwright |
| 3 | `daily_report-bot/daily_report_bot.py` | PyAutoGUI bot that builds a daily weather report in Excel |
| 4 | `assignment4_fast_api.py` | A basic FastAPI app |
| 4 | `assignment4_grade_app.py` | **Main Week 1 app:** the Grade Manager as a Streamlit web app ([screenshot](#day-4--student-grade-manager-streamlit)) |
| – | `app.py` | Command-line chatbot using a local Ollama model |

## Setup

Requires Python 3.9+.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
playwright install chromium
```

`requirements.txt` covers every script in this folder. The daily report bot also needs Windows, Microsoft Edge and Microsoft Excel.

---

## Day 2 – Student Grade Manager (CLI)

A menu-driven program to add students and see their results.

```bash
python assignment2_grade_manager.py
```

- **1. Add Student** – enter a name and a mark (0–100). Empty names and invalid or out-of-range marks are rejected.
- **2. Show Results** – prints a table of name, mark and grade, plus the average, highest and lowest marks.
- **3. Quit**

Grade scale:

| Mark | Grade |
|------|-------|
| 90–100 | A |
| 80–89 | B |
| 70–79 | C |
| 60–69 | D |
| below 60 | E |

## Day 3 – Cricbuzz live score (Playwright)

Opens [cricbuzz.com](https://www.cricbuzz.com) in Chromium, waits for the score strip to load (it is filled in by JavaScript), and prints the score of the match that is live now, or the most recent match if none is live. A screenshot is saved to `score.png`.

```bash
python assignment3_cricbuzz_score.py              # visible browser
python assignment3_cricbuzz_score.py --headless   # no browser window
```

It waits up to 30 seconds for a score to appear and exits with an error if none does, or if the site blocks the browser.

## Day 3 – Daily report bot (PyAutoGUI)

Located in `daily_report-bot/`. The bot works the way a person would, using the mouse and keyboard:

1. Opens Microsoft Edge from the Run dialog and loads the weather for a city from `wttr.in`.
2. Copies the page text (Ctrl+A, Ctrl+C).
3. Opens Excel: a new workbook, or today's report if it already exists.
4. Adds a row: date and time | weather data | a short comment (e.g. "Carry an umbrella").
5. Saves the workbook as `reports/daily_report_YYYY-MM-DD.xlsx`.
6. Saves a screenshot of the sheet in `screenshots/`.

**Requirements:** Windows, Microsoft Edge and Microsoft Excel.

```bash
cd daily_report-bot
python daily_report_bot.py                          # default city: London
python daily_report_bot.py --city Chennai --keep-open
```

| Option | Meaning |
|--------|---------|
| `--city` | City for the weather lookup (default `London`) |
| `--keep-open` | Leave Excel open when finished |

> Do not touch the mouse or keyboard while the bot runs. To stop it, move the mouse into any corner of the screen. If a step fails, a screenshot of the screen is saved as `screenshots/error_<timestamp>.png`.

## Day 4 – FastAPI app

```bash
uvicorn assignment4_fast_api:app --reload
```

Then open <http://127.0.0.1:8000>, or the interactive docs at <http://127.0.0.1:8000/docs>.

| Endpoint | Example | Response |
|----------|---------|----------|
| `GET /` | `/` | `{"message": "Welcome to my first FastAPI app!"}` |
| `GET /greet/{name}` | `/greet/Sri` | `{"message": "Hello, Sri! Nice to meet you."}` |
| `GET /add?a=&b=` | `/add?a=5&b=3` | `{"a": 5, "b": 3, "sum": 8}` |

## Day 4 – Student Grade Manager (Streamlit)

The main app for Week 1: the Day 2 command-line Grade Manager rebuilt as a web page, using the same grade scale.

![Student Grade Manager Streamlit app with five students, their grades, and the average, highest and lowest marks](screenshots/grade_app.png)

```bash
streamlit run assignment4_grade_app.py
```

Streamlit opens the app in your browser at <http://localhost:8501>.

**Layout**

- **Input row** – a Name box, a Mark box (0–100, with − / + buttons) and an **Add** button on one line. The form clears after each student is added, so several students can be entered quickly.
- **Messages** – a green message confirms each student added; a red one appears if the name is empty. The Mark box does not accept values outside 0–100.
- **Results** – once a student is added, a table of Name, Mark and Grade appears on the left, with the **Average**, **Highest** and **Lowest** marks on the right. These update with every new student.
- **Clear All Students** – removes all records and returns to the empty state ("No student records available!").

Records are kept for the browser session only; refreshing the page starts with an empty list.

## Ollama chatbot (`app.py`)

A simple command-line chatbot that talks to a model running locally in [Ollama](https://ollama.com). Replies are streamed as they are generated, and the conversation history is kept so the bot remembers earlier messages.

**Requirements:** Ollama installed and running (`ollama serve`), with the model pulled, e.g. `ollama pull qwen2.5`.

```bash
python app.py                     # default model: qwen2.5:latest
python app.py --model qwen3:4b    # any model you have pulled
```

| Command | Meaning |
|---------|---------|
| `/reset` | Clear the conversation history (the system prompt is kept) |
| `/exit`, `exit`, `quit`, Ctrl+C | Quit |

If the Ollama server is not running or the model is missing, the error is printed and the chat continues; the failed message is not added to the history.
