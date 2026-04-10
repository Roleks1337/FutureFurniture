"use client";
import dynamic from "next/dynamic";
import { useEffect, useState, useCallback } from "react";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, Layers, Settings2, Loader2, RefreshCw } from "lucide-react";
import PartsGrid from "@/components/parts/PartsGrid";
import AssemblyCarousel from "@/components/assembly/AssemblyCarousel";

// Dynamic import for Three.js (SSR disabled)
const ThreeViewer = dynamic(() => import("@/components/viewer/ThreeViewer"), {
  ssr: false,
  loading: () => (
    <div className="w-full h-full flex items-center justify-center" style={{ background: "#111110" }}>
      <Loader2 size={32} className="animate-spin" style={{ color: "var(--accent)" }} />
    </div>
  ),
});

const API = "http://localhost:8000";

interface MeshData {
  partIndex: number;
  vertices: number[];
  normals: number[];
  indices: number[];
  color: string;
}

interface PartGroup {
  groupId: number;
  label: string;
  count: number;
  category: string;
  svgData: string;
  partIndices: number[];
}

interface AssemblyStep {
  stepNumber: number;
  title: string;
  description: string;
  partIndices: number[];
  partRoles: Record<string, string>;
  contextPartIndices: number[];
  svgData: string;
}

type Tab = "parts" | "assembly";

export default function ViewerPage() {
  const { jobId } = useParams<{ jobId: string }>();
  const router = useRouter();

  const [meshes, setMeshes] = useState<MeshData[]>([]);
  const [groups, setGroups] = useState<PartGroup[]>([]);
  const [steps, setSteps] = useState<AssemblyStep[]>([]);
  const [partCount, setPartCount] = useState(0);

  const [tab, setTab] = useState<Tab>("parts");
  const [selectedGroupId, setSelectedGroupId] = useState<number | null>(null);
  const [highlightedParts, setHighlightedParts] = useState<number[]>([]);
  const [contextParts, setContextParts] = useState<number[]>([]);

  const [loadingGeometry, setLoadingGeometry] = useState(true);
  const [loadingParts, setLoadingParts] = useState(false);
  const [loadingAssembly, setLoadingAssembly] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Load geometry
  useEffect(() => {
    if (!jobId) return;
    const load = async () => {
      try {
        const res = await fetch(`${API}/api/step/geometry/${jobId}`);
        if (!res.ok) throw new Error("Nie można załadować geometrii");
        const data = await res.json();
        setMeshes(data.meshes || []);
        setPartCount(data.partCount || 0);
        // Initialize groups without SVG
        setGroups(
          (data.groups || []).map((g: PartGroup) => ({
            ...g,
            svgData: g.svgData || _placeholderSvg(g.label),
            count: g.partIndices?.length || 1,
          }))
        );
      } catch (e: unknown) {
        setError(e instanceof Error ? e.message : "Błąd ładowania");
      } finally {
        setLoadingGeometry(false);
      }
    };
    load();
  }, [jobId]);

  // Fetch 2D drawings
  const fetchParts2D = useCallback(async () => {
    if (!jobId) return;
    setLoadingParts(true);
    try {
      const res = await fetch(`${API}/api/step/parts-2d`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ jobId }),
      });
      if (!res.ok) throw new Error("Błąd generowania rysunków 2D");
      const data = await res.json();
      setGroups(data.groups || []);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Błąd 2D");
    } finally {
      setLoadingParts(false);
    }
  }, [jobId]);

  // Fetch assembly steps
  const fetchAssembly = useCallback(
    async (screenshotBase64?: string) => {
      if (!jobId) return;
      setLoadingAssembly(true);
      setTab("assembly");
      try {
        const res = await fetch(`${API}/api/step/assembly-analysis`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            jobId,
            previewOnly: false,
            screenshotBase64: screenshotBase64 || null,
          }),
        });
        if (!res.ok) throw new Error("Błąd analizy montażu");
        const data = await res.json();
        setSteps(data.steps || []);
      } catch (e: unknown) {
        setError(e instanceof Error ? e.message : "Błąd AI");
      } finally {
        setLoadingAssembly(false);
      }
    },
    [jobId]
  );

  const handleGroupSelect = (groupId: number) => {
    setSelectedGroupId(groupId);
    const group = groups.find((g) => g.groupId === groupId);
    if (group) setHighlightedParts(group.partIndices);
  };

  const handlePartClick = (partIndex: number) => {
    const group = groups.find((g) => g.partIndices.includes(partIndex));
    if (group) handleGroupSelect(group.groupId);
  };

  const handleStepChange = (step: AssemblyStep) => {
    setHighlightedParts(step.partIndices);
    setContextParts(step.contextPartIndices);
  };

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="card p-8 text-center max-w-md">
          <p className="text-4xl mb-4">⚠️</p>
          <p className="font-bold mb-2" style={{ color: "var(--text-primary)" }}>Błąd</p>
          <p className="text-sm mb-6" style={{ color: "var(--text-secondary)" }}>{error}</p>
          <button onClick={() => router.push("/")} className="btn-primary">
            Wróć do strony głównej
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-screen overflow-hidden" style={{ background: "var(--bg-primary)" }}>
      {/* Top bar */}
      <header
        className="flex items-center justify-between px-5 py-3 flex-shrink-0"
        style={{ borderBottom: "1px solid var(--border)", background: "var(--bg-card)" }}
      >
        <div className="flex items-center gap-3">
          <button
            id="back-btn"
            onClick={() => router.push("/")}
            className="flex items-center gap-2 btn-secondary py-2 px-3"
          >
            <ArrowLeft size={15} /> Powrót
          </button>
          <div>
            <h1 className="font-bold text-sm" style={{ color: "var(--text-primary)" }}>
              Model 3D
            </h1>
            {!loadingGeometry && (
              <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                {partCount} {partCount === 1 ? "część" : "części"} · Job: {jobId?.slice(0, 8)}
              </p>
            )}
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            id="generate-2d-btn"
            onClick={fetchParts2D}
            disabled={loadingParts || loadingGeometry}
            className="btn-secondary flex items-center gap-2 text-sm py-2"
          >
            {loadingParts ? <Loader2 size={14} className="animate-spin" /> : <Layers size={14} />}
            Rysunki 2D
          </button>
          <button
            id="generate-assembly-btn"
            onClick={() => fetchAssembly()}
            disabled={loadingAssembly || loadingGeometry}
            className="btn-primary flex items-center gap-2 text-sm py-2"
          >
            {loadingAssembly ? <Loader2 size={14} className="animate-spin" /> : <Settings2 size={14} />}
            Instrukcja AI
          </button>
        </div>
      </header>

      {/* Main layout */}
      <div className="flex flex-1 overflow-hidden">
        {/* 3D Viewer */}
        <div className="flex-1 relative" style={{ minWidth: 0 }}>
          {loadingGeometry ? (
            <div className="w-full h-full flex items-center justify-center" style={{ background: "#111110" }}>
              <div className="text-center">
                <Loader2 size={40} className="animate-spin mx-auto mb-4" style={{ color: "var(--accent)" }} />
                <p style={{ color: "var(--text-muted)" }}>Ładowanie geometrii 3D...</p>
              </div>
            </div>
          ) : (
            <ThreeViewer
              meshes={meshes}
              selectedParts={highlightedParts}
              highlightedParts={highlightedParts}
              onPartClick={handlePartClick}
            />
          )}

          {/* Camera hint */}
          <div
            className="absolute bottom-4 left-4 text-xs px-3 py-1.5 rounded-lg"
            style={{
              background: "rgba(0,0,0,0.6)",
              color: "var(--text-muted)",
              backdropFilter: "blur(8px)",
            }}
          >
            🖱️ Obróć · Scroll Zoom · Shift+Drag Przesuń
          </div>
        </div>

        {/* Right panel */}
        <div
          className="flex flex-col flex-shrink-0"
          style={{
            width: 340,
            borderLeft: "1px solid var(--border)",
            background: "var(--bg-card)",
          }}
        >
          {/* Tabs */}
          <div className="flex" style={{ borderBottom: "1px solid var(--border)" }}>
            <button
              id="tab-parts"
              className={`tab-btn flex-1 ${tab === "parts" ? "active" : ""}`}
              onClick={() => setTab("parts")}
            >
              Części ({groups.length})
            </button>
            <button
              id="tab-assembly"
              className={`tab-btn flex-1 ${tab === "assembly" ? "active" : ""}`}
              onClick={() => setTab("assembly")}
            >
              Montaż ({steps.length})
            </button>
          </div>

          {/* Tab content */}
          <div className="flex-1 overflow-hidden">
            {tab === "parts" && (
              <PartsGrid
                groups={groups}
                selectedGroupId={selectedGroupId}
                onGroupSelect={handleGroupSelect}
                loading={loadingParts}
              />
            )}
            {tab === "assembly" && (
              <AssemblyCarousel
                steps={steps}
                onStepChange={handleStepChange}
                loading={loadingAssembly}
              />
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function _placeholderSvg(label: string): string {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="400" height="120" viewBox="0 0 400 120">
  <rect width="400" height="120" fill="#F5F3EF"/>
  <text x="200" y="72" text-anchor="middle" font-family="Arial" font-size="48" font-weight="bold" fill="#C8B89A">${label}</text>
</svg>`;
}
