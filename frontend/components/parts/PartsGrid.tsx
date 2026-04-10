"use client";
import { useMemo } from "react";
import { Layers, Wrench, Package } from "lucide-react";

interface PartGroup {
  groupId: number;
  label: string;
  count: number;
  category: string;
  svgData: string;
  partIndices: number[];
}

interface PartsGridProps {
  groups: PartGroup[];
  selectedGroupId: number | null;
  onGroupSelect: (groupId: number) => void;
  loading?: boolean;
}

const categoryIcons = {
  panel: Layers,
  connector: Wrench,
  other: Package,
};

const categoryLabels = {
  panel: "Panel",
  connector: "Łącznik",
  other: "Element",
};

export default function PartsGrid({
  groups,
  selectedGroupId,
  onGroupSelect,
  loading = false,
}: PartsGridProps) {
  if (loading) {
    return (
      <div className="grid grid-cols-2 gap-3 p-4">
        {[...Array(6)].map((_, i) => (
          <div key={i} className="card p-4 animate-pulse" style={{ height: 180 }}>
            <div style={{ background: "var(--border)", height: 100, borderRadius: 8, marginBottom: 12 }} />
            <div style={{ background: "var(--border)", height: 12, borderRadius: 4, marginBottom: 8, width: "60%" }} />
            <div style={{ background: "var(--border)", height: 10, borderRadius: 4, width: "40%" }} />
          </div>
        ))}
      </div>
    );
  }

  if (!groups || groups.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center p-8 text-center">
        <Package size={40} style={{ color: "var(--text-muted)", marginBottom: 12 }} />
        <p style={{ color: "var(--text-secondary)" }}>Brak danych o częściach</p>
        <p className="text-sm mt-1" style={{ color: "var(--text-muted)" }}>
          Kliknij &ldquo;Generuj rysunki 2D&rdquo; aby wygenerować
        </p>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-2 gap-3 p-4 overflow-auto" style={{ maxHeight: "calc(100vh - 200px)" }}>
      {groups.map((group) => {
        const isSelected = selectedGroupId === group.groupId;
        const Icon = categoryIcons[group.category as keyof typeof categoryIcons] || Package;
        const catLabel = categoryLabels[group.category as keyof typeof categoryLabels] || group.category;

        return (
          <button
            key={group.groupId}
            id={`part-card-${group.groupId}`}
            onClick={() => onGroupSelect(group.groupId)}
            className="card card-hover text-left relative overflow-hidden p-0 w-full"
            style={{
              border: isSelected ? "2px solid var(--accent)" : undefined,
              boxShadow: isSelected ? "0 0 0 1px var(--accent), 0 8px 24px rgba(212,168,67,0.15)" : undefined,
            }}
          >
            {/* Part count badge */}
            {group.count > 1 && (
              <div className="count-badge">×{group.count}</div>
            )}

            {/* SVG preview */}
            <div
              className="w-full flex items-center justify-center"
              style={{ height: 120, background: "#FAFAF8", borderRadius: "10px 10px 0 0", overflow: "hidden" }}
              dangerouslySetInnerHTML={{ __html: group.svgData }}
            />

            {/* Card info */}
            <div className="p-3">
              <div className="flex items-center justify-between mb-1">
                <span className="font-black text-2xl" style={{ color: "var(--accent)", lineHeight: 1 }}>
                  {group.label}
                </span>
                <span className={`badge badge-${group.category}`}>
                  <Icon size={10} />
                  {catLabel}
                </span>
              </div>
              <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                {group.count > 1 ? `${group.count} szt.` : "1 szt."} · {group.partIndices.length > 1 ? `Części: ${group.partIndices.join(", ")}` : `Część: ${group.partIndices[0]}`}
              </p>
            </div>
          </button>
        );
      })}
    </div>
  );
}
