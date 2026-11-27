"use client";

import React, { useEffect, useRef, useState } from "react";
import { X, Eraser, PenTool, Trash2, FileText } from "lucide-react";

interface ScratchpadDrawerProps {
  attemptId: string;
  open: boolean;
  onClose: () => void;
}

export default function ScratchpadDrawer({
  attemptId,
  open,
  onClose,
}: ScratchpadDrawerProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [drawing, setDrawing] = useState(false);
  const [tool, setTool] = useState<"pen" | "eraser">("pen");
  const [color, setColor] = useState("#1E3A8A");
  const [lineWidth, setLineWidth] = useState(2);
  const [notes, setNotes] = useState("");

  const notesKey = `examcore_scratch_notes_${attemptId}`;
  const canvasKey = `examcore_scratch_canvas_${attemptId}`;

  useEffect(() => {
    const savedNotes = localStorage.getItem(notesKey);
    if (savedNotes) setNotes(savedNotes);
  }, [notesKey]);

  useEffect(() => {
    if (!open || !canvasRef.current) return;
    const canvas = canvasRef.current;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const savedImg = localStorage.getItem(canvasKey);
    if (savedImg) {
      const img = new Image();
      img.onload = () => {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(img, 0, 0);
      };
      img.src = savedImg;
    }
  }, [open, canvasKey]);

  const saveCanvas = () => {
    if (!canvasRef.current) return;
    try {
      localStorage.setItem(canvasKey, canvasRef.current.toDataURL("image/png"));
    } catch {
      // ignore quota
    }
  };

  const getCoords = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current!;
    const rect = canvas.getBoundingClientRect();
    return {
      x: ((e.clientX - rect.left) / rect.width) * canvas.width,
      y: ((e.clientY - rect.top) / rect.height) * canvas.height,
    };
  };

  const startDraw = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const { x, y } = getCoords(e);
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.strokeStyle = tool === "eraser" ? "#ffffff" : color;
    ctx.lineWidth = tool === "eraser" ? 16 : lineWidth;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    setDrawing(true);
  };

  const draw = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!drawing || !canvasRef.current) return;
    const ctx = canvasRef.current.getContext("2d");
    if (!ctx) return;
    const { x, y } = getCoords(e);
    ctx.lineTo(x, y);
    ctx.stroke();
  };

  const stopDraw = () => {
    if (!drawing) return;
    setDrawing(false);
    saveCanvas();
  };

  const clearCanvas = () => {
    if (!canvasRef.current) return;
    const ctx = canvasRef.current.getContext("2d");
    if (!ctx) return;
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, canvasRef.current.width, canvasRef.current.height);
    saveCanvas();
  };

  if (!open) return null;

  return (
    <div className="fixed inset-y-0 right-0 z-50 flex w-full max-w-md flex-col border-l border-slate-200 bg-white shadow-2xl">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
        <div className="flex items-center gap-2">
          <PenTool className="h-4 w-4 text-[#1E3A8A]" />
          <h3 className="text-sm font-bold text-slate-900">Digital Scratchpad</h3>
        </div>
        <button
          onClick={onClose}
          className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {/* Drawing Toolbar */}
        <div>
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => setTool("pen")}
                className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-semibold ${
                  tool === "pen"
                    ? "bg-[#1E3A8A] text-white"
                    : "bg-slate-100 text-slate-700"
                }`}
              >
                <PenTool className="h-3.5 w-3.5" /> Pen
              </button>
              <button
                type="button"
                onClick={() => setTool("eraser")}
                className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-semibold ${
                  tool === "eraser"
                    ? "bg-[#1E3A8A] text-white"
                    : "bg-slate-100 text-slate-700"
                }`}
              >
                <Eraser className="h-3.5 w-3.5" /> Eraser
              </button>
            </div>
            <div className="flex items-center gap-1.5">
              {["#1E3A8A", "#0F172A", "#059669", "#DC2626"].map((c) => (
                <button
                  key={c}
                  type="button"
                  onClick={() => {
                    setColor(c);
                    setTool("pen");
                  }}
                  style={{ backgroundColor: c }}
                  className={`h-5 w-5 rounded-full border-2 ${
                    color === c && tool === "pen"
                      ? "border-slate-900 scale-110"
                      : "border-white"
                  }`}
                />
              ))}
              <input
                type="range"
                min={1}
                max={6}
                value={lineWidth}
                onChange={(e) => setLineWidth(Number(e.target.value))}
                className="w-14 accent-[#1E3A8A]"
                title="Stroke Width"
              />
              <button
                type="button"
                onClick={clearCanvas}
                className="rounded p-1 text-slate-500 hover:bg-rose-50 hover:text-rose-600"
                title="Clear Canvas"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          </div>

          <canvas
            ref={canvasRef}
            width={400}
            height={280}
            onPointerDown={startDraw}
            onPointerMove={draw}
            onPointerUp={stopDraw}
            onPointerLeave={stopDraw}
            className="w-full cursor-crosshair rounded-lg border border-slate-300 bg-white touch-none"
          />
        </div>

        {/* Rough Text Notes */}
        <div>
          <label className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-700">
            <FileText className="h-3.5 w-3.5 text-[#1E3A8A]" />
            Rough Notes (Auto-saved locally)
          </label>
          <textarea
            rows={7}
            value={notes}
            onChange={(e) => {
              setNotes(e.target.value);
              localStorage.setItem(notesKey, e.target.value);
            }}
            placeholder="Write formulas, state diagrams, or rough outlines here..."
            className="w-full rounded-lg border border-slate-300 bg-slate-50 p-3 text-sm text-slate-900 focus:border-[#1E3A8A] focus:bg-white focus:outline-none"
          />
        </div>
      </div>
    </div>
  );
}
