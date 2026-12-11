import os

# Keep any data a test writes inside the project, never in the user's home.
os.environ.setdefault("OSUM_DATA_DIR", os.path.join(os.path.dirname(__file__), "..", ".data", "test"))
