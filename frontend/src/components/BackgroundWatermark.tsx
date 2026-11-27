import React from "react";

export default function BackgroundWatermark() {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 -z-10 flex items-center justify-center overflow-hidden select-none"
    >
      {/* Soft atmospheric ambient aura */}
      <div className="absolute h-[700px] w-[700px] rounded-full bg-gradient-to-tr from-blue-400/5 via-sky-300/5 to-transparent blur-3xl" />

      {/* Primary Centered ExamCore Emblem Watermark */}
      <svg
        className="h-[520px] w-[520px] -rotate-3 text-[#1E3A8A] opacity-[0.035]"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        {/* Outer Heraldic Shield */}
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />

        {/* Concentric Inner Shield Ring */}
        <path
          d="M12 19.8s6.2-3.1 6.2-7.8V6.2L12 3.8 5.8 6.2V12c0 4.7 6.2 7.8 6.2 7.8z"
          strokeWidth="0.75"
          strokeDasharray="1.2 1.2"
        />

        {/* Crisp Central Security Checkmark */}
        <path d="m9 12 2 2 4-4" strokeWidth="1.6" />
      </svg>
    </div>
  );
}
