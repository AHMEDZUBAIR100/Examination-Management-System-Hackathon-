import React from "react";

export default function BackgroundWatermark() {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 flex items-center justify-center overflow-hidden select-none"
    >
      {/* Soft atmospheric ambient aura */}
      <div className="absolute h-[650px] w-[650px] rounded-full bg-blue-300/15 blur-3xl" />

      {/* Primary Centered ExamCore Emblem Watermark */}
      <div className="relative flex flex-col items-center justify-center">
        <svg
          className="h-[520px] w-[520px] text-[#1E3A8A] opacity-[0.09] transition-opacity"
          viewBox="0 0 24 24"
          fill="currentColor"
          stroke="currentColor"
          strokeWidth="1.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          {/* Outer Heraldic Shield with subtle fill */}
          <path
            d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"
            fillOpacity="0.25"
          />

          {/* Concentric Inner Shield Ring */}
          <path
            d="M12 19.8s6.2-3.1 6.2-7.8V6.2L12 3.8 5.8 6.2V12c0 4.7 6.2 7.8 6.2 7.8z"
            fill="none"
            strokeWidth="0.8"
            strokeDasharray="1.5 1.5"
          />

          {/* Crisp Central Security Checkmark */}
          <path
            d="m9 12 2 2 4-4"
            fill="none"
            strokeWidth="2"
          />
        </svg>

        {/* Brand Mark Text */}
        <span className="mt-2 text-2xl font-black uppercase tracking-[0.4em] text-[#1E3A8A] opacity-[0.08]">
          ExamCore
        </span>
      </div>
    </div>
  );
}
