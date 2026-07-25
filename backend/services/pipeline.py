import traceback
from models.job import jobs_db, InternalJobInfo
from services.downloader import download_video
from services.media_info import is_h264_codec
from services.transcoder import transcode_to_h264
from core.exceptions import JobProcessingError

async def process_job_pipeline(job_id: str, url: str):
    """
    Orchestrates the entire video pipeline asynchronously.
    Updates jobs_db at each stage.
    """
    try:
        # Step 1: Download
        jobs_db[job_id].status = "downloading"
        file_path = await download_video(job_id, url)
        
        # Step 2: Check Codec
        jobs_db[job_id].status = "checking"
        is_h264 = await is_h264_codec(file_path)
        
        # Step 3: Transcode (if necessary)
        if not is_h264:
            jobs_db[job_id].status = "transcoding"
            file_path = await transcode_to_h264(job_id, file_path)
            
        # Step 4: Done
        import secrets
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
