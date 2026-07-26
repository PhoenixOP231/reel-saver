import traceback
import secrets
from models.job import jobs_db, InternalJobInfo
from services.downloader import download_video
from core.exceptions import JobProcessingError

async def process_job_pipeline(job_id: str, url: str):
    """
    Orchestrates the entire video pipeline asynchronously.
    Updates jobs_db at each stage.
    """
    try:
        # Step 1: Download
        jobs_db[job_id].status = "downloading"
        file_path = await download_video(job_id, url, quality=jobs_db[job_id].quality)
        
        # Step 2: Done (transcoding completely skipped)
        jobs_db[job_id].status = "done"
        jobs_db[job_id].file_path = file_path
        jobs_db[job_id].download_token = secrets.token_urlsafe(32)
        
    except JobProcessingError as e:
        jobs_db[job_id].status = "failed"
        jobs_db[job_id].error_message = e.message
    except Exception as e:
        # Catch unexpected errors
        print(f"Unexpected error in job {job_id}: {traceback.format_exc()}")
        jobs_db[job_id].status = "failed"
        jobs_db[job_id].error_message = "An unexpected internal error occurred."
