import { useEffect, useMemo, useRef, useState, type ChangeEvent, type DragEvent } from "react";
import {
  API_CONFIGURED,
  ApiError,
  checkHealth,
  deleteJob,
  downloadResult,
  getJob,
  hasApi,
  resultImageUrl,
  startRestore,
  type Job,
  type JobCreated,
  type RestoreReport,
  type ResultKind,
} from "../lib/api";
import BeforeAfter from "./BeforeAfter";
import Reveal from "./Reveal";
import { ArrowUpRight, DownloadIcon, ShieldIcon, SparkIcon, UploadIcon } from "./icons";

type Phase = "idle" | "processing" | "done" | "error";
type Engine = "checking" | "online" | "offline";
type View = "restored" | "mask" | "confidence" | "heatmap";

const ACCEPTED = ["image/jpeg", "image/png", "image/webp", "image/bmp", "image/tiff"];
const MAX_BYTES = 10 * 1024 * 1024;
const VIEWS: { id: View; label: string }[] = [
  { id: "restored", label: "Restored" },
  { id: "mask", label: "Damage" },
  { id: "confidence", label: "Confidence" },
  { id: "heatmap", label: "Heatmap" },
];

const sleep = (ms: number) => new Promise<void>((resolve) => window.setTimeout(resolve, ms));

function sensitivityLabel(value: number): string {
  if (value < 0.34) return "Cautious";
  if (value < 0.68) return "Balanced";
  return "Thorough";
}

export default function Studio() {
  const [file, setFile] = useState<File | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [engine, setEngine] = useState<Engine>("checking");
  const [cuda, setCuda] = useState(false);
  const [sensitivity, setSensitivity] = useState(0.5);
  const [stage, setStage] = useState("Waiting for a photograph");
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [job, setJob] = useState<JobCreated | null>(null);
  const [jobState, setJobState] = useState<Job | null>(null);
  const [report, setReport] = useState<RestoreReport | null>(null);
  const [view, setView] = useState<View>("restored");
  const [dragging, setDragging] = useState(false);
  const [loadingSample, setLoadingSample] = useState(false);

  const inputRef = useRef<HTMLInputElement | null>(null);
  const pollToken = useRef(0);
  const activeJob = useRef<string | null>(null);

  /* --------------------------------------------------------------- engine */
  useEffect(() => {
    let cancelled = false;

    const probe = async (attempt: number) => {
      const health = await checkHealth();
      if (cancelled) return;
      if (health) {
        setEngine("online");
        setCuda(Boolean(health.cuda));
        return;
      }
      if (attempt < 2) {
        await sleep(3000);
        if (!cancelled) void probe(attempt + 1);
        return;
      }
      setEngine("offline");
    };

    void probe(0);
    return () => {
      cancelled = true;
    };
  }, []);

  /* -------------------------------------------------------- preview URL */
  const previewUrl = useMemo(() => (file ? URL.createObjectURL(file) : null), [file]);
  useEffect(() => {
    if (!previewUrl) return;
    return () => URL.revokeObjectURL(previewUrl);
  }, [previewUrl]);

  /* --------------------------------------------------------- job cleanup */
  useEffect(
    () => () => {
      pollToken.current += 1;
      if (activeJob.current) void deleteJob(activeJob.current);
    },
    [],
  );

  const resetResult = () => {
    pollToken.current += 1;
    if (activeJob.current) {
      void deleteJob(activeJob.current);
      activeJob.current = null;
    }
    setJob(null);
    setJobState(null);
    setReport(null);
    setPhase("idle");
    setProgress(0);
    setStage("Waiting for a photograph");
    setError(null);
    setView("restored");
  };

  const pickFile = () => inputRef.current?.click();

  const acceptFile = (candidate: File) => {
    if (!ACCEPTED.includes(candidate.type)) {
      setError("Unsupported file type. Use JPEG, PNG, WebP, BMP or TIFF.");
      setPhase("error");
      return;
    }
    if (candidate.size > MAX_BYTES) {
      setError("That file is larger than 10 MB. Resize it and try again.");
      setPhase("error");
      return;
    }
    resetResult();
    setFile(candidate);
  };

  const onInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    const candidate = event.target.files?.[0];
    if (candidate) acceptFile(candidate);
    event.target.value = "";
  };

  const onDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
    const candidate = event.dataTransfer.files?.[0];
    if (candidate) acceptFile(candidate);
  };

  const loadSample = async () => {
    setLoadingSample(true);
    try {
      const response = await fetch("/demo/damaged.jpg");
      if (!response.ok) throw new Error("Sample unavailable");
      const blob = await response.blob();
      const sampleFile = new File([blob], "archive-portrait-1926.jpg", { type: "image/jpeg" });
      acceptFile(sampleFile);
    } catch {
      setError("Could not load the sample photograph.");
      setPhase("error");
    } finally {
      setLoadingSample(false);
    }
  };

  /* -------------------------------------------------------------- restore */
  const restore = async () => {
    if (!file || phase === "processing") return;
    if (activeJob.current) {
      void deleteJob(activeJob.current);
      activeJob.current = null;
    }
    const token = (pollToken.current += 1);
    setPhase("processing");
    setError(null);
    setReport(null);
    setJob(null);
    setJobState(null);
    setProgress(0.02);
    setStage("Uploading photograph");
    setView("restored");

    try {
      const created = await startRestore(file, sensitivity);
      if (token !== pollToken.current) return;
      activeJob.current = created.job_id;
      setJob(created);
      setProgress(0.05);

      const deadline = Date.now() + 5 * 60 * 1000;
      while (token === pollToken.current) {
        if (Date.now() > deadline) {
          throw new ApiError("The engine is taking longer than expected. Try a smaller image.", 0);
        }
        await sleep(1100);
        if (token !== pollToken.current) return;

        const state = await getJob(created.job_id);
        if (token !== pollToken.current) return;
        setJobState(state);
        setProgress(state.progress);
        setStage(state.stage);

        if (state.status === "done" && state.result) {
          setReport(state.result);
          setPhase("done");
          setProgress(1);
          return;
        }
        if (state.status === "error") {
          throw new ApiError(state.error ?? "Restoration failed.", 0);
        }
      }
    } catch (caught) {
      if (token !== pollToken.current) return;
      setError(caught instanceof Error ? caught.message : "Something went wrong.");
      setPhase("error");
    }
  };

  const saveResult = async () => {
    if (!job) return;
    const base = (file?.name ?? "vena").replace(/\.[^.]+$/, "");
    try {
      await downloadResult(job.job_id, `${base}-restored.png`);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Download failed.");
    }
  };

  const busy = phase === "processing";
  const percent = Math.round(progress * 100);

  return (
    <section id="studio" className="relative border-t border-line bg-abyss">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-signal/50 to-transparent" />
      <div className="mx-auto max-w-[1440px] px-6 py-24 lg:px-10 lg:py-32">
        <Reveal>
          <div className="flex flex-col justify-between gap-6 md:flex-row md:items-end">
            <div>
              <p className="eyebrow flex items-center gap-3">
                <span className="h-1.5 w-1.5 rounded-full bg-signal" />
                Restore studio
              </p>
              <h2 className="mt-8 max-w-[14ch] text-[clamp(2.2rem,5.4vw,4.6rem)] font-medium leading-[1.02] tracking-[-0.04em]">
                Put a damaged frame <span className="text-mist">through it.</span>
              </h2>
            </div>
            <p className="max-w-sm text-sm leading-relaxed text-mist md:text-right">
              Upload a photograph. Vena maps the damage, rebuilds it and reports where the result can — and
              cannot — be trusted.
            </p>
          </div>
        </Reveal>

        <Reveal delay={100}>
          <div className="panel mt-14 overflow-hidden">
            {/* panel header */}
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4 sm:px-6">
              <div className="flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.22em] text-mist">
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    engine === "online"
                      ? "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.9)]"
                      : engine === "offline"
                        ? "bg-amber-400"
                        : "bg-dim"
                  }`}
                />
                {engine === "online"
                  ? `Engine online · ${cuda ? "GPU" : "CPU"}`
                  : engine === "offline"
                    ? "Engine asleep"
                    : "Contacting engine"}
              </div>
              <div className="hidden items-center gap-3 font-mono text-[9px] uppercase tracking-[0.2em] text-dim sm:flex">
                <ShieldIcon className="h-3.5 w-3.5" />
                Private by default · deleted in 15 min
              </div>
              <div className="flex items-center gap-2 font-mono text-[9px] uppercase tracking-[0.2em] text-dim sm:hidden">
                <ShieldIcon className="h-3.5 w-3.5" />
                15 min TTL
              </div>
            </div>

            <div className="grid gap-6 p-4 sm:p-6 lg:grid-cols-[1.22fr_1fr] lg:gap-8">
              {/* --------------------------------------------------- viewer */}
              <div className="flex min-w-0 flex-col gap-4">
                <div
                  onDragOver={(event) => {
                    event.preventDefault();
                    setDragging(true);
                  }}
                  onDragLeave={() => setDragging(false)}
                  onDrop={onDrop}
                  className={`relative aspect-[4/3] w-full overflow-hidden rounded-[20px] border bg-[#06070c] transition-colors ${
                    dragging ? "border-signal/70 bg-signal/[0.06]" : "border-line"
                  }`}
                >
                  {!previewUrl && (
                    <button
                      type="button"
                      onClick={pickFile}
                      className="flex h-full w-full flex-col items-center justify-center gap-4 px-6 text-center"
                    >
                      <span className="flex h-14 w-14 items-center justify-center rounded-2xl border border-line bg-white/[0.03] text-ice">
                        <UploadIcon className="h-5 w-5" />
                      </span>
                      <span className="text-base font-medium text-ink">Drop a photograph here</span>
                      <span className="max-w-[34ch] text-xs leading-relaxed text-mist">
                        JPEG, PNG, WebP, BMP or TIFF · up to 10 MB. Old prints, scans and glass negatives all
                        work.
                      </span>
                      <span className="mt-1 inline-flex h-9 items-center rounded-full border border-white/15 bg-white/[0.04] px-5 font-mono text-[9px] uppercase tracking-[0.24em] text-ink">
                        Browse files
                      </span>
                    </button>
                  )}

                  {previewUrl && phase !== "done" && (
                    <div className="absolute inset-0">
                      <img
                        src={previewUrl}
                        alt="Photograph waiting to be restored"
                        className={`h-full w-full object-contain transition duration-700 ${
                          busy ? "scale-[1.01] opacity-60" : "opacity-95"
                        }`}
                      />
                      {busy && (
                        <div className="pointer-events-none absolute inset-0 overflow-hidden">
                          <div className="absolute inset-x-0 h-32 animate-[scan_2.6s_ease-in-out_infinite] bg-gradient-to-b from-transparent via-signal/15 to-transparent" />
                        </div>
                      )}
                      {!busy && (
                        <button
                          type="button"
                          onClick={pickFile}
                          className="absolute right-3 top-3 inline-flex h-8 items-center rounded-full border border-white/15 bg-void/70 px-4 font-mono text-[9px] uppercase tracking-[0.2em] text-ink backdrop-blur-md transition hover:border-white/30"
                        >
                          Replace
                        </button>
                      )}
                    </div>
                  )}

                  {previewUrl && phase === "done" && job && report && (
                    <div className="absolute inset-0">
                      {view === "restored" ? (
                        <BeforeAfter
                          before={resultImageUrl(job.job_id, "original")}
                          after={resultImageUrl(job.job_id, "restored")}
                        />
                      ) : (
                        <img
                          src={resultImageUrl(job.job_id, view as ResultKind)}
                          alt={`${view} produced by Vena`}
                          className="h-full w-full object-contain"
                        />
                      )}
                    </div>
                  )}

                  {busy && (
                    <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-void via-void/85 to-transparent px-5 pb-5 pt-12">
                      <div className="flex items-end justify-between gap-4">
                        <div>
                          <p className="font-mono text-[9px] uppercase tracking-[0.26em] text-ice">
                            {stage}
                          </p>
                          <p className="mt-1 text-xs text-mist">
                            {progress < 0.3
                              ? "Mapping scratches, stains and missing regions."
                              : "Reconstructing and cross-checking the fill."}
                          </p>
                        </div>
                        <span className="font-mono text-xl tabular-nums text-ink">{percent}%</span>
                      </div>
                      <div className="mt-4 h-[3px] w-full overflow-hidden rounded-full bg-white/10">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-signal to-ice transition-[width] duration-700 ease-out"
                          style={{ width: `${Math.max(4, percent)}%` }}
                        />
                      </div>
                    </div>
                  )}
                </div>

                {/* view tabs */}
                <div className="flex flex-wrap items-center gap-2">
                  {VIEWS.map((item) => {
                    const active = view === item.id;
                    const disabled = phase !== "done" || !job;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        disabled={disabled}
                        onClick={() => setView(item.id)}
                        className={`inline-flex h-8 items-center rounded-full border px-4 font-mono text-[9px] uppercase tracking-[0.2em] transition ${
                          active && !disabled
                            ? "border-ice/40 bg-ice/10 text-ice"
                            : "border-line text-dim hover:border-white/20 hover:text-mist"
                        } ${disabled ? "cursor-not-allowed opacity-45" : ""}`}
                      >
                        {item.label}
                      </button>
                    );
                  })}
                  {phase === "done" && job && (
                    <button
                      type="button"
                      onClick={() => void saveResult()}
                      className="ml-auto inline-flex h-8 items-center gap-2 rounded-full border border-white/15 bg-white/[0.04] px-4 font-mono text-[9px] uppercase tracking-[0.2em] text-ink transition hover:border-white/30"
                    >
                      <DownloadIcon className="h-3 w-3" />
                      Download
                    </button>
                  )}
                </div>

                {!hasApi() && (
                  <p className="rounded-xl border border-amber-400/20 bg-amber-400/[0.06] px-4 py-3 text-xs leading-relaxed text-amber-200/90">
                    The studio has no engine URL. Build the frontend with{" "}
                    <code className="font-mono text-[11px]">VITE_API_URL</code> pointing at the Vena API.
                  </p>
                )}
              </div>

              {/* ------------------------------------------------ controls */}
              <div className="flex min-w-0 flex-col gap-5">
                {!file ? (
                  <div className="flex flex-1 flex-col justify-center rounded-[20px] border border-line bg-white/[0.015] p-6">
                    <p className="font-mono text-[9px] uppercase tracking-[0.26em] text-dim">
                      Awaiting a photograph
                    </p>
                    <ul className="mt-5 space-y-4">
                      {[
                        ["01", "Detect", "Scratches, stains, tears and flat loss are mapped."],
                        ["02", "Rebuild", "Only the damaged regions are reconstructed."],
                        ["03", "Verify", "Confidence and quality are measured, not promised."],
                      ].map(([number, title, body]) => (
                        <li key={number} className="flex gap-4">
                          <span className="font-mono text-[10px] text-signal/80">{number}</span>
                          <div>
                            <p className="text-sm font-medium text-ink">{title}</p>
                            <p className="mt-1 text-xs leading-relaxed text-mist">{body}</p>
                          </div>
                        </li>
                      ))}
                    </ul>
                    <button
                      type="button"
                      onClick={() => void loadSample()}
                      disabled={loadingSample}
                      className="mt-7 inline-flex items-center gap-2 self-start font-mono text-[9px] uppercase tracking-[0.22em] text-mist transition hover:text-ink disabled:opacity-50"
                    >
                      <SparkIcon className="h-3.5 w-3.5 text-ice" />
                      {loadingSample ? "Loading sample" : "Try a sample photograph"}
                      <ArrowUpRight className="h-3 w-3" />
                    </button>
                  </div>
                ) : (
                  <>
                    <div className="rounded-[20px] border border-line bg-white/[0.015] p-5">
                      <div className="flex items-center justify-between gap-3">
                        <p className="field-label">Damage sensitivity</p>
                        <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-ice">
                          {sensitivityLabel(sensitivity)}
                        </span>
                      </div>
                      <input
                        type="range"
                        min={0.05}
                        max={0.95}
                        step={0.05}
                        value={sensitivity}
                        onChange={(event) => setSensitivity(Number(event.target.value))}
                        aria-label="Damage detection sensitivity"
                        className="range mt-4 w-full"
                        style={{
                          background: `linear-gradient(90deg, #4f7cff ${((sensitivity - 0.05) / 0.9) * 100}%, rgba(255,255,255,0.12) 0)`,
                        }}
                      />
                      <div className="mt-1 flex justify-between font-mono text-[9px] uppercase tracking-[0.16em] text-dim">
                        <span>Fewer false positives</span>
                        <span>More damage found</span>
                      </div>
                    </div>

                    <div className="flex flex-col gap-2 sm:flex-row">
                      <button
                        type="button"
                        onClick={() => void restore()}
                        disabled={busy}
                        className="btn btn-primary h-12 flex-1 disabled:cursor-wait disabled:opacity-70"
                      >
                        {busy ? "Restoring…" : phase === "done" ? "Restore again" : "Restore image"}
                        {!busy && <ArrowUpRight className="h-4 w-4" />}
                      </button>
                      <button
                        type="button"
                        onClick={pickFile}
                        disabled={busy}
                        className="btn btn-ghost h-12 px-5 disabled:opacity-50"
                      >
                        New image
                      </button>
                    </div>

                    {engine === "offline" && phase !== "done" && !error && (
                      <p className="rounded-xl border border-amber-400/20 bg-amber-400/[0.05] px-4 py-3 text-xs leading-relaxed text-amber-200/85">
                        The free engine may be cold-starting. The first restore can take up to a minute.
                      </p>
                    )}

                    {error && (
                      <div className="rounded-xl border border-red-400/25 bg-red-400/[0.06] px-4 py-3">
                        <p className="font-mono text-[9px] uppercase tracking-[0.22em] text-red-300/80">
                          Could not restore
                        </p>
                        <p className="mt-1 text-xs leading-relaxed text-red-100/80">{error}</p>
                      </div>
                    )}

                    {busy && jobState && (
                      <div className="rounded-[20px] border border-line bg-white/[0.015] p-5">
                        <div className="flex items-center justify-between font-mono text-[9px] uppercase tracking-[0.22em] text-dim">
                          <span>{jobState.stage}</span>
                          <span className="tabular-nums">{Math.round(jobState.progress * 100)}%</span>
                        </div>
                        <div className="mt-3 h-[3px] w-full overflow-hidden rounded-full bg-white/10">
                          <div
                            className="h-full rounded-full bg-signal transition-[width] duration-700"
                            style={{ width: `${Math.max(3, jobState.progress * 100)}%` }}
                          />
                        </div>
                        <p className="mt-3 text-[11px] leading-relaxed text-mist">
                          Jobs run asynchronously, so you can leave this tab open while the engine works.
                        </p>
                      </div>
                    )}

                    {report && job && phase === "done" && (
                      <div className="rounded-[20px] border border-line bg-white/[0.015] p-5">
                        <div className="flex items-center justify-between">
                          <p className="field-label">Restoration report</p>
                          <span className="whitespace-nowrap font-mono text-[9px] uppercase tracking-[0.18em] text-dim">
                            {job.image_width} × {job.image_height}
                          </span>
                        </div>

                        <div className="mt-5 grid grid-cols-2 gap-x-4 gap-y-5">
                          <div>
                            <p className="stat-value">{report.damage_percent.toFixed(1)}%</p>
                            <p className="mt-1 font-mono text-[9px] uppercase tracking-[0.16em] text-dim">
                              Damage found
                            </p>
                          </div>
                          <div>
                            <p className="stat-value">{report.mean_confidence.toFixed(1)}%</p>
                            <p className="mt-1 font-mono text-[9px] uppercase tracking-[0.16em] text-dim">
                              Mean confidence
                            </p>
                          </div>
                          <div>
                            <p className="stat-value">{report.low_confidence_percent.toFixed(1)}%</p>
                            <p className="mt-1 font-mono text-[9px] uppercase tracking-[0.16em] text-dim">
                              Low confidence
                            </p>
                          </div>
                          <div>
                            <p className="stat-value">{report.elapsed_seconds.toFixed(1)}s</p>
                            <p className="mt-1 font-mono text-[9px] uppercase tracking-[0.16em] text-dim">
                              Processed in
                            </p>
                          </div>
                        </div>

                        <div className="mt-5 border-t border-line pt-4">
                          <div className="flex items-center justify-between font-mono text-[9px] uppercase tracking-[0.16em] text-dim">
                            <span>Quality score</span>
                            <span className="text-mist">
                              {report.quality.quality_before.toFixed(1)} →{" "}
                              {report.quality.quality_after.toFixed(1)}
                            </span>
                          </div>
                          <div className="mt-3 space-y-2">
                            <div className="h-1 w-full overflow-hidden rounded-full bg-white/[0.06]">
                              <div
                                className="h-full rounded-full bg-white/25"
                                style={{ width: `${Math.min(100, report.quality.quality_before)}%` }}
                              />
                            </div>
                            <div className="h-1 w-full overflow-hidden rounded-full bg-white/[0.06]">
                              <div
                                className="h-full rounded-full bg-gradient-to-r from-signal to-ice"
                                style={{ width: `${Math.min(100, report.quality.quality_after)}%` }}
                              />
                            </div>
                          </div>
                          <p className="mt-3 text-[10px] leading-relaxed text-dim">
                            No-reference scoring. A repaired edge can read as less sharp than the damage it
                            replaced, so the second number is not always higher.
                          </p>
                        </div>

                        <div className="mt-4 flex flex-wrap gap-1.5 border-t border-line pt-4 font-mono text-[9px] uppercase tracking-[0.14em] text-dim">
                          <span className="rounded-full border border-line px-2.5 py-1">
                            {report.inpaint_backend}
                          </span>
                          <span className="rounded-full border border-line px-2.5 py-1">
                            {report.detection_backend}
                          </span>
                          <span className="rounded-full border border-line px-2.5 py-1">
                            {report.device}
                          </span>
                          <span className="rounded-full border border-line px-2.5 py-1">
                            {report.restored_pixels.toLocaleString("en-US")} px rebuilt
                          </span>
                        </div>

                        {report.notes?.map((note) => (
                          <p key={note} className="mt-3 text-[11px] leading-relaxed text-mist">
                            {note}
                          </p>
                        ))}
                      </div>
                    )}

                    {!API_CONFIGURED && (
                      <p className="text-[10px] leading-relaxed text-dim">
                        Set <code className="font-mono">VITE_API_URL</code> to connect the studio.
                      </p>
                    )}
                  </>
                )}
              </div>
            </div>
          </div>
        </Reveal>

        <p className="mt-4 text-center font-mono text-[9px] uppercase tracking-[0.22em] text-dim">
          Uploads stay in memory and expire after fifteen minutes · no account required
        </p>
      </div>

      <input
        ref={inputRef}
        type="file"
        accept={ACCEPTED.join(",")}
        onChange={onInputChange}
        className="hidden"
        aria-hidden="true"
        tabIndex={-1}
      />
    </section>
  );
}
