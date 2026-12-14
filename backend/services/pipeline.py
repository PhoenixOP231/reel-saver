import traceback
import secrets
from models.job import jobs_db
from services.downloader import download_video
from services.media_info import inspect_media_compatibility
from services.transcoder import transcode_for_ios
from core.exceptions import JobProcessingError


async def process_job_pipeline(job_id: str, url: str):
    """
    Orchestrates the entire video pipeline asynchronously:
    download -> inspect codecs/faststart -> transcode/remux for iPhone if needed -> ready.
    """
    try:
        # Step 1: Download
        jobs_db[job_id].status = "downloading"
        file_path = await download_video(job_id, url, quality=jobs_db[job_id].quality)

        # Step 2: Inspect iPhone compatibility (H.264 yuv420p + AAC/MP3/ALAC + MP4 faststart)
        jobs_db[job_id].status = "checking"
        compat = await inspect_media_compatibility(file_path)

        # Step 3: Transcode or faststart-remux when needed
        if (
            compat["video_ios_ok"]
            and compat["audio_ios_ok"]
            and compat["container_ok"]
            and compat["faststart_ok"]
        ):
            jobs_db[job_id].conversion_mode = "native"
        else:
            jobs_db[job_id].status = "transcoding"
            jobs_db[job_id].progress = 0

            def update_progress(pct: int):
                if job_id in jobs_db:
                    jobs_db[job_id].progress = pct

            file_path = await transcode_for_ios(
                job_id,
                file_path,
                video_ios_ok=compat["video_ios_ok"],
                audio_ios_ok=compat["audio_ios_ok"],
                width=compat["width"],
                height=compat["height"],
                fps=compat["fps"],
                duration=compat["duration"],
                on_progress=update_progress,
            )
            jobs_db[job_id].conversion_mode = (
                "remuxed" if (compat["video_ios_ok"] and compat["audio_ios_ok"]) else "transcoded"
            )

        # Step 4: Done
        jobs_db[job_id].progress = 100
        jobs_db[job_id].status = "done"
        jobs_db[job_id].file_path = file_path
        jobs_db[job_id].download_token = secrets.token_urlsafe(32)

    except JobProcessingError as e:
        jobs_db[job_id].status = "failed"
        jobs_db[job_id].error_message = e.message
    except Exception:
        print(f"Unexpected error in job {job_id}: {traceback.format_exc()}")
        jobs_db[job_id].status = "failed"
        jobs_db[job_id].error_message = "An unexpected internal error occurred."
