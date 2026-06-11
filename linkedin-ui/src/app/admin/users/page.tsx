"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import toast from "react-hot-toast"
import Sidebar from "../../../components/sidebar/sidebar"
import Navbar from "../../../components/navbar/navbar"
import { authGuard } from "../../../utils/authGuard"
import { getCurrentUser } from "../../../services/auth"
import {
  getAdminUsers,
  approveAdminUser,
  enableAdminUser,
  disableAdminUser,
  deleteAdminUser,
  type AdminUser,
} from "../../../services/admin"

export default function AdminUsersPage() {
  const router = useRouter()
  const [users, setUsers] = useState<AdminUser[]>([])
  const [loading, setLoading] = useState(true)

  const loadUsers = async () => {
    try {
      const list = await getAdminUsers()
      setUsers(Array.isArray(list) ? list : [])
    } catch {
      setUsers([])
      toast.error("Failed to load users")
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    const token = authGuard(router)
    if (!token) return

    getCurrentUser()
      .then((u) => {
        if (!u.is_admin) {
          router.replace("/dashboard")
          return
        }
        void loadUsers()
      })
      .catch(() => router.replace("/dashboard"))
  }, [router])

  const onApprove = async (userId: number) => {
    try {
      await approveAdminUser(userId)
      toast.success("User approved")
      await loadUsers()
    } catch {
      toast.error("Failed to approve user")
    }
  }

  const onDisable = async (userId: number) => {
    try {
      await disableAdminUser(userId)
      toast.success("User disabled")
      await loadUsers()
    } catch {
      toast.error("Failed to disable user")
    }
  }

  const onEnable = async (userId: number) => {
    try {
      await enableAdminUser(userId)
      toast.success("User enabled")
      await loadUsers()
    } catch {
      toast.error("Failed to enable user")
    }
  }

  const onDelete = async (userId: number, email: string) => {
    const confirmed = window.confirm(`Delete user ${email}? This action cannot be undone.`)
    if (!confirmed) return
    try {
      await deleteAdminUser(userId)
      toast.success("User deleted")
      await loadUsers()
    } catch {
      toast.error("Failed to delete user")
    }
  }

  return (
    <div className="flex h-screen bg-slate-50 dark:bg-slate-950 overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        <Navbar />
        <main className="flex-1 overflow-y-auto p-6 lg:p-8">
          <div className="mb-6">
            <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100">Admin Panel - Users</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">Approve and manage platform users.</p>
          </div>

          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800">
                    <th className="px-5 py-3 text-left text-xs uppercase tracking-wide text-slate-500">Email</th>
                    <th className="px-5 py-3 text-left text-xs uppercase tracking-wide text-slate-500">Approved</th>
                    <th className="px-5 py-3 text-left text-xs uppercase tracking-wide text-slate-500">Active</th>
                    <th className="px-5 py-3 text-right text-xs uppercase tracking-wide text-slate-500">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {loading ? (
                    <tr>
                      <td colSpan={4} className="px-5 py-8 text-center text-slate-500">Loading users...</td>
                    </tr>
                  ) : users.length === 0 ? (
                    <tr>
                      <td colSpan={4} className="px-5 py-8 text-center text-slate-500">No users found.</td>
                    </tr>
                  ) : (
                    users.map((u) => (
                      <tr key={u.id} className="border-b border-slate-100 dark:border-slate-800">
                        <td className="px-5 py-4 text-slate-800 dark:text-slate-100">{u.email}</td>
                        <td className="px-5 py-4">{u.is_approved ? "Yes" : "No"}</td>
                        <td className="px-5 py-4">{u.is_active ? "Yes" : "No"}</td>
                        <td className="px-5 py-4 text-right space-x-2">
                          {!u.is_approved && (
                            <button
                              onClick={() => onApprove(u.id)}
                              className="px-3 py-1.5 rounded-lg text-xs font-medium bg-emerald-50 hover:bg-emerald-100 text-emerald-700"
                            >
                              Approve
                            </button>
                          )}
                          {u.is_active ? (
                            <button
                              onClick={() => onDisable(u.id)}
                              className="px-3 py-1.5 rounded-lg text-xs font-medium bg-red-50 hover:bg-red-100 text-red-700"
                            >
                              Disable
                            </button>
                          ) : (
                            <button
                              onClick={() => onEnable(u.id)}
                              className="px-3 py-1.5 rounded-lg text-xs font-medium bg-emerald-50 hover:bg-emerald-100 text-emerald-700"
                            >
                              Enable
                            </button>
                          )}
                          <button
                            onClick={() => onDelete(u.id, u.email)}
                            className="px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-100 hover:bg-slate-200 text-slate-700"
                          >
                            Delete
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
      </div>
    </div>
  )
}
