import os
import asyncio
from core.config import TEMP_DIR, COOKIES_FILE
from core.exceptions import JobProcessingError

async def download_video(job_id: str, url: str) -> str:
    """
    Downloads the video using yt-dlp to the TEMP_DIR.
    Returns the absolute path to the downloaded .mp4 file.
    """
    # Define output template format for yt-dlp
    output_template = os.path.join(TEMP_DIR, f"{job_id}.%(ext)s")
    
    # Construct the yt-dlp command
    cmd = [
        "python", "-m", "yt_dlp",
        "-f", "bv*+ba/b",
        "--merge-output-format", "mp4",
        "-o", output_template,
        url
    ]
    
    if COOKIES_FILE and os.path.exists(COOKIES_FILE):
        cmd.extend(["--cookies", COOKIES_FILE])
        
    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    
    stdout, stderr = await process.communicate()
    
    if process.returncode != 0:
        error_msg = stderr.decode('utf-8').strip()
        # Parse common yt-dlp errors for a friendly message
        if "empty media response" in error_msg or "Private video" in error_msg or "not granting access" in error_msg:
            friendly_msg = "This reel is private, deleted, or requires a logged-in account to view."
        else:
            friendly_msg = "Failed to download the reel. It may be unavailable or deleted."
        raise JobProcessingError(f"Download failed: {friendly_msg}")
        
    # The file should be saved as {job_id}.mp4 because of --merge-output-format mp4
    expected_file = os.path.join(TEMP_DIR, f"{job_id}.mp4")
    if not os.path.exists(expected_file):
        raise JobProcessingError(f"Download succeeded but file not found at {expected_file}")
        
    return expected_file
