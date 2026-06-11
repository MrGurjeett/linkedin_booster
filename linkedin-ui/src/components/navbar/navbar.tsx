"use client"

import Link from "next/link"
import { useRouter } from "next/navigation"
import { useState, useEffect, useRef } from "react"
import { Bell, Search, Moon, Sun, LogOut, ChevronDown, User, Settings, Shield } from "lucide-react"
import { cn } from "@/lib/utils"
import { getCurrentUser, logout } from "../../services/auth"
import { getNotifications, markNotificationsRead, type NotificationItem } from "../../services/notifications"
import toast from "react-hot-toast"

export default function Navbar() {
  const router = useRouter()
  const [dark, setDark] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const [notifOpen, setNotifOpen] = useState(false)
  const [displayName, setDisplayName] = useState("User")
  const [email, setEmail] = useState("")
  const [isAdmin, setIsAdmin] = useState(false)
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const menuRef = useRef<HTMLDivElement | null>(null)
  const notifRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    try {
      const stored = localStorage.getItem("theme")
      if (stored === "dark") setDark(true)
    } catch {}

    try {
      const rawUser = localStorage.getItem("user")
      if (rawUser) {
        const parsed = JSON.parse(rawUser) as { name?: string; email?: string }
        if (parsed.name) setDisplayName(parsed.name)
        if (parsed.email) setEmail(parsed.email)
      }
    } catch {}

    const token = localStorage.getItem("token")
    if (token) {
      getCurrentUser()
        .then((user) => {
          setEmail(user.email)
          setDisplayName((prev) => prev === "User" ? user.email : prev)
          setIsAdmin(!!user.is_admin)
        })
        .catch(() => {
          setIsAdmin(false)
        })

      getNotifications()
        .then((items) => setNotifications(Array.isArray(items) ? items : []))
        .catch(() => {
          setNotifications([])
          toast.error("Failed to load notifications")
        })
    }

    const handleClickOutside = (event: MouseEvent) => {
      const target = event.target as Node
      if (menuRef.current && !menuRef.current.contains(target)) {
        setMenuOpen(false)
      }
      if (notifRef.current && !notifRef.current.contains(target)) {
        setNotifOpen(false)
      }
    }

    document.addEventListener("mousedown", handleClickOutside)
    return () => document.removeEventListener("mousedown", handleClickOutside)
  }, [])

  const toggleDark = () => {
    const next = !dark
    setDark(next)
    if (next) {
      document.documentElement.classList.add("dark")
      try { localStorage.setItem("theme", "dark") } catch {}
    } else {
      document.documentElement.classList.remove("dark")
      try { localStorage.setItem("theme", "light") } catch {}
    }
  }

  const unreadCount = notifications.filter((n) => !n.is_read).length

  const onToggleNotifications = async () => {
    const next = !notifOpen
    setNotifOpen(next)
    setMenuOpen(false)

    if (next) {
      const unreadIds = notifications.filter((n) => !n.is_read).map((n) => n.id)
      if (unreadIds.length) {
        try {
          await markNotificationsRead(unreadIds)
          setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })))
        } catch {
          toast.error("Failed to mark notifications as read")
        }
      }
    }
  }

  const logoutUser = async () => {
    try {
      await logout()
      router.replace("/login")
    } catch {
      toast.error("Failed to logout")
    }
  }

  return (
    <header className="sticky top-0 z-20 flex items-center h-16 border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-6 gap-4 shrink-0 shadow-sm">
      {/* Search */}
      <div className="relative flex-1 max-w-sm hidden sm:block">
        <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" />
        <input
          type="search"
          placeholder="Search..."
          className="w-full h-9 pl-9 pr-4 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-700 dark:text-slate-300 placeholder-slate-400 outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
        />
      </div>

      <div className="flex items-center gap-1.5 ml-auto">
        {/* Dark mode toggle */}
        <button
          onClick={toggleDark}
          className="flex items-center justify-center w-9 h-9 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500 dark:text-slate-400 transition-colors"
          aria-label="Toggle dark mode"
        >
          {dark ? <Sun size={17} /> : <Moon size={17} />}
        </button>

        {/* Notifications */}
        <div className="relative" ref={notifRef}>
          <button
            onClick={() => {
              void onToggleNotifications()
            }}
            className="relative flex items-center justify-center w-9 h-9 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500 dark:text-slate-400 transition-colors"
          >
            <Bell size={17} />
            {unreadCount > 0 && (
              <span className="absolute -top-0.5 -right-0.5 min-w-[16px] h-4 px-1 rounded-full bg-blue-600 text-white text-[10px] leading-4 text-center font-semibold">
                {unreadCount}
              </span>
            )}
          </button>

          {notifOpen && (
            <div className="absolute right-0 mt-2 w-72 bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 shadow-xl overflow-hidden z-50">
              <div className="px-4 py-3 border-b border-slate-100 dark:border-slate-700">
                <p className="text-sm font-semibold text-slate-800 dark:text-slate-100">Notifications</p>
              </div>
              <div className="max-h-72 overflow-y-auto">
                {notifications.length === 0 ? (
                  <p className="px-4 py-4 text-sm text-slate-500 dark:text-slate-400">No notifications</p>
                ) : notifications.map((n) => (
                  <div key={n.id} className="px-4 py-3 border-b border-slate-100 dark:border-slate-700 last:border-b-0">
                    <p className="text-sm text-slate-700 dark:text-slate-200">{n.message}</p>
                    <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">{n.type}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Divider */}
        <div className="w-px h-6 bg-slate-200 dark:bg-slate-700 mx-1" />

        {/* Profile dropdown */}
        <div className="relative" ref={menuRef}>
          <button
            onClick={() => {
              setMenuOpen(!menuOpen)
              setNotifOpen(false)
            }}
            className="flex items-center gap-2 h-9 px-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          >
            <div className="flex items-center justify-center w-7 h-7 rounded-full bg-gradient-to-br from-blue-500 to-blue-700 text-white text-xs font-bold shrink-0">
              {displayName?.charAt(0)?.toUpperCase() || "U"}
            </div>
            <span className="text-sm font-medium text-slate-700 dark:text-slate-200 hidden sm:block">
              {displayName || email || "User"}
            </span>
            <ChevronDown
              size={14}
              className={cn(
                "text-slate-400 hidden sm:block transition-transform duration-200",
                menuOpen && "rotate-180"
              )}
            />
          </button>

          {menuOpen && (
            <div className="absolute right-0 mt-2 w-52 bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 shadow-xl overflow-hidden z-50">
              <div className="px-4 py-3 border-b border-slate-100 dark:border-slate-700">
                <p className="text-sm font-semibold text-slate-800 dark:text-slate-100">
                  {displayName || "User"}
                </p>
                <p className="text-xs text-slate-500 dark:text-slate-400 truncate mt-0.5">
                  {email || "No email"}
                </p>
              </div>
              <div className="py-1">
                <Link
                  href="/profile"
                  className="flex items-center gap-2.5 w-full px-4 py-2.5 text-sm text-slate-700 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-700/30 transition-colors"
                >
                  <User size={15} />
                  Profile
                </Link>

                <Link
                  href="/settings"
                  className="flex items-center gap-2.5 w-full px-4 py-2.5 text-sm text-slate-700 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-700/30 transition-colors"
                >
                  <Settings size={15} />
                  Settings
                </Link>

                {isAdmin && (
                  <Link
                    href="/admin"
                    className="flex items-center gap-2.5 w-full px-4 py-2.5 text-sm text-slate-700 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-700/30 transition-colors"
                  >
                    <Shield size={15} />
                    Admin Panel
                  </Link>
                )}

                <button
                  onClick={() => { void logoutUser() }}
                  className="flex items-center gap-2.5 w-full px-4 py-2.5 text-sm text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20 transition-colors"
                >
                  <LogOut size={15} />
                  Logout
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}