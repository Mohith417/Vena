/** Typed client for the Vena restoration API. */

const RAW_BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "";
export const API_URL = RAW_BASE.replace(/\/+$/, "");
export const API_CONFIGURED = API_URL.length > 0;

export type JobStatus = "queued" | "running" | "done" | "error";

export interface JobCreated {
  job_id: string;
  image_width: number;
  image_height: number;
  mask_source: "detected" | "manual";
}

export interface QualityScores {
  quality_before: number;
  quality_after: number;
  sharpness_before: number;
  sharpness_after: number;
  contrast_before: number;
  contrast_after: number;
  noise_before: number;
  noise_after: number;
}

export interface RestoreReport {
  damage_percent: number;
  damaged_pixels: number;
  restored_pixels: number;
  mean_confidence: number;
  low_confidence_percent: number;
  quality: QualityScores;
  inpaint_backend: string;
  detection_backend: string;
  device: string;
  elapsed_seconds: number;
  notes?: string[];
}

export interface Job {
  job_id: string;
  status: JobStatus;
  stage: string;
  progress: number;
  error: string | null;
  result: RestoreReport | null;
}

export type ResultKind =
  | "original"
  | "mask"
  | "overlay"
  | "restored"
  | "confidence"
  | "heatmap"
  | "difference";

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function hasApi(): boolean {
  return API_CONFIGURED;
}

export function resultImageUrl(jobId: string, kind: ResultKind): string {
  return `${API_URL}/api/jobs/${encodeURIComponent(jobId)}/images/${kind}`;
}

async function readErrorMessage(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json();
    if (body && typeof body === "object" && "detail" in body) {
      const detail = (body as { detail: unknown }).detail;
      if (typeof detail === "string" && detail.trim()) return detail;
    }
  } catch {
    /* not JSON */
  }
  if (response.status === 413) return "That file is too large. The limit is 10 MB.";
  if (response.status === 415) return "Unsupported file type. Use JPEG, PNG, WebP, BMP or TIFF.";
  if (response.status === 429) return "The free engine is rate limited. Wait a minute and try again.";
  if (response.status === 404) return "That restoration job expired. Upload the image again.";
  return `The engine returned an error (${response.status}).`;
}

async function parseJson<T>(response: Response): Promise<T> {
  if (!response.ok) throw new ApiError(await readErrorMessage(response), response.status);
  return (await response.json()) as T;
}

export interface Health {
  status: string;
  cuda: boolean;
  device: string;
  version: string;
}

export async function checkHealth(timeoutMs = 8000): Promise<Health | null> {
  if (!API_CONFIGURED) return null;
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${API_URL}/health`, { signal: controller.signal });
    if (!response.ok) return null;
    return (await response.json()) as Health;
  } catch {
    return null;
  } finally {
    window.clearTimeout(timer);
  }
}

export async function startRestore(file: File, sensitivity: number): Promise<JobCreated> {
  if (!API_CONFIGURED) {
    throw new ApiError("The studio is not connected to an engine yet. Set VITE_API_URL.", 0);
  }
  const form = new FormData();
  form.append("file", file);
  form.append("sensitivity", sensitivity.toFixed(2));

  let response: Response;
  try {
    response = await fetch(`${API_URL}/api/restore`, { method: "POST", body: form });
  } catch {
    throw new ApiError("Could not reach the engine. It may be waking up — try again in a moment.", 0);
  }
  return parseJson<JobCreated>(response);
}

export async function getJob(jobId: string): Promise<Job> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/api/jobs/${encodeURIComponent(jobId)}`, { cache: "no-store" });
  } catch {
    throw new ApiError("Lost connection to the engine while restoring.", 0);
  }
  return parseJson<Job>(response);
}

export async function deleteJob(jobId: string): Promise<void> {
  try {
    await fetch(`${API_URL}/api/jobs/${encodeURIComponent(jobId)}`, { method: "DELETE" });
  } catch {
    /* best effort */
  }
}

export async function downloadResult(jobId: string, filename: string): Promise<void> {
  const response = await fetch(resultImageUrl(jobId, "restored"));
  if (!response.ok) throw new ApiError("The restored image is no longer available.", response.status);
  const blob = await response.blob();
  const href = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = href;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(href), 10_000);
}
