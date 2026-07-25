import os
import asyncio
from core.config import TEMP_DIR
from core.exceptions import JobProcessingError

async def transcode_to_h264(job_id: str, input_file: str) -> str:
    """
    Transcodes the input video to H.264 format using ffmpeg.
    Returns the path to the transcoded output file.
    """
    output_file = os.path.join(TEMP_DIR, f"{job_id}_ios.mp4")
    
    cmd = [
        "ffmpeg",
        "-y", # Overwrite output if exists
        "-i", input_file,
        "-c:v", "libx264",
        "-profile:v", "high",
        "-level", "4.1",
        "-pix_fmt", "yuv420p",
        "-preset", "fast",     # Faster encoding, lower memory footprint
        "-threads", "1",       # Crucial: limit to 1 thread to prevent OOM on 512MB instances
        "-crf", "18",
        "-c:a", "copy",
        output_file
    ]
    
    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    
    stdout, stderr = await process.communicate()
    
    if process.returncode != 0:
        error_msg = stderr.decode('utf-8').strip()
        raise JobProcessingError(f"Transcoding failed: {error_msg}")
        
    if not os.path.exists(output_file):
        raise JobProcessingError("Transcoding succeeded but output file not found.")
        
    # We can delete the original file to save space
    try:
        os.remove(input_file)
    except OSError:
        pass
        
    return output_file
