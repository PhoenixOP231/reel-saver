import os
import gc
import asyncio
from core.config import TEMP_DIR
from core.exceptions import JobProcessingError

# Serialize ffmpeg jobs to keep peak memory well within Render's 512MB container limit.
_transcode_semaphore = asyncio.Semaphore(1)


async def transcode_for_ios(
    job_id: str,
    input_file: str,
    *,
    video_ios_ok: bool,
    audio_ios_ok: bool,
) -> str:
    """
    Converts or remuxes the input video to iPhone-compatible MP4 (H.264 yuv420p + AAC + faststart)
    using bounded single-thread memory settings safe for 512MB containers.
    """
    output_file = os.path.join(TEMP_DIR, f"{job_id}_ios.mp4")

    if video_ios_ok:
        cmd = ["ffmpeg", "-y", "-i", input_file, "-c:v", "copy"]
    else:
        cmd = [
            "ffmpeg",
            "-y",
            "-threads", "1",  # Cap decoder frame-pool memory before -i
            "-i", input_file,
            "-threads", "1",
            "-filter_threads", "1",
            "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
            "-c:v", "libx264",
            "-profile:v", "high",
            "-level", "4.2",
            "-pix_fmt", "yuv420p",
            "-preset", "superfast",
            "-x264-params", "rc-lookahead=0:sync-lookahead=0:ref=1:bframes=0",
            "-crf", "23",
        ]

    cmd.extend(["-c:a", "copy"] if audio_ios_ok else ["-c:a", "aac", "-b:a", "128k"])
    cmd.extend(["-movflags", "+faststart", "-max_muxing_queue_size", "1024", output_file])

    async with _transcode_semaphore:
        gc.collect()
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await process.communicate()

        if process.returncode != 0 or not os.path.exists(output_file) or os.path.getsize(output_file) == 0:
            if os.path.exists(output_file):
                try:
                    os.remove(output_file)
                except OSError:
                    pass
            error_msg = stderr.decode("utf-8", errors="replace").strip()
            tail = error_msg[-500:] if error_msg else "Unknown ffmpeg error"
            raise JobProcessingError(f"iPhone conversion failed: {tail}")

    try:
        os.remove(input_file)
    except OSError:
        pass

    return output_file
