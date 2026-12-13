import os
import gc
import shutil
import asyncio
import yt_dlp
from core.config import TEMP_DIR, COOKIES_FILE
from core.exceptions import JobProcessingError

QUALITY_FORMAT_SELECTORS = {
    "lowest": "worstvideo[height>0][vcodec^=avc1]+worstaudio/worst[height>0][vcodec^=avc1]/worstvideo[height>0]+worstaudio/wv*+wa/w",
    "medium": "bestvideo[height<=720][vcodec^=avc1]+bestaudio/best[height<=720][vcodec^=avc1]/1/2/3/bv*[height<=720]+ba/b",
    "highest": "bestvideo[vcodec^=avc1]+bestaudio/best[vcodec^=avc1]/bv*+ba/b",
}


def _find_downloaded_file(job_id: str, expected_file: str) -> str | None:
    if os.path.exists(expected_file):
        return expected_file
    prefix = f"{job_id}."
    for entry in os.listdir(TEMP_DIR):
        if entry.startswith(prefix) and not entry.endswith((".part", ".ytdl")):
            candidate = os.path.join(TEMP_DIR, entry)
            if os.path.isfile(candidate):
                return candidate
    return None


def _download_video_sync(job_id: str, url: str, quality: str = "highest") -> str:
    output_template = os.path.join(TEMP_DIR, f"{job_id}.%(ext)s")
    expected_file = os.path.join(TEMP_DIR, f"{job_id}.mp4")

    format_selector = QUALITY_FORMAT_SELECTORS.get(quality, QUALITY_FORMAT_SELECTORS["highest"])

    ydl_opts = {
        'format': format_selector,
        'merge_output_format': 'mp4',
        'outtmpl': output_template,
        'quiet': True,
        'no_warnings': True,
    }
    
    temp_cookies = None
    if COOKIES_FILE and os.path.exists(COOKIES_FILE):
        # yt-dlp tries to update the cookies file. If it's a read-only secret mount, it throws an error.
        # Copy to a temporary writable location.
        temp_cookies = os.path.join(TEMP_DIR, f"cookies_{job_id}.txt")
        shutil.copy(COOKIES_FILE, temp_cookies)
        ydl_opts['cookiefile'] = temp_cookies
        
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    except yt_dlp.utils.DownloadError as e:
        error_msg = str(e)
        print(f"[yt-dlp error] {error_msg}")
        if "empty media response" in error_msg or "Private video" in error_msg or "not granting access" in error_msg or "Login required" in error_msg:
            friendly_msg = "This reel is private, deleted, or requires a logged-in account to view."
        else:
            # Show a portion of the error so the user can debug IP blocks or other issues
            friendly_msg = f"Failed to download the reel. Details: {error_msg}"
        raise JobProcessingError(f"Download failed: {friendly_msg}")
    except Exception as e:
        print(f"[yt-dlp unexpected error] {str(e)}")
        raise JobProcessingError(f"Download failed with unexpected error: {str(e)}")
    finally:
        if temp_cookies and os.path.exists(temp_cookies):
            try:
                os.remove(temp_cookies)
            except OSError:
                pass
        gc.collect()

    downloaded = _find_downloaded_file(job_id, expected_file)
    if not downloaded:
        raise JobProcessingError(f"Download succeeded but file not found at {expected_file}")

    return downloaded

async def download_video(job_id: str, url: str, quality: str = "highest") -> str:
    """
    Downloads the video using yt-dlp to the TEMP_DIR.
    Returns the absolute path to the downloaded .mp4 file.
    """
    return await asyncio.to_thread(_download_video_sync, job_id, url, quality)
