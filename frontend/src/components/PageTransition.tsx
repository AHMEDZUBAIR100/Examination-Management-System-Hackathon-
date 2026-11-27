"use client";

import React from "react";
import { usePathname } from "next/navigation";

/** Wraps route content with a key-triggered morph animation on pathname changes. */
export default function PageTransition({
  children,
}: {
  children: React.ReactNode;
}) {
  const pathname = usePathname();

  return (
    <div
      key={pathname}
      className="page-morph-container relative z-10 flex min-h-full flex-1 flex-col"
    >
      {children}
    </div>
  );
}
