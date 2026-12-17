# Online Quiz & Auto-Grading System (CSAI 203 – Fall 2026)

Team: Osama Nabih (202402487), Rawda Kamal (202402142), Eman Mostafa (202402330)

Flask + SQLAlchemy + Jinja2, MVC, monolith, MySQL 8 (SQLite only as a development/test fallback).
Documents (SRS, Design, reports): `/docs`.

## Run with Docker (MySQL + app)
```
docker compose up --build
```
Open http://localhost:5000. Demo logins (loaded because `SEED_DEMO_DATA=1`):
admin@quiz.test / Admin#12345 · instructor@quiz.test / Instructor#123 · student1@quiz.test / Student#1234

Only the application image: `docker build -t quiz-system .` then
`docker run -p 5000:5000 -e SECRET_KEY=change-me -e SEED_DEMO_DATA=1 quiz-system` (uses SQLite inside the container).

## Run locally without Docker
```
pip install -r requirements.txt
cp deployment/.env.example .env        # then edit DATABASE_URL if you use MySQL
cd src && flask --app app init-db && flask --app app seed && cd ..
python run.py                          # http://127.0.0.1:5000
```
Without `DATABASE_URL` the app uses a local SQLite file. For MySQL:
`DATABASE_URL=mysql+pymysql://quiz_user:quiz_pass@localhost:3306/quiz_db`.
First real administrator: `cd src && flask --app app create-admin`.

## Tests
`python -m pytest -q` (runs on in-memory SQLite). The same command runs in GitHub Actions
(`.github/workflows/ci.yml`) on every push and pull request, followed by a Docker build check.

## Layout
`src/app/models` (Model) · `src/app/controllers` (Controller) · `src/app/templates`, `static` (View) ·
`tests` · `deployment` (entrypoint, `.env.example`) · `docs`
