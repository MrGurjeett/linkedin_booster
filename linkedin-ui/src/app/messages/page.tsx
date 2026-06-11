"use client"

import { useEffect } from "react"
import { useRouter } from "next/navigation"
import Sidebar from "../../components/sidebar/sidebar"
import Navbar from "../../components/navbar/navbar"
import { MessageSquare, Sparkles } from "lucide-react"

export default function MessagesPage() {
  const router = useRouter()

  useEffect(() => {
    const token = localStorage.getItem("token")
    if (!token) router.push("/login")
  }, [])

  return (
    <div className="flex h-screen bg-slate-50 dark:bg-slate-950 overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        <Navbar />
        <main className="flex-1 overflow-y-auto p-6 lg:p-8">
          <div className="mb-8">
            <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">Messages</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">Manage and review your automated LinkedIn messages</p>
          </div>

          <div className="flex flex-col items-center justify-center py-32 text-center">
            <div className="w-20 h-20 rounded-2xl bg-blue-100 dark:bg-blue-900/30 flex items-center justify-center mb-5">
              <MessageSquare className="w-10 h-10 text-blue-500" />
            </div>
            <h2 className="text-xl font-semibold text-slate-800 dark:text-slate-200 mb-2">Messages coming soon</h2>
            <p className="text-slate-500 dark:text-slate-400 max-w-sm text-sm leading-relaxed">
              View and manage all automated messages sent through your campaigns. Track replies, monitor delivery, and follow up with leads.
            </p>
            <div className="mt-6 inline-flex items-center gap-2 px-4 py-2 bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded-full text-blue-600 dark:text-blue-400 text-sm font-medium">
              <Sparkles className="w-3.5 h-3.5" />
              In development
            </div>
          </div>
        </main>
      </div>
    </div>
  )
}
