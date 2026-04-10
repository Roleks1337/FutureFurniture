"use client";
import { useState, useCallback, useRef } from "react";
import { useRouter } from "next/navigation";
import { Upload, FileBox, Loader2, CheckCircle2, AlertCircle } from "lucide-react";

const API = "http://localhost:8000";

interface ProgressState {
  percent: number;
  stage: string;
  message: string;
  error: string | null;
}

export default function HomePage() {
  const router = useRouter();
  const [isDragOver, setIsDragOver] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [status, setStatus] = useState<"idle" | "uploading" | "processing" | "done" | "error">("idle");
  const [progress, setProgress] = useState<ProgressState>({ percent: 0, stage: "", message: "", error: null });
  const fileInputRef = useRef<HTMLInputElement>(null);
  const esRef = useRef<EventSource | null>(null);

  const handleFile = useCallback((f: File) => {
    const ext = f.name.split(".").pop()?.toLowerCase();
    if (!["step", "stp"].includes(ext || "")) {
      alert("Obsługiwane formaty: .step, .stp");
      return;
    }
    if (f.size > 50 * 1024 * 1024) {
      alert("Plik za duży. Maksymalny rozmiar: 50 MB");
      return;
    }
    setFile(f);
  }, []);

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setIsDragOver(false);
      const f = e.dataTransfer.files[0];
      if (f) handleFile(f);
    },
    [handleFile]
  );

  const startUpload = async () => {
    if (!file) return;
    setStatus("uploading");
    setProgress({ percent: 2, stage: "uploading", message: "Przesyłanie pliku...", error: null });

    try {
      const formData = new FormData();
      formData.append("file", file);

      const res = await fetch(`${API}/api/step/upload`, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Błąd przesyłania");
      }

      const { jobId } = await res.json();
      setStatus("processing");

      // Open SSE stream
      const es = new EventSource(`${API}/api/progress/${jobId}/stream`);
      esRef.current = es;

      es.onmessage = (event) => {
        const data: ProgressState = JSON.parse(event.data);
        setProgress(data);

        if (data.stage === "done") {
          es.close();
          setStatus("done");
          setTimeout(() => router.push(`/viewer/${jobId}`), 800);
        } else if (data.stage === "error") {
          es.close();
          setStatus("error");
          setProgress((p) => ({ ...p, error: data.error || "Nieznany błąd" }));
        }
      };

      es.onerror = () => {
        es.close();
        setStatus("error");
        setProgress((p) => ({ ...p, error: "Utracono połączenie z serwerem" }));
      };
    } catch (err: unknown) {
      setStatus("error");
      setProgress((p) => ({
        ...p,
        error: err instanceof Error ? err.message : "Nieznany błąd",
      }));
    }
  };

  const reset = () => {
    esRef.current?.close();
    setFile(null);
    setStatus("idle");
    setProgress({ percent: 0, stage: "", message: "", error: null });
  };

  const stageLabels: Record<string, string> = {
    uploading: "Przesyłanie",
    loading: "Ładowanie STEP",
    extracting: "Ekstrakcja solidów",
    triangulating: "Triangulacja geometrii",
    grouping: "Grupowanie części",
    saving: "Zapisywanie",
    done: "Gotowe",
    error: "Błąd",
  };

  return (
    <main className="min-h-screen flex flex-col items-center justify-center px-4 py-16">
      {/* Hero */}
      <div className="text-center mb-12 animate-fade-in">
        <div className="inline-flex items-center gap-2 mb-6 px-4 py-2 rounded-full" 
             style={{ background: "rgba(212,168,67,0.12)", border: "1px solid rgba(212,168,67,0.3)" }}>
          <FileBox size={14} style={{ color: "var(--accent)" }} />
          <span style={{ color: "var(--accent)", fontSize: 12, fontWeight: 700, letterSpacing: "0.08em" }}>
            CAD → INSTRUKCJA MONTAŻU
          </span>
        </div>
        <h1 className="text-5xl font-black mb-4 leading-tight" style={{ color: "var(--text-primary)" }}>
          Instrukcje montażu
          <br />
          <span style={{ color: "var(--accent)" }}>w stylu IKEA</span>
        </h1>
        <p className="text-lg max-w-xl mx-auto" style={{ color: "var(--text-secondary)", lineHeight: 1.7 }}>
          Wgraj plik STEP/STP — system wyodrębni części, wygeneruje rysunki 2D
          i krokową instrukcję montażu z pomocą AI.
        </p>
      </div>

      {/* Upload card */}
      <div className="w-full max-w-xl animate-slide-up">
        <div className="card p-8">
          {status === "idle" && (
            <>
              {/* Drop zone */}
              <div
                id="drop-zone"
                className={`drop-zone flex flex-col items-center justify-center p-12 mb-6 ${isDragOver ? "drag-over" : ""}`}
                onDragOver={(e) => { e.preventDefault(); setIsDragOver(true); }}
                onDragLeave={() => setIsDragOver(false)}
                onDrop={onDrop}
                onClick={() => fileInputRef.current?.click()}
              >
                <Upload size={40} style={{ color: isDragOver ? "var(--accent)" : "var(--text-muted)", marginBottom: 16 }} />
                <p className="font-semibold text-base mb-1" style={{ color: "var(--text-primary)" }}>
                  Przeciągnij plik STEP / STP
                </p>
                <p className="text-sm" style={{ color: "var(--text-muted)" }}>
                  lub kliknij, aby wybrać (max 50 MB)
                </p>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".step,.stp"
                  className="hidden"
                  id="file-input"
                  onChange={(e) => { if (e.target.files?.[0]) handleFile(e.target.files[0]); }}
                />
              </div>

              {/* File info */}
              {file && (
                <div className="flex items-center justify-between p-4 rounded-xl mb-5"
                     style={{ background: "rgba(212,168,67,0.08)", border: "1px solid rgba(212,168,67,0.25)" }}>
                  <div className="flex items-center gap-3">
                    <FileBox size={20} style={{ color: "var(--accent)" }} />
                    <div>
                      <p className="font-semibold text-sm" style={{ color: "var(--text-primary)" }}>{file.name}</p>
                      <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                        {(file.size / (1024 * 1024)).toFixed(2)} MB
                      </p>
                    </div>
                  </div>
                  <button onClick={(e) => { e.stopPropagation(); reset(); }}
                          className="text-xs px-3 py-1 rounded-md btn-secondary">
                    Usuń
                  </button>
                </div>
              )}

              <button
                onClick={startUpload}
                disabled={!file}
                className="btn-primary w-full text-center"
                id="upload-btn"
              >
                Przetwórz plik STEP
              </button>
            </>
          )}

          {/* Processing state */}
          {(status === "uploading" || status === "processing") && (
            <div className="text-center animate-fade-in py-4">
              <div className="flex items-center justify-center mb-6">
                <Loader2 size={40} className="animate-spin" style={{ color: "var(--accent)" }} />
              </div>
              <p className="font-semibold mb-2" style={{ color: "var(--text-primary)" }}>
                {stageLabels[progress.stage] || progress.stage}
              </p>
              <p className="text-sm mb-5" style={{ color: "var(--text-muted)" }}>{progress.message}</p>
              <div className="progress-bar-track mb-2">
                <div className="progress-bar-fill" style={{ width: `${progress.percent}%` }} />
              </div>
              <p className="text-xs" style={{ color: "var(--text-muted)" }}>{progress.percent}%</p>
            </div>
          )}

          {/* Done state */}
          {status === "done" && (
            <div className="text-center animate-fade-in py-4">
              <CheckCircle2 size={48} className="mx-auto mb-4" style={{ color: "var(--success)" }} />
              <p className="font-bold text-lg" style={{ color: "var(--text-primary)" }}>Przetwarzanie zakończone!</p>
              <p className="text-sm mt-1" style={{ color: "var(--text-muted)" }}>Przekierowanie do widoku 3D...</p>
            </div>
          )}

          {/* Error state */}
          {status === "error" && (
            <div className="text-center animate-fade-in py-4">
              <AlertCircle size={48} className="mx-auto mb-4" style={{ color: "var(--error)" }} />
              <p className="font-bold text-lg mb-2" style={{ color: "var(--text-primary)" }}>Błąd przetwarzania</p>
              <p className="text-sm mb-6" style={{ color: "var(--text-secondary)" }}>
                {progress.error || "Nieznany błąd. Sprawdź czy backend jest uruchomiony."}
              </p>
              <button onClick={reset} className="btn-primary">Spróbuj ponownie</button>
            </div>
          )}
        </div>

        {/* Features */}
        {status === "idle" && (
          <div className="grid grid-cols-3 gap-3 mt-4">
            {[
              { icon: "🔷", label: "Wizualizacja 3D", desc: "React Three Fiber" },
              { icon: "📐", label: "Rysunki 2D", desc: "Rzut izometryczny" },
              { icon: "🤖", label: "AI Montaż", desc: "Google Gemini" },
            ].map((f) => (
              <div key={f.label} className="card p-4 text-center">
                <div className="text-2xl mb-2">{f.icon}</div>
                <p className="font-semibold text-xs" style={{ color: "var(--text-primary)" }}>{f.label}</p>
                <p className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>{f.desc}</p>
              </div>
            ))}
          </div>
        )}
      </div>
    </main>
  );
}
