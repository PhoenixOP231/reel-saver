import os
import time
import uuid
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, BackgroundTasks, HTTPException, Depends, Security
from fastapi.security.api_key import APIKeyHeader
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from models.job import jobs_db, InternalJobInfo, CreateJobRequest, JobStatusResponse
from services.pipeline import process_job_pipeline
from utils.file_manager import cleanup_old_files
from core.config import API_KEY, FRONTEND_URL

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=True)

async def verify_api_key(api_key_header: str = Security(api_key_header)):
    if api_key_header != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API Key")
    return api_key_header

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start the background cleanup task
    cleanup_task = asyncio.create_task(cleanup_old_files())
    yield
    # Cancel the task on shutdown
    cleanup_task.cancel()

app = FastAPI(lifespan=lifespan)

# Allow CORS for the frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/jobs", response_model=JobStatusResponse, status_code=202, dependencies=[Depends(verify_api_key)])
async def create_job(request: CreateJobRequest, background_tasks: BackgroundTasks):
    job_id = str(uuid.uuid4())
    
    # Store initial job state
    jobs_db[job_id] = InternalJobInfo(
        job_id=job_id,
        status="queued",
        url=request.url,
        quality=request.quality,
        created_at=time.time(),
    )
    
    # Kick off background pipeline
    background_tasks.add_task(process_job_pipeline, job_id, request.url)
    
    return JobStatusResponse(
        job_id=job_id,
        status="queued",
        url=request.url
    )

@app.get("/jobs/{job_id}", response_model=JobStatusResponse, dependencies=[Depends(verify_api_key)])
async def get_job_status(job_id: str):
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail="Job not found")
        
    job = jobs_db[job_id]
    response = JobStatusResponse(
        job_id=job.job_id,
        status=job.status,
        url=job.url,
        error_message=job.error_message,
        conversion_mode=job.conversion_mode,
        progress=job.progress,
    )
    
    if job.status == "done" and job.download_token:
        # Include the token in the returned URL. 
        # The frontend will navigate here directly.
        response.download_url = f"/jobs/{job_id}/download?token={job.download_token}"
        
    return response

@app.api_route("/jobs/{job_id}/download", methods=["GET", "HEAD"])
async def download_job_file(job_id: str, token: str = None):
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail="Job not found")
        
    job = jobs_db[job_id]
    if job.status != "done" or not job.file_path:
        raise HTTPException(status_code=400, detail="File is not ready for download")
        
    if not token or token != job.download_token:
        raise HTTPException(status_code=401, detail="Invalid or missing download token")

    if not os.path.exists(job.file_path):
        raise HTTPException(status_code=410, detail="Download expired; please process the reel again.")
        
    return FileResponse(
        path=job.file_path,
        media_type="video/mp4",
        filename=f"reel_{job_id}.mp4"
    )
