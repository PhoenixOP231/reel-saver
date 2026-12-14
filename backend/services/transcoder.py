import os
import gc
import time
import asyncio
from typing import Callable, Optional
from core.config import TEMP_DIR
from core.exceptions import JobProcessingError

# Serialize ffmpeg jobs to keep peak memory well within Render's 512MB container limit.
_transcode_semaphore = asyncio.Semaphore(1)

STALL_TIMEOUT_SECONDS = 120
TOTAL_TIMEOUT_SECONDS = 480

FFMPEG_PRESET = os.getenv("FFMPEG_PRESET", "ultrafast")
FFMPEG_CRF = os.getenv("FFMPEG_CRF", "21")
FFMPEG_THREADS = os.getenv("FFMPEG_THREADS", "1")
FFMPEG_LOW_MEMORY = os.getenv("FFMPEG_LOW_MEMORY", "true").lower() == "true"


def _build_vf(width: int, height: int) -> str:
    if min(width, height) > 1080:
        return "scale=1080:-2" if width <= height else "scale=-2:1080"
    return "scale=trunc(iw/2)*2:trunc(ih/2)*2"


async def _kill_process(process: asyncio.subprocess.Process):
    if process.returncode is None:
        try:
            process.kill()
        except ProcessLookupError:
            pass
        await process.wait()


async def transcode_for_ios(
    job_id: str,
    input_file: str,
    *,
    video_ios_ok: bool,
    audio_ios_ok: bool,
    width: int = 0,
    height: int = 0,
    fps: float = 0.0,
    duration: float = 0.0,
    on_progress: Optional[Callable[[int], None]] = None,
) -> str:
    """
    Converts or remuxes the input video to iPhone-compatible MP4 (H.264 yuv420p + AAC + faststart)
    with bounded memory, live progress reporting, and stall/total timeouts.
    """
    output_file = os.path.join(TEMP_DIR, f"{job_id}_ios.mp4")

    if video_ios_ok:
        cmd = ["ffmpeg", "-nostdin", "-y", "-i", input_file, "-c:v", "copy"]
    else:
        cmd = [
            "ffmpeg",
            "-nostdin",
            "-y",
            "-threads", FFMPEG_THREADS,
            "-i", input_file,
            "-threads", FFMPEG_THREADS,
            "-filter_threads", FFMPEG_THREADS,
            "-vf", _build_vf(width, height),
            "-c:v", "libx264",
            "-profile:v", "main",
            "-level", "4.2",
            "-pix_fmt", "yuv420p",
            "-preset", FFMPEG_PRESET,
        ]
        if FFMPEG_LOW_MEMORY:
            cmd.extend(["-x264-params", "rc-lookahead=0:sync-lookahead=0:ref=1:bframes=0"])
        cmd.extend(["-crf", FFMPEG_CRF])

    cmd.extend(["-c:a", "copy"] if audio_ios_ok else ["-c:a", "aac", "-b:a", "128k"])
    cmd.extend([
        "-movflags", "+faststart",
        "-max_muxing_queue_size", "1024",
        "-progress", "pipe:1",
        "-loglevel", "error",
        output_file,
    ])

    err_log = os.path.join(TEMP_DIR, f"{job_id}_ffmpeg.log")

    async with _transcode_semaphore:
        gc.collect()
        if on_progress:
            on_progress(0)

        with open(err_log, "wb") as err_fh:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=err_fh,
            )

            started_at = time.monotonic()
            last_pct = 0

            try:
                while True:
                    remaining = TOTAL_TIMEOUT_SECONDS - (time.monotonic() - started_at)
                    if remaining <= 0:
                        await _kill_process(process)
                        raise JobProcessingError(
                            "iPhone conversion timed out on server CPU limit. Try Balanced Quality (720p) for instant native MP4."
                        )

                    try:
                        raw_line = await asyncio.wait_for(
                            process.stdout.readline(),
                            timeout=min(STALL_TIMEOUT_SECONDS, remaining),
                        )
                    except asyncio.TimeoutError:
                        await _kill_process(process)
                        raise JobProcessingError(
                            "iPhone conversion stalled on server CPU limit. Try Balanced Quality (720p) for faster download."
                        )

                    if not raw_line:
                        break

                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if line.startswith("out_time_us=") and duration > 0 and on_progress:
                        try:
                            out_sec = int(line.split("=", 1)[1]) / 1_000_000.0
                            pct = min(99, max(0, int((out_sec / duration) * 100)))
                            if pct > last_pct:
                                last_pct = pct
                                on_progress(pct)
                        except ValueError:
                            pass

                await asyncio.wait_for(process.wait(), timeout=30)
            except JobProcessingError:
                if os.path.exists(output_file):
                    try:
                        os.remove(output_file)
                    except OSError:
                        pass
                if os.path.exists(err_log):
                    try:
                        os.remove(err_log)
                    except OSError:
                        pass
                raise
            except Exception as exc:
                await _kill_process(process)
                if os.path.exists(output_file):
                    try:
                        os.remove(output_file)
                    except OSError:
                        pass
                if os.path.exists(err_log):
                    try:
                        os.remove(err_log)
                    except OSError:
                        pass
                raise JobProcessingError(f"iPhone conversion error: {exc}") from exc

        err_tail = ""
        if os.path.exists(err_log):
            try:
                with open(err_log, "rb") as ef:
                    err_tail = ef.read().decode("utf-8", errors="replace").strip()[-500:]
            except OSError:
                pass
            try:
                os.remove(err_log)
            except OSError:
                pass

        if process.returncode != 0 or not os.path.exists(output_file) or os.path.getsize(output_file) == 0:
            if os.path.exists(output_file):
                try:
                    os.remove(output_file)
                except OSError:
                    pass
            tail = err_tail or "Unknown ffmpeg error"
            raise JobProcessingError(f"iPhone conversion failed: {tail}")

        if on_progress:
            on_progress(100)

    try:
        os.remove(input_file)
    except OSError:
        pass

    return output_file
