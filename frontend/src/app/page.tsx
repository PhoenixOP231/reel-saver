"use client";

import { useState } from "react";
import styles from "./page.module.css";
import { submitJob } from "../utils/api";
import { useJobPoller } from "../hooks/useJobPoller";
import PipelineStatus from "../components/PipelineStatus";

export default function Home() {
  const [url, setUrl] = useState("");
  const [quality, setQuality] = useState<"highest" | "lowest">("highest");
  const [submitError, setSubmitError] = useState<string | null>(null);
  
  const { job, isPolling, error: pollError, startPolling, setJob, setError } = useJobPoller();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitError(null);
    setError(null);
    setJob(null);

    if (!url) {
      setSubmitError("Please enter an Instagram Reel URL.");
      return;
    }

    try {
      const newJob = await submitJob(url, quality);
      setJob(newJob);
      startPolling(newJob.job_id);
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Failed to submit request.");
    }
  };

  return (
    <main className={styles.main}>
      <div className={styles.hero}>
        <h1 className={styles.title}>Reel Saver</h1>
        <p className={styles.subtitle}>
          Download high-quality Instagram Reels, transcoded perfectly for iOS.
        </p>
      </div>

      <div className={styles.formContainer}>
        <form className={styles.form} onSubmit={handleSubmit}>
          <div className={styles.inputGroup}>
            <label htmlFor="url" className={styles.label}>Instagram Reel URL</label>
            <input
              id="url"
              type="url"
              className={styles.input}
              placeholder="https://www.instagram.com/reel/..."
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              disabled={isPolling}
              required
            />
          </div>

          <div className={styles.inputGroup}>
            <label htmlFor="quality" className={styles.label}>Video Quality</label>
            <select
              id="quality"
              className={styles.select}
              value={quality}
              onChange={(e) => setQuality(e.target.value as "highest" | "lowest")}
              disabled={isPolling}
            >
              <option value="highest">Highest Quality (Native)</option>
              <option value="lowest">Lowest Quality (Save Data)</option>
            </select>
          </div>
          
          <button 
            type="submit" 
            className={styles.button}
            disabled={isPolling}
          >
            {isPolling ? "Processing..." : "Download Reel"}
          </button>

          {submitError && <div className={styles.error}>{submitError}</div>}
          {pollError && <div className={styles.error}>{pollError}</div>}
        </form>
      </div>

      <PipelineStatus job={job} />
    </main>
  );
}
