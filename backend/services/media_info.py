import asyncio
from core.exceptions import JobProcessingError

async def is_h264_codec(file_path: str) -> bool:
    """
    Runs ffprobe to check the video codec of the given file.
    Returns True if the video codec is h264, False otherwise.
    """
    cmd = [
        "ffprobe",
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=codec_name",
        "-of", "default=noprint_wrappers=1:nokey=1",
        file_path
    ]
    
    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    
    stdout, stderr = await process.communicate()
    
    if process.returncode != 0:
        error_msg = stderr.decode('utf-8').strip()
        raise JobProcessingError(f"ffprobe failed: {error_msg}")
        
    codec_name = stdout.decode('utf-8').strip().lower()
    return codec_name == "h264"
