"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  ShieldCheck,
  LogOut,
  LayoutDashboard,
  BookOpen,
  FileUp,
  Users,
  BadgeCheck,
  Menu,
  X,
  LogIn,
} from "lucide-react";
import { clearAuth, getStoredUser } from "@/lib/api";
import { User } from "@/lib/types";

export default function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const syncUser = async () => {
      await Promise.resolve();
      setUser(getStoredUser());
      setMobileOpen(false);
    };
    syncUser();
  }, [pathname]);

  const handleLogout = () => {
    clearAuth();
    setMobileOpen(false);
    router.push("/login");
  };

  const navLinks =
    user?.role === "admin"
      ? [
          { href: "/admin", label: "User Administration", icon: Users },
          { href: "/examiner", label: "Examiner View", icon: LayoutDashboard },
        ]
      : user?.role === "examiner"
      ? [
          { href: "/examiner", label: "Examinations", icon: LayoutDashboard },
          { href: "/examiner/questions", label: "Question Bank", icon: BookOpen },
          { href: "/examiner/import", label: "Bulk Import", icon: FileUp },
        ]
      : user?.role === "candidate"
      ? [{ href: "/candidate", label: "My Examinations", icon: LayoutDashboard }]
      : [];

  return (
    <header className="sticky top-0 z-40 border-b-2 border-blue-950 bg-gradient-to-b from-[#23459e] to-[#1E3A8A] text-white shadow-md">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <div className="flex items-center gap-6 lg:gap-8">
          <Link href="/" className="flex items-center gap-2.5 group">
            <div className="badge-3d flex h-9 w-9 items-center justify-center rounded-lg bg-white/15 text-white ring-1 ring-white/30 shadow-xs transition-transform group-hover:scale-105">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <span className="text-base font-bold tracking-tight text-white drop-shadow-xs">
                ExamCore
              </span>
              <span className="ml-2 hidden rounded bg-blue-950/80 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-blue-200 ring-1 ring-blue-400/30 sm:inline-block shadow-inner">
                Institutional
              </span>
            </div>
          </Link>

          {navLinks.length > 0 && (
            <nav className="hidden md:flex items-center gap-1.5">
              {navLinks.map((link) => {
                const Icon = link.icon;
                const active =
                  pathname === link.href ||
                  (link.href !== "/" &&
                    link.href !== "/examiner" &&
                    pathname.startsWith(link.href));
                return (
                  <Link
                    key={link.href}
                    href={link.href}
                    className={`flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium transition-all ${
                      active
                        ? "btn-3d-secondary !text-[#1E3A8A] font-bold"
                        : "text-blue-100 hover:bg-white/10 hover:text-white"
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                    {link.label}
                  </Link>
                );
              })}
            </nav>
          )}
        </div>

        <div className="flex items-center gap-2 sm:gap-3">
          <Link
            href="/verify"
            className={`hidden sm:inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-all ${
              pathname.startsWith("/verify")
                ? "btn-3d-secondary !text-[#1E3A8A] font-bold"
                : "badge-3d bg-white/10 text-white hover:bg-white/20 hover:-translate-y-0.5"
            }`}
          >
            <BadgeCheck className="h-4 w-4 text-emerald-300" />
            Verify Credential
          </Link>

          {user ? (
            <div className="flex items-center gap-2 sm:gap-3">
              <div className="hidden text-right sm:block">
                <p className="text-sm font-semibold text-white leading-none">
                  {user.full_name}
                </p>
                <p className="mt-1 text-xs font-medium uppercase tracking-wider text-blue-200">
                  {user.role}
                </p>
              </div>
              <button
                onClick={handleLogout}
                className="badge-3d inline-flex items-center gap-1.5 rounded-lg bg-white/10 px-3 py-1.5 text-sm font-medium text-white hover:bg-white hover:text-[#1E3A8A] transition-all hover:-translate-y-0.5 active:translate-y-0.5"
              >
                <LogOut className="h-4 w-4" />
                <span className="hidden sm:inline">Sign Out</span>
              </button>
            </div>
          ) : pathname !== "/login" ? (
            <Link
              href="/login"
              className="btn-3d-secondary inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-sm font-bold text-[#1E3A8A]"
            >
              <LogIn className="h-4 w-4 text-[#1E3A8A]" />
              Sign In
            </Link>
          ) : null}

          <button
            type="button"
            onClick={() => setMobileOpen((v) => !v)}
            aria-label="Toggle navigation menu"
            className="inline-flex items-center justify-center rounded-lg border border-white/25 bg-white/10 p-2 text-white hover:bg-white/20 md:hidden"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Mobile & Tablet Navigation Drawer */}
      {mobileOpen && (
        <div className="border-t border-blue-800 bg-[#172F73] px-4 py-3 md:hidden">
          {user && (
            <div className="mb-3 rounded-lg bg-blue-900/60 px-3 py-2">
              <p className="text-sm font-semibold text-white">{user.full_name}</p>
              <p className="text-xs font-medium uppercase tracking-wider text-blue-200">
                {user.role}
              </p>
            </div>
          )}
          <nav className="flex flex-col gap-1">
            {navLinks.map((link) => {
              const Icon = link.icon;
              const active =
                pathname === link.href ||
                (link.href !== "/" &&
                  link.href !== "/examiner" &&
                  pathname.startsWith(link.href));
              return (
                <Link
                  key={link.href}
                  href={link.href}
                  className={`flex items-center gap-2 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                    active
                      ? "bg-white text-[#1E3A8A] font-semibold"
                      : "text-blue-100 hover:bg-blue-800 hover:text-white"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {link.label}
                </Link>
              );
            })}
            <Link
              href="/verify"
              className={`flex items-center gap-2 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                pathname.startsWith("/verify")
                  ? "bg-white text-[#1E3A8A] font-semibold"
                  : "text-blue-100 hover:bg-blue-800 hover:text-white"
              }`}
            >
              <BadgeCheck className="h-4 w-4 text-emerald-300" />
              Verify Credential
            </Link>
          </nav>
        </div>
      )}
    </header>
  );
}
