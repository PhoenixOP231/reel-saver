import { NextRequest, NextResponse } from 'next/server';

export const maxDuration = 60;

const BACKEND_URL = (process.env.BACKEND_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '');
const API_KEY = process.env.API_KEY || '';

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ jobId: string }> }
) {
  try {
    const { jobId } = await context.params;
    const res = await fetch(`${BACKEND_URL}/jobs/${jobId}`, {
      method: 'GET',
      headers: {
        'X-API-Key': API_KEY,
      },
    });

    const data = await res.json().catch(() => null);

    // If the backend returns a download URL, we want to construct the full direct Render URL
    // Since the backend returns a relative path (e.g. /jobs/{id}/download?token=...),
    // we prefix it with the actual BACKEND_URL so the frontend navigates directly to Render.
    if (res.ok && data && data.download_url) {
      if (!data.download_url.startsWith('http')) {
        data.download_url = `${BACKEND_URL}${data.download_url}`;
      }
    }

    return NextResponse.json(data, { status: res.status });
  } catch {
    return NextResponse.json({ detail: 'Internal Server Error (Proxy)' }, { status: 500 });
  }
}
