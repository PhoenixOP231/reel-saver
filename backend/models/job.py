import re
from typing import Optional, Literal
from pydantic import BaseModel, field_validator

# Global in-memory job store (Requires --workers 1 in Uvicorn)
jobs_db = {}

# Status Literal for strict typing
JobStatus = Literal["queued", "downloading", "checking", "transcoding", "done", "failed"]
QualityTier = Literal["highest", "medium", "lowest"]
ConversionMode = Literal["native", "remuxed", "transcoded"]

_INSTAGRAM_URL_RE = re.compile(
    r"^https?://(?:www\.)?instagram\.com(?:/(?!share/)[^/?#]+)?/(?:p|tv|reels?(?!/audio/))/[^/?#&]+"
)

class CreateJobRequest(BaseModel):
    url: str
    quality: QualityTier = "highest"

    @field_validator('url')
    @classmethod
    def check_instagram_url(cls, v: str) -> str:
        v = v.strip()
        if not _INSTAGRAM_URL_RE.match(v):
            raise ValueError("URL must be a valid Instagram reel link (e.g., https://www.instagram.com/reel/...)")
        return v

class JobStatusResponse(BaseModel):
    job_id: str
    status: JobStatus
    url: str
    error_message: Optional[str] = None
    download_url: Optional[str] = None
    conversion_mode: Optional[ConversionMode] = None
    progress: Optional[int] = None

class InternalJobInfo(BaseModel):
    """Internal model for storing job data in jobs_db"""
    job_id: str
    status: JobStatus
    url: str
    quality: QualityTier = "highest"
    conversion_mode: Optional[ConversionMode] = None
    progress: Optional[int] = None
    created_at: float = 0.0
    file_path: Optional[str] = None
    error_message: Optional[str] = None
    download_token: Optional[str] = None
