
import importlib

CONTROLLER_MODULES = [
    "auth_controller",           
    "dashboard_controller",       
    "course_controller",          
    "profile_controller",         
    "admin_controller",           
    "student_results_controller", 
    "question_bank_controller",  
    "quiz_controller",            
    "attempt_controller",         
    "grading_controller",         
    "result_controller",          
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
