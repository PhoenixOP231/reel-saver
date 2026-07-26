// Points to the local Next.js API routes which proxy to the backend
export const API_BASE_URL = "/api";

export type JobStatus = "queued" | "downloading" | "checking" | "transcoding" | "done" | "failed";

export interface JobResponse {
  job_id: string;
  status: JobStatus;
  url: string;
  error_message?: string;
  download_url?: string;
}

export async function submitJob(url: string, quality: "highest" | "lowest" = "highest"): Promise<JobResponse> {
  const res = await fetch(`${API_BASE_URL}/jobs`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ url, quality }),
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => null);
    throw new Error(errorData?.detail || "Failed to submit job");
  }

  return res.json();
}

export async function getJobStatus(jobId: string): Promise<JobResponse> {
  const res = await fetch(`${API_BASE_URL}/jobs/${jobId}`);
  
  if (!res.ok) {
    const errorData = await res.json().catch(() => null);
    throw new Error(errorData?.detail || `Failed to fetch job status (HTTP ${res.status}: ${res.statusText})`);
  }

  return res.json();
}

export function getDownloadUrl(downloadUrlPath: string): string {
  // The proxy route /api/jobs/[id] now injects the full absolute backend URL 
  // (e.g. https://backend-url/jobs/{id}/download?token=...) for the download.
  return downloadUrlPath;
}
