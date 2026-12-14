import os
import gc
import json
import base64
import shutil
import asyncio
import urllib.parse
import yt_dlp
from core.config import TEMP_DIR, COOKIES_FILE
from core.exceptions import JobProcessingError

FALLBACK_SELECTORS = {
    "lowest": "worstvideo[height>0][vcodec^=avc1]+worstaudio/worst[height>0][vcodec^=avc1]/worstvideo[height>0]+worstaudio/wv*+wa/w",
    "medium": "bestvideo[height<=720][vcodec^=avc1]+bestaudio/best[height<=720][vcodec^=avc1]/bv*[height<=720]+ba/b",
    "highest": "bestvideo[vcodec^=avc1]+bestaudio/best[vcodec^=avc1]/bv*+ba/b",
}

_NON_H264_TAGS = ("vp9", "vp09", "av01", "av1", "hevc", "hev1", "hvc1")


def _extract_vencode_tag(fmt: dict) -> str:
    url = fmt.get("url") or ""
    if "efg=" not in url:
        return ""
    try:
        efg = urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get("efg", [""])[0]
        if not efg:
            return ""
        padded = efg + "=" * (-len(efg) % 4)
        return (json.loads(base64.b64decode(padded)).get("vencode_tag") or "").lower()
    except Exception:
        return ""


def _is_video_stream(fmt: dict) -> bool:
    return (fmt.get("vcodec") or "").lower() != "none"


def _is_h264_format(fmt: dict) -> bool:
    if not _is_video_stream(fmt):
        return False
    vc = (fmt.get("vcodec") or "").lower()
    if vc.startswith(("avc1", "h264")):
        return True
    if vc.startswith(_NON_H264_TAGS):
        return False
    tag = _extract_vencode_tag(fmt)
    if any(bad in tag for bad in _NON_H264_TAGS):
        return False
    if any(good in tag for good in ("baseline", "avc1", "h264")):
        return True
    fid = str(fmt.get("format_id") or "")
    return not fid.startswith("dash-") and fmt.get("ext") == "mp4"


def _short_side(fmt: dict) -> int:
    w, h = fmt.get("width") or 0, fmt.get("height") or 0
    if w > 0 and h > 0:
        return min(w, h)
    return 0


def _with_audio(fmt: dict) -> str:
    fid = str(fmt["format_id"])
    ac = (fmt.get("acodec") or "").lower()
    if ac == "none" or fid.startswith("dash-"):
        return f"{fid}+bestaudio[acodec^=mp4a]/{fid}+bestaudio/{fid}"
    return fid


def _pick_format_selector(formats: list[dict], quality: str) -> str:
    videos = [f for f in formats if _is_video_stream(f) and f.get("format_id")]
    if not videos:
        return FALLBACK_SELECTORS.get(quality, FALLBACK_SELECTORS["highest"])

    if quality == "medium":
        # Prefer native <=720p H.264 (including Instagram progressive video_versions where width/height may be None)
        h264_720 = [f for f in videos if _is_h264_format(f) and _short_side(f) <= 720]
        if h264_720:
            best = max(h264_720, key=lambda f: (_short_side(f) or 720, 1 if f.get("width") else 0, f.get("tbr") or 0))
            return _with_audio(best)
        cand_720 = [f for f in videos if _short_side(f) <= 720]
        if cand_720:
            best = max(cand_720, key=lambda f: (_short_side(f) or 720, f.get("tbr") or 0))
            return _with_audio(best)

    elif quality == "lowest":
        known = [f for f in videos if _short_side(f) > 0]
        pool = known or videos
        min_side = min(_short_side(f) for f in pool)
        at_min = [f for f in pool if _short_side(f) == min_side]
        h264_min = [f for f in at_min if _is_h264_format(f)]
        pick_pool = h264_min or at_min
        best = min(pick_pool, key=lambda f: f.get("tbr") or float("inf"))
        return _with_audio(best)

    else:  # highest
        max_side = max(_short_side(f) for f in videos)
        if max_side > 0:
            at_max = [f for f in videos if _short_side(f) == max_side]
            h264_max = [f for f in at_max if _is_h264_format(f)]
            if h264_max:
                best = max(h264_max, key=lambda f: f.get("tbr") or 0)
                return _with_audio(best)
            best = max(at_max, key=lambda f: f.get("tbr") or 0)
            return _with_audio(best)
        h264_all = [f for f in videos if _is_h264_format(f)]
        if h264_all:
            return _with_audio(h264_all[0])

    return FALLBACK_SELECTORS.get(quality, FALLBACK_SELECTORS["highest"])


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

    ydl_opts = {
        'format': FALLBACK_SELECTORS.get(quality, FALLBACK_SELECTORS["highest"]),
        'merge_output_format': 'mp4',
        'outtmpl': output_template,
        'playlist_items': '1',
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
            info = ydl.extract_info(url, download=False)
            target = info["entries"][0] if info and info.get("entries") else info
            formats = (target or {}).get("formats") or []
            if formats:
                chosen = _pick_format_selector(formats, quality)
                ydl.params['format'] = chosen
                ydl.format_selector = ydl.build_format_selector(chosen)
                # Clear pre-selected format fields so process_ie_result re-selects using chosen selector
                if isinstance(target, dict):
                    for k in ('requested_formats', 'requested_downloads', 'format_id', 'format'):
                        target.pop(k, None)
            ydl.process_ie_result(info, download=True)
    except yt_dlp.utils.DownloadError as e:
        error_msg = str(e)
        print(f"[yt-dlp error] {error_msg}")
        if "empty media response" in error_msg or "Private video" in error_msg or "not granting access" in error_msg or "Login required" in error_msg:
            friendly_msg = "This reel is private, deleted, or requires a logged-in account to view."
        else:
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
