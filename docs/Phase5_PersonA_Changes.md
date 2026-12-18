# Phase 5 – Person A: files added / changed

## New files
| Path | Purpose |
|---|---|
| src/app/models/results.py | FR-20 rules: what a released grade is, official grade by policy, per-question feedback |
| src/app/models/account_rules.py | FR-03 rules: when an account has history, when a role change is refused |
| src/app/controllers/profile_controller.py | FR-03 – own profile (name, password) |
| src/app/controllers/admin_controller.py | FR-03 – admin: create instructor, role, (de)activate, delete refusal, reassign quiz |
| src/app/controllers/student_results_controller.py | FR-20 – student results and per-attempt feedback |
| src/app/templates/profile.html, admin_users.html, admin_quizzes.html, student_results.html, student_attempt_results.html | Views |
| tests/test_profile.py, test_admin_users.py, test_student_results.py | 33 new tests |
| Dockerfile, .dockerignore, .gitattributes, docker-compose.yml, deployment/docker-entrypoint.sh | Docker deployment (app + MySQL) |
| .github/workflows/ci.yml | CI: unit tests, then Docker build and start check, on every push and PR |

## Changed files
| Path | Change |
|---|---|
| src/app/controllers/__init__.py | 3 new module names (+ result_controller for C) |
| src/app/templates/base.html | nav links: Profile (all), Users and Quizzes (admin) |
| src/app/templates/student_dashboard.html | "View results" link when the student has attempts |
| src/app/config.py | optional `.env` loading (python-dotenv) |
| requirements.txt | + cryptography, python-dotenv, gunicorn |
| deployment/.env.example, README.md | updated |

## Traceability (Phase 5, Person A)
| FR | Status | Where | Tests |
|---|---|---|---|
| FR-03 profile | Done | profile_controller.py | test_profile.py |
| FR-03 admin (UC-05, A-3) | Done | admin_controller.py, account_rules.py | test_admin_users.py |
| FR-20 student results (UC-24) | Done | student_results_controller.py, models/results.py | test_student_results.py |
| Deployment: Docker, CI | Done (Docker build not run in the authoring sandbox) | Dockerfile, ci.yml | CI run on GitHub |
