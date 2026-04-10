"use client";
import { useState } from "react";
import { ChevronLeft, ChevronRight, Download } from "lucide-react";

interface AssemblyStep {
  stepNumber: number;
  title: string;
  description: string;
  partIndices: number[];
  partRoles: Record<string, string>;
  contextPartIndices: number[];
  svgData: string;
}

interface AssemblyCarouselProps {
  steps: AssemblyStep[];
  onStepChange?: (step: AssemblyStep) => void;
  loading?: boolean;
}

export default function AssemblyCarousel({
  steps,
  onStepChange,
  loading = false,
}: AssemblyCarouselProps) {
  const [current, setCurrent] = useState(0);

  const goTo = (idx: number) => {
    const clamped = Math.max(0, Math.min(idx, steps.length - 1));
    setCurrent(clamped);
    onStepChange?.(steps[clamped]);
  };

  const exportPDF = async () => {
    const { jsPDF } = await import("jspdf");
    const doc = new jsPDF({ orientation: "portrait", unit: "mm", format: "a4" });
    const pageW = 210;
    const pageH = 297;

    doc.setFont("helvetica", "bold");
    doc.setFontSize(20);
    doc.text("Instrukcja montażu", pageW / 2, 20, { align: "center" });
    doc.setFontSize(10);
    doc.setFont("helvetica", "normal");
    doc.text(`Wygenerowano: ${new Date().toLocaleDateString("pl-PL")}`, pageW / 2, 28, { align: "center" });

    steps.forEach((step, i) => {
      doc.addPage();
      doc.setFont("helvetica", "bold");
      doc.setFontSize(14);
      doc.text(`Krok ${step.stepNumber}: ${step.title}`, 15, 20);

      doc.setFont("helvetica", "normal");
      doc.setFontSize(11);
      const descLines = doc.splitTextToSize(step.description, pageW - 30);
      doc.text(descLines, 15, 32);

      // Parts list
      let y = 32 + descLines.length * 5 + 6;
      doc.setFont("helvetica", "bold");
      doc.setFontSize(10);
      doc.text("Użyte części:", 15, y);
      y += 6;
      doc.setFont("helvetica", "normal");
      step.partIndices.forEach((pi) => {
        const role = step.partRoles[String(pi)] || `Część ${pi}`;
        doc.text(`• Część ${pi}: ${role}`, 18, y);
        y += 5;
      });

      // SVG as image (basic: render SVG to canvas via browser or skip)
      // For now we embed step number visually
      doc.setDrawColor(200, 190, 170);
      doc.rect(15, y + 4, pageW - 30, 80);
      doc.setFontSize(36);
      doc.setTextColor(220, 200, 160);
      doc.text(String(step.stepNumber), pageW / 2, y + 52, { align: "center" });
      doc.setTextColor(0, 0, 0);
    });

    doc.save("instrukcja-montazu.pdf");
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center p-8 text-center" style={{ height: 400 }}>
        <div className="animate-spin w-10 h-10 border-2 rounded-full mb-4"
             style={{ borderColor: "var(--accent)", borderTopColor: "transparent" }} />
        <p style={{ color: "var(--text-secondary)" }}>Generowanie instrukcji AI...</p>
      </div>
    );
  }

  if (!steps || steps.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center p-8 text-center" style={{ height: 300 }}>
        <p className="text-4xl mb-4">📋</p>
        <p className="font-semibold mb-1" style={{ color: "var(--text-primary)" }}>
          Brak instrukcji montażu
        </p>
        <p className="text-sm" style={{ color: "var(--text-muted)" }}>
          Kliknij &ldquo;Generuj instrukcję AI&rdquo; poniżej
        </p>
      </div>
    );
  }

  const step = steps[current];

  return (
    <div className="flex flex-col h-full">
      {/* Progress indicator */}
      <div className="flex items-center gap-1 px-4 pt-4 pb-2 overflow-x-auto" style={{ minHeight: 36 }}>
        {steps.map((_, i) => (
          <button
            key={i}
            onClick={() => goTo(i)}
            style={{
              height: 6,
              minWidth: i === current ? 24 : 8,
              borderRadius: 3,
              background: i === current ? "var(--accent)" : i < current ? "rgba(212,168,67,0.4)" : "var(--border)",
              transition: "all 0.3s ease",
              border: "none",
              cursor: "pointer",
            }}
          />
        ))}
        <span className="ml-2 text-xs whitespace-nowrap" style={{ color: "var(--text-muted)" }}>
          {current + 1} / {steps.length}
        </span>
      </div>

      {/* Step content */}
      <div className="flex-1 overflow-auto p-4 animate-fade-in" key={current}>
        {/* SVG Drawing */}
        <div
          className="w-full rounded-xl mb-4 overflow-hidden flex items-center justify-center"
          style={{ background: "#F5F3EF", minHeight: 200, maxHeight: 260 }}
          dangerouslySetInnerHTML={{ __html: step.svgData }}
        />

        {/* Step info */}
        <div className="mb-4">
          <div className="flex items-center gap-2 mb-2">
            <span
              className="text-xs font-black px-2 py-0.5 rounded"
              style={{ background: "var(--accent)", color: "#0F0E0D" }}
            >
              KROK {step.stepNumber}
            </span>
          </div>
          <h3 className="font-bold text-base mb-2" style={{ color: "var(--text-primary)" }}>
            {step.title}
          </h3>
          <p className="text-sm leading-relaxed" style={{ color: "var(--text-secondary)" }}>
            {step.description}
          </p>
        </div>

        {/* Parts list */}
        <div className="card p-3">
          <p className="text-xs font-bold mb-2 uppercase tracking-wider" style={{ color: "var(--text-muted)" }}>
            Użyte części
          </p>
          <div className="flex flex-col gap-1.5">
            {step.partIndices.map((pi) => (
              <div key={pi} className="flex items-center gap-2">
                <span
                  className="font-black text-sm w-7 h-7 rounded flex items-center justify-center flex-shrink-0"
                  style={{ background: "rgba(212,168,67,0.15)", color: "var(--accent)" }}
                >
                  {pi}
                </span>
                <span className="text-sm" style={{ color: "var(--text-secondary)" }}>
                  {step.partRoles[String(pi)] || `Część ${pi}`}
                </span>
              </div>
            ))}
            {step.contextPartIndices.length > 0 && (
              <p className="text-xs mt-1" style={{ color: "var(--text-muted)" }}>
                Kontekst (już zmontowane): {step.contextPartIndices.join(", ")}
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Navigation */}
      <div className="flex items-center justify-between p-4 border-t" style={{ borderColor: "var(--border)" }}>
        <button
          id="step-prev-btn"
          onClick={() => goTo(current - 1)}
          disabled={current === 0}
          className="btn-secondary flex items-center gap-2"
          style={{ opacity: current === 0 ? 0.3 : 1 }}
        >
          <ChevronLeft size={16} /> Poprzedni
        </button>

        <button
          id="export-pdf-btn"
          onClick={exportPDF}
          className="flex items-center gap-2 text-xs px-3 py-2 rounded-lg"
          style={{ color: "var(--text-muted)", border: "1px solid var(--border)", background: "none", cursor: "pointer" }}
        >
          <Download size={14} /> PDF
        </button>

        <button
          id="step-next-btn"
          onClick={() => goTo(current + 1)}
          disabled={current === steps.length - 1}
          className="btn-secondary flex items-center gap-2"
          style={{ opacity: current === steps.length - 1 ? 0.3 : 1 }}
        >
          Następny <ChevronRight size={16} />
        </button>
      </div>
    </div>
  );
}
