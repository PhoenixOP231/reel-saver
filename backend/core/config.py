import os

# Define temporary storage directory
TEMP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "temp")

# Max age for files (in seconds) before they are deleted (e.g. 1 hour)
MAX_FILE_AGE_SECONDS = 3600

# Optional path for yt-dlp cookies to support authenticated downloads
COOKIES_FILE = os.getenv("COOKIES_FILE", None)

# Security
API_KEY = os.getenv("API_KEY", "dev-secret-key") # Change in production
FRONTEND_URL = os.getenv("FRONTEND_URL", "*")

# Ensure temp directory exists
os.makedirs(TEMP_DIR, exist_ok=True)

# Note on Deployment Constraints:
# The application stores job status in a Python dictionary (in-memory).
# Therefore, Uvicorn MUST be run with a single worker (`--workers 1`). 
# If we ever need to scale horizontally to multiple workers or nodes, 
# we must replace the in-memory dict with Redis or SQLite.
