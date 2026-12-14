import os
import time
import asyncio
from core.config import TEMP_DIR, MAX_FILE_AGE_SECONDS
from models.job import jobs_db

async def cleanup_old_files():
    """
    Background task to periodically delete files and job entries older than MAX_FILE_AGE_SECONDS.
    """
    while True:
        try:
            now = time.time()
            for filename in os.listdir(TEMP_DIR):
                file_path = os.path.join(TEMP_DIR, filename)
                if os.path.isfile(file_path):
                    if now - os.path.getmtime(file_path) > MAX_FILE_AGE_SECONDS:
                        try:
                            os.remove(file_path)
                        except OSError:
                            pass
            expired_jobs = [
                jid for jid, job in list(jobs_db.items())
                if job.created_at and (now - job.created_at > MAX_FILE_AGE_SECONDS)
            ]
            for jid in expired_jobs:
                jobs_db.pop(jid, None)
        except Exception as e:
            print(f"[Cleanup] Error during cleanup cycle: {e}")
            
        await asyncio.sleep(300)
