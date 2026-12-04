# Online Quiz & Auto-Grading System (CSAI 203 – Fall 2026)

Team: Osama Nabih (202402487), Rawda Kamal (202402142), Eman Mostafa (202402330)

Flask + SQLAlchemy + Jinja2, MVC, monolith. Docs are in `/docs` (SRS, Design, Phase 4 traceability, team guide).

## Run locally
```
pip install -r requirements.txt
cd src && export FLASK_APP=app && flask init-db && flask seed && cd ..
python run.py            # http://127.0.0.1:5000
```
Default DB is SQLite. For MySQL set `DATABASE_URL=mysql+pymysql://user:pass@host/db` (see `deployment/.env.example`).

First administrator (real deployment): `cd src && flask create-admin`

Demo logins (from `flask seed`): admin@quiz.test / Admin#12345 · instructor@quiz.test / Instructor#123 · student1@quiz.test / Student#1234

## Tests
`python -m pytest -q`

## Layout
`src/app/models` (Model) · `src/app/controllers` (Controller) · `src/app/templates`, `static` (View) · `tests` · `deployment` · `docs`
