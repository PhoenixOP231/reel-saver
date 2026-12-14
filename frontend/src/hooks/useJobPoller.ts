import { useState, useEffect, useCallback } from "react";
import { ApiError, getJobStatus, JobResponse } from "../utils/api";

const MAX_TRANSIENT_POLL_ERRORS = 4;

export function useJobPoller() {
  const [job, setJob] = useState<JobResponse | null>(null);
  const [pollingJobId, setPollingJobId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const stopPolling = useCallback(() => {
    setPollingJobId(null);
  }, []);

  const startPolling = useCallback((jobId: string) => {
    setError(null);
    setPollingJobId(jobId);
  }, []);

  useEffect(() => {
    if (!pollingJobId) return;

    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | null = null;
    let failureCount = 0;

    const runPoll = async () => {
      try {
        const currentJob = await getJobStatus(pollingJobId);
        if (cancelled) return;

        failureCount = 0;
        setJob(currentJob);

        if (currentJob.status === "done" || currentJob.status === "failed") {
          setPollingJobId(null);
          if (currentJob.status === "failed") {
            setError(currentJob.error_message || "Job failed");
          }
          return;
        }

        timer = setTimeout(runPoll, 2000);
      } catch (err) {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 404) {
          setPollingJobId(null);
          setError("Processing session expired on server (server restarted). Please try again or choose Balanced Quality (720p).");
          return;
        }
        failureCount += 1;
        if (failureCount <= MAX_TRANSIENT_POLL_ERRORS) {
          timer = setTimeout(runPoll, 3000);
          return;
        }
        setPollingJobId(null);
        setError(err instanceof Error ? err.message : "Failed to poll job status");
      }
    };

    void runPoll();

    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [pollingJobId]);

  return {
    job,
    isPolling: pollingJobId !== null,
    error,
    startPolling,
    stopPolling,
    setJob,
    setError,
  };
}
