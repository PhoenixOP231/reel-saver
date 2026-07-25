import { useState, useEffect, useCallback, useRef } from "react";
import { getJobStatus, JobResponse } from "../utils/api";

export function useJobPoller() {
  const [job, setJob] = useState<JobResponse | null>(null);
  const [isPolling, setIsPolling] = useState(false);
  const [error, setError] = useState<string | null>(null);
  
  // Use a ref to keep track of the polling timer
  const pollTimerRef = useRef<NodeJS.Timeout | null>(null);

  const stopPolling = useCallback(() => {
    setIsPolling(false);
    if (pollTimerRef.current) {
      clearTimeout(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  }, []);

  const poll = useCallback(async (jobId: string) => {
    try {
      const currentJob = await getJobStatus(jobId);
      setJob(currentJob);

      if (currentJob.status === "done" || currentJob.status === "failed") {
        stopPolling();
        if (currentJob.status === "failed") {
          setError(currentJob.error_message || "Job failed");
        }
      } else {
        // Continue polling every 2 seconds
        pollTimerRef.current = setTimeout(() => poll(jobId), 2000);
      }
    } catch (err) {
      stopPolling();
      setError(err instanceof Error ? err.message : "Failed to poll job status");
    }
  }, [stopPolling]);

  const startPolling = useCallback((jobId: string) => {
    setError(null);
    setIsPolling(true);
    poll(jobId);
  }, [poll]);

  // Cleanup on unmount
  useEffect(() => {
    return stopPolling;
  }, [stopPolling]);

  return { job, isPolling, error, startPolling, stopPolling, setJob, setError };
}
