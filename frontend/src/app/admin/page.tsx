"use client";

import React, { useEffect, useState } from "react";
import Navbar from "@/components/Navbar";
import { api } from "@/lib/api";
import { User, UserRole } from "@/lib/types";
import {
  Users,
  UserPlus,
  Search,
  Shield,
  CheckCircle2,
  XCircle,
  X,
  Loader2,
  Trash2,
} from "lucide-react";

export default function AdminPortalPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState<string>("");
  const [error, setError] = useState<string | null>(null);

  // Create Modal
  const [showCreate, setShowCreate] = useState(false);
  const [newEmail, setNewEmail] = useState("");
  const [newName, setNewName] = useState("");
  const [newRole, setNewRole] = useState<UserRole>("candidate");
  const [newPassword, setNewPassword] = useState("Password123!");
  const [creating, setCreating] = useState(false);

  const loadUsers = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getUsers(roleFilter || undefined, search || undefined);
      setUsers(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load users");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    const init = async () => {
      try {
        const data = await api.getUsers(roleFilter || undefined, search || undefined);
        if (active) setUsers(data);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Failed to load users");
      } finally {
        if (active) setLoading(false);
      }
    };
    void init();
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [roleFilter]);

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    setError(null);
    try {
      await api.createUser({
        email: newEmail,
        full_name: newName,
        role: newRole,
        password: newPassword,
        is_active: true,
      });
      setShowCreate(false);
      setNewEmail("");
      setNewName("");
      setNewPassword("Password123!");
      await loadUsers();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create user");
    } finally {
      setCreating(false);
    }
  };

  const handleRoleChange = async (userId: string, role: UserRole) => {
    try {
      const updated = await api.updateUser(userId, { role });
      setUsers((prev) => prev.map((u) => (u.id === userId ? updated : u)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update role");
    }
  };

  const handleToggleActive = async (user: User) => {
    try {
      const updated = await api.updateUser(user.id, { is_active: !user.is_active });
      setUsers((prev) => prev.map((u) => (u.id === user.id ? updated : u)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to toggle user status");
    }
  };

  const handleDeleteUser = async (userId: string) => {
    if (!confirm("Delete this user account? This action cannot be undone.")) return;
    try {
      await api.deleteUser(userId);
      setUsers((prev) => prev.filter((u) => u.id !== userId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete user");
    }
  };

  const filteredUsers = users.filter((u) => {
    if (!search.trim()) return true;
    const s = search.toLowerCase();
    return u.full_name.toLowerCase().includes(s) || u.email.toLowerCase().includes(s);
  });

  const stats = {
    total: users.length,
    admins: users.filter((u) => u.role === "admin").length,
    examiners: users.filter((u) => u.role === "examiner").length,
    candidates: users.filter((u) => u.role === "candidate").length,
  };

  return (
    <div className="min-h-screen bg-transparent">
      <Navbar />

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              Administrator User Governance
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Manage institutional accounts, assign RBAC roles, and control platform access.
            </p>
          </div>
          <button
            onClick={() => setShowCreate(true)}
            className="inline-flex items-center gap-2 rounded-lg bg-[#1E3A8A] px-4 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-blue-800 transition-colors"
          >
            <UserPlus className="h-4 w-4" />
            Create User
          </button>
        </div>

        {/* Summary Cards */}
        <div className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
          <div className="rounded-xl border border-blue-200 bg-blue-50/80 p-4">
            <p className="text-xs font-medium uppercase tracking-wider text-blue-700">
              Total Accounts
            </p>
            <p className="mt-2 text-2xl font-bold text-slate-900">{stats.total}</p>
          </div>
          <div className="rounded-xl border border-sky-200 bg-sky-50/80 p-4">
            <p className="text-xs font-medium uppercase tracking-wider text-sky-700">
              Administrators
            </p>
            <p className="mt-2 text-2xl font-bold text-sky-900">{stats.admins}</p>
          </div>
          <div className="rounded-xl border border-indigo-200 bg-indigo-50/80 p-4">
            <p className="text-xs font-medium uppercase tracking-wider text-[#1E3A8A]">
              Examiners
            </p>
            <p className="mt-2 text-2xl font-bold text-[#1E3A8A]">{stats.examiners}</p>
          </div>
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/80 p-4">
            <p className="text-xs font-medium uppercase tracking-wider text-emerald-700">
              Candidates
            </p>
            <p className="mt-2 text-2xl font-bold text-emerald-700">{stats.candidates}</p>
          </div>
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </div>
        )}

        {/* Filters */}
        <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative flex-1 max-w-md">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-blue-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by name or email..."
              className="w-full rounded-lg border border-blue-200 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 focus:border-[#1E3A8A] focus:outline-none"
            />
          </div>
          <div className="flex items-center gap-2">
            <select
              value={roleFilter}
              onChange={(e) => {
                setLoading(true);
                setRoleFilter(e.target.value);
              }}
              className="rounded-lg border border-blue-200 bg-white px-3 py-2 text-sm text-slate-700 focus:border-[#1E3A8A] focus:outline-none"
            >
              <option value="">All Roles</option>
              <option value="admin">Admin</option>
              <option value="examiner">Examiner</option>
              <option value="candidate">Candidate</option>
            </select>
          </div>
        </div>

        {/* Users Table */}
        <div className="mt-4 overflow-hidden rounded-xl border border-blue-200 bg-white shadow-xs">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-blue-100">
              <thead className="bg-blue-50/80">
                <tr>
                  <th className="px-6 py-3.5 text-left text-xs font-semibold uppercase tracking-wider text-blue-900">
                    User
                  </th>
                  <th className="px-6 py-3.5 text-left text-xs font-semibold uppercase tracking-wider text-blue-900">
                    Role
                  </th>
                  <th className="px-6 py-3.5 text-left text-xs font-semibold uppercase tracking-wider text-blue-900">
                    Status
                  </th>
                  <th className="px-6 py-3.5 text-right text-xs font-semibold uppercase tracking-wider text-blue-900">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-blue-50">
                {loading ? (
                  <tr>
                    <td colSpan={4} className="px-6 py-12 text-center text-sm text-slate-500">
                      <Loader2 className="mx-auto h-6 w-6 animate-spin text-[#1E3A8A]" />
                    </td>
                  </tr>
                ) : filteredUsers.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="px-6 py-12 text-center text-sm text-slate-500">
                      <Users className="mx-auto h-8 w-8 text-blue-200" />
                      <p className="mt-2">No user accounts match your filter.</p>
                    </td>
                  </tr>
                ) : (
                  filteredUsers.map((u) => (
                    <tr key={u.id} className="hover:bg-blue-50/40">
                      <td className="px-6 py-4">
                        <p className="text-sm font-semibold text-slate-900">{u.full_name}</p>
                        <p className="text-xs text-slate-500">{u.email}</p>
                      </td>
                      <td className="px-6 py-4">
                        <div className="inline-flex items-center gap-1.5">
                          <Shield className="h-3.5 w-3.5 text-blue-400" />
                          <select
                            value={u.role}
                            onChange={(e) =>
                              handleRoleChange(u.id, e.target.value as UserRole)
                            }
                            className="rounded-md border border-blue-200 bg-blue-50/40 px-2.5 py-1 text-xs font-semibold capitalize text-slate-700 focus:border-[#1E3A8A] focus:outline-none"
                          >
                            <option value="admin">admin</option>
                            <option value="examiner">examiner</option>
                            <option value="candidate">candidate</option>
                          </select>
                        </div>
                      </td>
                      <td className="px-6 py-4">
                        <button
                          onClick={() => handleToggleActive(u)}
                          className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold transition-colors ${
                            u.is_active
                              ? "bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100"
                              : "bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100"
                          }`}
                        >
                          {u.is_active ? (
                            <>
                              <CheckCircle2 className="h-3.5 w-3.5" /> Active
                            </>
                          ) : (
                            <>
                              <XCircle className="h-3.5 w-3.5" /> Deactivated
                            </>
                          )}
                        </button>
                      </td>
                      <td className="px-6 py-4 text-right">
                        <button
                          onClick={() => handleDeleteUser(u.id)}
                          className="inline-flex items-center gap-1 rounded-md p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 transition-colors"
                          title="Delete User"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </main>

      {/* Create User Modal */}
      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-2xl border border-blue-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-900">Create New Account</h2>
              <button
                onClick={() => setShowCreate(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-blue-50"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleCreateUser} className="mt-4 space-y-4">
              <div>
                <label className="block text-sm font-medium text-slate-700">Full Name</label>
                <input
                  type="text"
                  required
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="Prof. Charles Xavier"
                  className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/30 px-3 py-2 text-sm focus:border-[#1E3A8A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">Email</label>
                <input
                  type="email"
                  required
                  value={newEmail}
                  onChange={(e) => setNewEmail(e.target.value)}
                  placeholder="user@exam.edu"
                  className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/30 px-3 py-2 text-sm focus:border-[#1E3A8A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">Role</label>
                <select
                  value={newRole}
                  onChange={(e) => setNewRole(e.target.value as UserRole)}
                  className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/30 px-3 py-2 text-sm focus:border-[#1E3A8A] focus:bg-white focus:outline-none"
                >
                  <option value="candidate">Candidate</option>
                  <option value="examiner">Examiner</option>
                  <option value="admin">Administrator</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700">
                  Initial Password
                </label>
                <input
                  type="text"
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-blue-200 bg-blue-50/30 px-3 py-2 text-sm focus:border-[#1E3A8A] focus:bg-white focus:outline-none"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="rounded-lg border border-blue-200 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-blue-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="inline-flex items-center gap-2 rounded-lg bg-[#1E3A8A] px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
                >
                  {creating && <Loader2 className="h-4 w-4 animate-spin" />}
                  Create Account
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
