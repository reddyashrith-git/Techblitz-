# TECHBLITZ

TECHBLITZ is an online assessment platform for organizations, schools, coding clubs, and recruiting teams. Organizers create an account, build and publish assessments, share candidate links, and review results from one workspace.

The main website (`/`) opens the public TECHBLITZ landing page, where visitors can create an organizer account or sign in.

## Features

### Public website and organizer accounts

- Public landing page describing the platform and linking to sign-up and sign-in.
- Organizer registration with an organization workspace.
- Organizer sign-in, sign-out, profile management, and password reset.
- Organization-scoped tests, question banks, and results.

### Organizer workspace

- Dashboard summary of tests, candidates, completed assessments, and average scores.
- Test list and test builder.
- Create and duplicate assessments.
- Configure assessment name, category, instructions, duration, attempts, pass percentage, marking, randomization, browser-monitoring settings, result visibility, and access code.
- Save tests as drafts and publish tests when they have questions.
- Generate a unique candidate link when publishing.

### Questions

- Import question files in `.xlsx`, `.xls`, or `.csv` formats.
- Preview and validate imported questions before saving them to a test.
- Support question text, four options, correct answer, marks, and optional topic, difficulty, and explanation.
- Save and organize reusable questions in an organization question bank.
- Add questions to assessments and duplicate tests with their questions.

### Candidate assessment

- Candidates open the unique link provided by an organizer.
- Candidate entry collects name and email; organization name, candidate ID, and team ID can also be supplied. An access code is required when configured.
- Timed assessments use server-side timing and support automatic submission.
- Answers are evaluated on the server using the test's marking and negative-marking settings.
- Browser monitoring can report tab visibility changes, window focus changes, fullscreen exits, and restricted clipboard or keyboard actions where supported.
- Warnings, candidate blocking, and proctoring actions are available in the assessment workflow.

Browser monitoring is limited to browser events. It cannot guarantee detection of external devices or activity outside the browser.

### Results

- Organizer results page with candidate counts, average/highest/lowest scores, rankings, and violation totals.
- Candidate scorecards with per-question responses and marks.
- Download results as Excel and candidate scorecards as PDF.
- Results can be hidden from candidates according to test settings.

## Project layout

```text
app.py                    Root development and WSGI entry point
backend/
  app.py                  Flask application factory and database setup
  config.py               Environment and database configuration
  data/                   Database seeding
  models/                 Database models
  routes/                 Application and API routes
  services/               Imports, scoring, timers, reports, and monitoring
frontend/
  templates/              HTML pages
  static/                 CSS and JavaScript
tests/                    Automated tests
sample_data/              Example spreadsheets
instance/                 Local SQLite database (created at runtime)
uploads/                  Temporary upload storage (created at runtime)
requirements.txt          Python dependencies
.env.example              Example local configuration
```

The root `app.py` forwards to `backend/app.py` to preserve the `python app.py` and `app:app` entry points. Flask loads templates and static assets from `frontend/`.

## Run locally

Requirements: Python 3.11 or newer.

From the project root:

```bash
python -m venv venv
```

Activate the environment:

```powershell
# Windows
venv\Scripts\activate
```

```bash
# macOS or Linux
source venv/bin/activate
```

Install dependencies and start the server:

```bash
pip install -r requirements.txt
python app.py
```

Open [http://127.0.0.1:5050](http://127.0.0.1:5050). The default server port is `5050`; set `PORT` to use another port.

## Main pages

| Page | Local URL |
|---|---|
| Public landing page | `http://127.0.0.1:5050/` |
| Organizer sign-up | `http://127.0.0.1:5050/organizer/register` |
| Organizer sign-in | `http://127.0.0.1:5050/organizer/login` |
| Organizer dashboard | `http://127.0.0.1:5050/organizer/dashboard` |
| Organizer tests | `http://127.0.0.1:5050/organizer/tests` |
| New assessment | `http://127.0.0.1:5050/organizer/tests/new` |
| Question bank | `http://127.0.0.1:5050/organizer/question-bank` |

## Configuration

Copy `.env.example` to `.env` and set values for your environment. The app uses SQLite and the local `instance/` directory by default.

```text
SECRET_KEY=replace-with-a-random-secret
DATABASE_URL=sqlite:///instance/database.db
PORT=5050
```

Supported database URL formats depend on the database driver installed, for example:

```text
sqlite:///instance/database.db
postgresql://user:password@localhost:5432/techblitz
```

Do not commit `.env`, passwords, API keys, or production credentials.

## Tests

Run all tests from the project root:

```bash
python -m pytest -q
```

Run only the organizer workflow tests:

```bash
python -m pytest tests/test_organizer_workflow.py -v
```

## Deployment

For production, run behind a production WSGI server and HTTPS. Example with Gunicorn:

```bash
gunicorn -w 4 -b 0.0.0.0:5050 app:app
```

Set a strong `SECRET_KEY`, configure a persistent production database, and keep local secrets out of source control.
