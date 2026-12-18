"""Controller layer. Each member's controller module exposes a Flask Blueprint called `bp`.
Modules that do not exist yet (other members' work) are skipped, so branches can be merged
in any order without touching this file."""
import importlib

CONTROLLER_MODULES = [
    "auth_controller",            # A  - FR-01
    "dashboard_controller",       # A  - FR-02 (role homes), FR-10
    "course_controller",          # A  - FR-04
    "question_bank_controller",   # B  - FR-06 (and questions, FR-05)
    "question_controller",        # B  - FR-05 (Question CRUD & copy-on-edit)
    "quiz_controller",            # B  - FR-07, FR-08, FR-09
    "attempt_controller",         # C  - FR-11, FR-12, FR-13 (+ FR-15)
    "grading_controller",         # C  - FR-14 (internal call, may expose no routes)
    "instructor_review_controller", #B - FR-18,21 (Instructor review of attempts)
]


def register_controllers(app):
    for name in CONTROLLER_MODULES:
        try:
            module = importlib.import_module(f"{__package__}.{name}")
        except ModuleNotFoundError as exc:
            if exc.name == f"{__package__}.{name}":
                continue
            raise
        bp = getattr(module, "bp", None)
        if bp is not None:
            app.register_blueprint(bp)
