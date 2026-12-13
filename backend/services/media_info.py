import json
import struct
import asyncio
from core.exceptions import JobProcessingError

IOS_AUDIO_CODECS = {"aac", "mp3", "alac"}
UNSUPPORTED_H264_PROFILES = ("10", "4:2:2", "4:4:4")


def _has_faststart(file_path: str) -> bool:
    """Checks whether the MP4 'moov' atom precedes 'mdat' for iOS progressive playback."""
    try:
        with open(file_path, "rb") as f:
            while True:
                header = f.read(8)
                if len(header) < 8:
                    return False
                size, box_type = struct.unpack(">I4s", header)
                if box_type == b"moov":
                    return True
                if box_type == b"mdat":
                    return False
                if size == 1:
                    ext = f.read(8)
                    if len(ext) < 8:
                        return False
                    size = struct.unpack(">Q", ext)[0]
                    skip = size - 16
                elif size == 0:
                    return False
                else:
                    skip = size - 8
                if skip < 0:
                    return False
                f.seek(skip, 1)
    except OSError:
        return False


async def inspect_media_compatibility(file_path: str) -> dict:
    """
    Inspects video/audio codecs and container layout via ffprobe.
    Returns compatibility flags required for native iPhone playback and Photos saving.
    """
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "stream=codec_type,codec_name,profile,pix_fmt,codec_tag_string",
        "-of", "json",
        file_path,
    ]

    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await process.communicate()

    if process.returncode != 0:
        error_msg = stderr.decode("utf-8", errors="replace").strip()
        raise JobProcessingError(f"ffprobe failed: {error_msg}")

    try:
        streams = json.loads(stdout.decode("utf-8")).get("streams", [])
    except json.JSONDecodeError as exc:
        raise JobProcessingError(f"Invalid ffprobe output: {exc}") from exc

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    if not video_stream:
        raise JobProcessingError("Downloaded file contains no video stream.")

    v_codec = (video_stream.get("codec_name") or "").lower()
    v_profile = video_stream.get("profile") or ""
    v_pix_fmt = (video_stream.get("pix_fmt") or "").lower()
    v_tag = (video_stream.get("codec_tag_string") or "").lower()

    video_ios_ok = (
        v_codec == "h264"
        and v_pix_fmt == "yuv420p"
        and v_tag == "avc1"
        and not any(bad in v_profile for bad in UNSUPPORTED_H264_PROFILES)
    )

    a_codec = (audio_stream.get("codec_name") or "").lower() if audio_stream else None
    audio_ios_ok = a_codec is None or a_codec in IOS_AUDIO_CODECS

    container_ok = file_path.lower().endswith(".mp4")
    faststart_ok = _has_faststart(file_path) if container_ok else False

    return {
        "video_ios_ok": video_ios_ok,
        "audio_ios_ok": audio_ios_ok,
        "container_ok": container_ok,
        "faststart_ok": faststart_ok,
        "video_codec": v_codec,
        "audio_codec": a_codec,
    }
