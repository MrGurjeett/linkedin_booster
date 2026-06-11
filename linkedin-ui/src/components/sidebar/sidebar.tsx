"use client"

import Link from "next/link"
import { useEffect, useState } from "react"
import {
  LayoutDashboard,
  Megaphone,
  Users,
  UserCircle,
  ScrollText,
  Settings,
  Shield,
  Briefcase
} from "lucide-react"
import { getCurrentUser } from "../../services/auth"

export default function Sidebar() {
  const [isAdmin, setIsAdmin] = useState(false)

  useEffect(() => {
    const token = localStorage.getItem("token")
    if (!token) return

    getCurrentUser()
      .then((u) => setIsAdmin(!!u.is_admin))
      .catch(() => setIsAdmin(false))
  }, [])

  return (
    <div className="h-screen w-64 bg-gray-900 text-white p-6">

      <div className="mb-10">
        <h1 className="text-2xl font-bold">BoostLink</h1>
        <p className="text-[11px] text-slate-300 mt-1 leading-snug">
          AI LinkedIn Outreach & Growth Engine
        </p>
      </div>

      <nav className="space-y-6">

        <Link href="/dashboard" className="flex items-center gap-3 hover:text-blue-400">
          <LayoutDashboard size={18} />
          Dashboard
        </Link>

        <Link href="/campaigns" className="flex items-center gap-3 hover:text-blue-400">
          <Megaphone size={18} />
          Campaigns
        </Link>

        <Link href="/leads" className="flex items-center gap-3 hover:text-blue-400">
          <Users size={18} />
          Leads
        </Link>

        <Link href="/accounts" className="flex items-center gap-3 hover:text-blue-400">
          <UserCircle size={18} />
          Accounts
        </Link>

        <Link href="/linkedin-accounts" className="flex items-center gap-3 hover:text-blue-400">
          <Briefcase size={18} />
          LinkedIn Accounts
        </Link>

        <Link href="/logs" className="flex items-center gap-3 hover:text-blue-400">
          <ScrollText size={18} />
          Logs
        </Link>

        <Link href="/settings" className="flex items-center gap-3 hover:text-blue-400">
          <Settings size={18} />
          Settings
        </Link>

        {isAdmin && (
          <Link href="/admin/users" className="flex items-center gap-3 hover:text-blue-400">
            <Shield size={18} />
            Admin Panel
          </Link>
        )}

        {isAdmin && (
          <Link href="/admin/limits" className="flex items-center gap-3 hover:text-blue-400">
            <Shield size={18} />
            Safety Limits
          </Link>
        )}

      </nav>

    </div>
  )
}