import re
from typing import Optional, Literal
from pydantic import BaseModel, field_validator

# Global in-memory job store (Requires --workers 1 in Uvicorn)
jobs_db = {}

# Status Literal for strict typing
JobStatus = Literal["queued", "downloading", "checking", "transcoding", "done", "failed"]

class CreateJobRequest(BaseModel):
    url: str
    quality: Literal["highest", "lowest"] = "highest"

    @field_validator('url')
    @classmethod
    def check_instagram_url(cls, v: str) -> str:
        # Accept URLs starting with https://instagram.com/reel(s)/ or https://www.instagram.com/reel(s)/
        if not re.match(r"^https:\/\/(www\.)?instagram\.com\/(reel|reels)\/.*", v):
            raise ValueError("URL must be a valid Instagram reel link (e.g., https://www.instagram.com/reel/...)")
        return v

class JobStatusResponse(BaseModel):
    job_id: str
    status: JobStatus
    url: str
    error_message: Optional[str] = None
    download_url: Optional[str] = None

class InternalJobInfo(BaseModel):
    """Internal model for storing job data in jobs_db"""
    job_id: str
    status: JobStatus
    url: str
    quality: Literal["highest", "lowest"] = "highest"
    file_path: Optional[str] = None
    error_message: Optional[str] = None
    download_token: Optional[str] = None
