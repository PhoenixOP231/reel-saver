import os
import time
import asyncio
from core.config import TEMP_DIR, MAX_FILE_AGE_SECONDS

async def cleanup_old_files():
    """
    Background task to run periodically and delete files in TEMP_DIR 
    that are older than MAX_FILE_AGE_SECONDS.
    """
    while True:
        try:
            now = time.time()
            for filename in os.listdir(TEMP_DIR):
                file_path = os.path.join(TEMP_DIR, filename)
                if os.path.isfile(file_path):
                    # Check file modification time
                    if now - os.path.getmtime(file_path) > MAX_FILE_AGE_SECONDS:
                        try:
                            os.remove(file_path)
                            print(f"[Cleanup] Deleted old file: {file_path}")
                        except Exception as e:
                            print(f"[Cleanup] Failed to delete {file_path}: {e}")
        except Exception as e:
            print(f"[Cleanup] Error during cleanup cycle: {e}")
            
        # Sleep for 10 minutes before checking again
        await asyncio.sleep(600)
