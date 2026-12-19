import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
from app import create_app
app = create_app(os.environ.get("APP_CONFIG", "development"))
if __name__ == "__main__":
    app.run(debug=False)
