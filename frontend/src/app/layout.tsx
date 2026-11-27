import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import BackgroundWatermark from "@/components/BackgroundWatermark";
import PageTransition from "@/components/PageTransition";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "ExamCore | Secure Examination Management System",
  description:
    "Institutional online examination platform with stratified difficulty balancing, failure-resilient offline sync, and cryptographic result verification.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col bg-[#F0F6FF] text-slate-900 relative">
        <BackgroundWatermark />
        <PageTransition>{children}</PageTransition>
      </body>
    </html>
  );
}
