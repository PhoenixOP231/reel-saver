import React from 'react';
import styles from './PipelineStatus.module.css';
import { JobResponse, getDownloadUrl } from '../utils/api';

interface PipelineStatusProps {
  job: JobResponse | null;
  isPolling?: boolean;
  onCancel?: () => void;
}

const PIPELINE_STEPS = [
  { id: 'queued', label: 'Queued' },
  { id: 'downloading', label: 'Downloading Reel' },
  { id: 'checking', label: 'Checking iPhone Compatibility' },
  { id: 'transcoding', label: 'Converting for iPhone (H.264)' },
  { id: 'done', label: 'Ready for iPhone' }
] as const;

const CONVERSION_BADGE: Record<string, string> = {
  transcoded: 'Converted to iPhone H.264 + AAC MP4',
  remuxed: 'Optimized MP4 headers for iPhone (H.264 + AAC)',
  native: 'Native iPhone-compatible H.264 + AAC MP4',
};

function StepIcon({ isCompleted, isActive }: { isCompleted: boolean; isActive: boolean }) {
  if (isCompleted) {
    return (
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <polyline points="20 6 9 17 4 12" />
      </svg>
    );
  }
  if (isActive) {
    return (
      <svg className={styles.spinner} width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" aria-hidden="true">
        <path d="M21 12a9 9 0 1 1-6.219-8.56" />
      </svg>
    );
  }
  return null;
}

export default function PipelineStatus({ job, isPolling = false, onCancel }: PipelineStatusProps) {
  if (!job) return null;

  if (job.status === 'failed') {
    return (
      <div className={styles.container}>
        <div className={styles.error}>
          Failed: {job.error_message || 'An unknown error occurred.'}
        </div>
      </div>
    );
  }

  const currentIndex = PIPELINE_STEPS.findIndex(s => s.id === job.status);
  const pct = typeof job.progress === 'number' ? Math.min(100, Math.max(0, job.progress)) : null;

  return (
    <div className={styles.container}>
      <h3 className={styles.title}>Processing Status</h3>
      
      <div className={styles.steps}>
        {PIPELINE_STEPS.map((step, index) => {
          const isCompleted = currentIndex > index || job.status === 'done';
          const isActive = currentIndex === index && job.status !== 'done';

          let label: string = step.label;
          if (step.id === 'transcoding' && isActive && pct !== null) {
            label = `Converting for iPhone (H.264) — ${pct}%`;
          } else if (step.id === 'transcoding' && job.status === 'done') {
            if (job.conversion_mode === 'native') {
              label = 'Already iPhone-Ready (No Re-encode Needed)';
            } else if (job.conversion_mode === 'remuxed') {
              label = 'Optimized MP4 Container for iPhone';
            }
          }

          let stateClass = styles.pending;
          if (isActive) stateClass = styles.active;
          if (isCompleted) stateClass = styles.completed;

          return (
            <div key={step.id} className={`${styles.step} ${stateClass}`}>
              <div className={`${styles.icon} ${stateClass}`}>
                <StepIcon isCompleted={isCompleted} isActive={isActive} />
              </div>
              <div className={styles.stepBody}>
                <span className={styles.label}>{label}</span>
                {step.id === 'transcoding' && isActive && pct !== null && (
                  <div className={styles.progressTrack} aria-hidden="true">
                    <div className={styles.progressFill} style={{ width: `${pct}%` }} />
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {isPolling && onCancel && (
        <button type="button" className={styles.cancelButton} onClick={onCancel}>
          Cancel &amp; Switch Quality
        </button>
      )}

      {job.status === 'done' && job.download_url && (
        <div className={styles.downloadSection}>
          {job.conversion_mode && CONVERSION_BADGE[job.conversion_mode] && (
            <p className={styles.codecNote}>{CONVERSION_BADGE[job.conversion_mode]}</p>
          )}
          <a 
            href={getDownloadUrl(job.download_url)} 
            className={styles.downloadButton}
            download
          >
            Download iPhone MP4
          </a>
          <p className={styles.iosTip}>
            On iPhone Safari: tap Download, open Safari Downloads, then tap Share &rarr; Save Video to save to Photos.
          </p>
        </div>
      )}
    </div>
  );
}
