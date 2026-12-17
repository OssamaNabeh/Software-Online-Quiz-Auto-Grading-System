"""Controller layer. Each member's controller module exposes a Flask Blueprint called `bp`.
Modules that do not exist yet (other members' work) are skipped, so branches can be merged
in any order without touching this file."""
import importlib

CONTROLLER_MODULES = [
    "auth_controller",            # A  - FR-01
    "dashboard_controller",       # A  - FR-02 (role homes), FR-10
    "course_controller",          # A  - FR-04
    "profile_controller",         # A  - FR-03 (profile)          [Phase 5]
    "admin_controller",           # A  - FR-03 (admin functions)  [Phase 5]
    "student_results_controller", # A  - FR-20                    [Phase 5]
    "question_bank_controller",   # B  - FR-06 (and questions, FR-05)
    "quiz_controller",            # B  - FR-07, FR-08, FR-09
    "attempt_controller",         # C  - FR-11, FR-12, FR-13 (+ FR-15)
    "grading_controller",         # C  - FR-14 (internal call, may expose no routes)
    "result_controller",          # C  - FR-19 release / hide     [Phase 5]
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
