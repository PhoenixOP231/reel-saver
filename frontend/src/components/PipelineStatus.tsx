import React from 'react';
import styles from './PipelineStatus.module.css';
import { JobResponse, getDownloadUrl } from '../utils/api';

interface PipelineStatusProps {
  job: JobResponse | null;
}

const PIPELINE_STEPS = [
  { id: 'queued', label: 'Queued' },
  { id: 'downloading', label: 'Downloading Reel' },
  { id: 'checking', label: 'Checking Codec' },
  { id: 'transcoding', label: 'Transcoding (iOS Compatible)' },
  { id: 'done', label: 'Ready' }
];

export default function PipelineStatus({ job }: PipelineStatusProps) {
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

  // Find the index of the current status
  const currentIndex = PIPELINE_STEPS.findIndex(s => s.id === job.status);

  return (
    <div className={styles.container}>
      <h3 className={styles.title}>Processing Status</h3>
      
      <div className={styles.steps}>
        {PIPELINE_STEPS.map((step, index) => {
          const isCompleted = currentIndex > index || job.status === 'done';
          const isActive = currentIndex === index && job.status !== 'done';
          
          let stateClass = styles.pending;
          if (isActive) stateClass = styles.active;
          if (isCompleted) stateClass = styles.completed;

          return (
            <div key={step.id} className={`${styles.step} ${stateClass}`}>
              <div className={`${styles.icon} ${stateClass}`}>
                {isCompleted ? '✓' : isActive ? '...' : ''}
              </div>
              <span className={styles.label}>{step.label}</span>
            </div>
          );
        })}
      </div>

      {job.status === 'done' && job.download_url && (
        <a 
          href={getDownloadUrl(job.download_url)} 
          className={styles.downloadButton}
          download
        >
          Download Reel
        </a>
      )}
    </div>
  );
}
