# GenAI Project Repo

Code written during a GenAI training programme, from Python basics through automation and web APIs to LangChain and Retrieval-Augmented Generation (RAG). Each folder is a self-contained project with its own README.

![Student Grade Manager – the Week 1 Streamlit app](Assignments/screenshots/grade_app.png)

*Week 1 main app: the Student Grade Manager in Streamlit ([details](Assignments/README.md#day-4--student-grade-manager-streamlit)).*

## Projects

| Folder | Topic | Highlights | Main tools |
|--------|-------|------------|------------|
| [`python_basic_programs_1/`](python_basic_programs_1/README.md) | Python basics | Calculator, data types and control statements, functions, file handling | Python standard library |
| [`Assignments/`](Assignments/README.md) | Week 1 assignments | Student Grade Manager (CLI and Streamlit), Cricbuzz live score scraper, daily report bot, first FastAPI app, Ollama chatbot | Streamlit, Playwright, PyAutoGUI, FastAPI, Ollama |
| [`rpa_automation_2/`](rpa_automation_2/README.md) | RPA | WhatsApp welcome messages from Excel, NSE Nifty 50 scraper with email report, stock insights app (Flask API + Streamlit UI) | PyAutoGUI, Playwright, Flask, Streamlit, Plotly |
| [`flask/`](flask/README.md) | Web basics | Minimal Flask app: HTML, URL parameters, query strings, JSON POST | Flask |
| [`sttm_app/`](sttm_app/README.md) | Full-stack app | Source-to-Target Mapping manager: add, edit, filter, import and export mappings, and run loads in Snowflake | Flask, React, SQLAlchemy, Snowflake |
| [`Langchain_3/`](Langchain_3/README.md) | LangChain | Document loaders, text splitters, embeddings, FAISS and ChromaDB vector stores | LangChain, FAISS, ChromaDB |
| [`RAG/`](RAG/README.md) | RAG | Comparison of RAG strategies, medical Q&A assistant, RAG explorer, vegetarian diet planner chatbot | OpenAI, sentence-transformers, FAISS, BM25, Streamlit |

`hello_world.py` is the first program of the course.

## Getting started

Requires **Python 3.10+** (and Node.js for the `sttm_app` frontend).

```bash
git clone <this-repo-url>
cd genai_project_repo

python -m venv .venv
.venv\Scripts\activate            # Windows
# source .venv/bin/activate       # macOS / Linux
```

Install the dependencies for **one project** (recommended), using the `requirements.txt` in its folder:

```bash
pip install -r Assignments/requirements.txt
playwright install chromium       # only for projects that use Playwright
```

Or install everything at once from the top-level file:

```bash
pip install -r requirements.txt
playwright install chromium
```

Then follow the README in the project's folder to run it. For example, the Week 1 Streamlit app:

```bash
cd Assignments
streamlit run assignment4_grade_app.py
```

### Configuration

Some projects need credentials or local services:

- **RAG/** – an OpenAI API key in `RAG/.env` (see [RAG/README.md](RAG/README.md)).
- **sttm_app/** – Snowflake connection details in `sttm_app/backend/.env`; copy `.env.example` to start.
- **Assignments/app.py** – [Ollama](https://ollama.com) running locally with a model pulled.
- **Assignments/daily_report-bot/** and **rpa_automation_2/** – Windows desktop automation; some scripts need Microsoft Edge, Excel or WhatsApp Web.

## Repository layout

```
genai_project_repo/
├── README.md                  # this file
├── requirements.txt           # all Python dependencies (includes each project's file)
├── hello_world.py
├── python_basic_programs_1/   # Python fundamentals
├── Assignments/               # Week 1 assignments (Grade Manager, Playwright, FastAPI, ...)
├── rpa_automation_2/          # RPA with PyAutoGUI and Playwright
├── flask/                     # Flask demo
├── sttm_app/                  # Flask + React full-stack app
├── Langchain_3/               # LangChain loaders, splitters, embeddings, vector stores
└── RAG/                       # RAG strategies and Streamlit apps
```
