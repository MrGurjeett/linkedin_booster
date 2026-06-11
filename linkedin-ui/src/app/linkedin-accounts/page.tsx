"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import toast from "react-hot-toast"
import Sidebar from "../../components/sidebar/sidebar"
import Navbar from "../../components/navbar/navbar"
import {
  connectLinkedInWithCookie,
  deleteLinkedInAccount,
  getLinkedInAccounts,
  reconnectLinkedInWithCookie,
  startRemoteLogin,
  getProxies,
  setLinkedInConnectionState,
  useLinkedInConnectionState,
  type LinkedInAccount,
  type ProxyItem,
} from "../../services/linkedinAccounts"
import { authGuard } from "../../utils/authGuard"
import { Plus, Trash2, Loader2, RefreshCcw } from "lucide-react"

export default function LinkedInAccountsPage() {
  const router = useRouter()

  const [accounts, setAccounts] = useState<LinkedInAccount[]>([])
  const [proxies, setProxies] = useState<ProxyItem[]>([])
  const [loading, setLoading] = useState(true)
  const connectionState = useLinkedInConnectionState()
  const [linkedinEmail, setLinkedinEmail] = useState("")
  const [liAtCookie, setLiAtCookie] = useState("")
  const [proxyId, setProxyId] = useState<string>("")

  const loadAccounts = async () => {
    try {
      const data = await getLinkedInAccounts()
      setAccounts(Array.isArray(data) ? data : [])
    } catch {
      setAccounts([])
      toast.error("Failed to load LinkedIn accounts")
    } finally {
      setLoading(false)
    }
  }

  const loadProxies = async () => {
    try {
      const list = await getProxies()
      setProxies(Array.isArray(list) ? list.filter((p) => (p.status || "").toLowerCase() === "active") : [])
    } catch {
      setProxies([])
    }
  }

  useEffect(() => {
    const token = authGuard(router)
    if (!token) return
    void loadAccounts()
    void loadProxies()
  }, [router])

  const handleConnect = async () => {
    if (!liAtCookie.trim()) {
      toast.error("li_at cookie is required")
      return
    }

    try {
      await connectLinkedInWithCookie({
        li_at: liAtCookie.trim(),
        linkedin_email: linkedinEmail.trim() || undefined,
        proxy_id: proxyId ? Number(proxyId) : undefined,
      })
      toast.success("LinkedIn account connected successfully")
      setLinkedinEmail("")
      setLiAtCookie("")
      setProxyId("")
      await loadAccounts()
    } catch (err) {
      toast.error("LinkedIn login failed. Please verify cookie.")
    }
  }

  const handleRemoteLogin = async () => {
    if (!linkedinEmail.trim()) {
      toast.error("LinkedIn email is required")
      return
    }

    setLinkedInConnectionState({ status: "connecting" })
    try {
      const response = await startRemoteLogin({
        linkedin_email: linkedinEmail.trim(),
        proxy_id: proxyId ? Number(proxyId) : undefined,
      })
      const ws = new WebSocket(response.ws_url)

      ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data) as { event?: string; message?: string }
          if (payload.event === "status" && payload.message) {
            toast(payload.message)
          }
          if (payload.event === "success") {
            toast.success("LinkedIn Connected Successfully")
            setLinkedinEmail("")
            setProxyId("")
            void loadAccounts()
            setLinkedInConnectionState({ status: "success" })
          }
          if (payload.event === "error") {
            toast.error(payload.message || "LinkedIn remote login failed")
            setLinkedInConnectionState({ status: "error" })
          }
        } catch {
          // Ignore malformed websocket payloads
        }
      }

      ws.onerror = () => {
        toast.error("WebSocket connection failed")
        setLinkedInConnectionState({ status: "error" })
      }

      ws.onclose = () => {
        // Connection closed
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to start remote login"
      toast.error(message)
      setLinkedInConnectionState({ status: "error" })
    }
  }

  const handleDelete = async (id: number) => {
    try {
      await deleteLinkedInAccount(id)
      toast.success("LinkedIn account deleted")
      await loadAccounts()
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to delete LinkedIn account"
      toast.error(message)
    }
  }

  const handleReconnect = async (account: LinkedInAccount) => {
    if (!liAtCookie.trim()) {
      toast.error("Paste a fresh li_at cookie in the form above first")
      return
    }

    setLinkedInConnectionState({ status: "connecting" })
    try {
      await reconnectLinkedInWithCookie(account.id, {
        li_at: liAtCookie.trim(),
        linkedin_email: account.linkedin_email || account.email,
        proxy_id: account.proxy_id ?? (proxyId ? Number(proxyId) : undefined),
      })
      toast.success("LinkedIn account reconnected successfully")
      await loadAccounts()
      setLinkedInConnectionState({ status: "success" })
    } catch (err) {
      toast.error("LinkedIn login failed. Please verify cookie.")
      setLinkedInConnectionState({ status: "error" })
    }
  }

  const statusBadgeClass = (statusValue: string) => {
    const normalized = (statusValue || "").toLowerCase()
    if (normalized === "connected") {
      return "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400"
    }
    if (normalized === "expired" || normalized === "error") {
      return "bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400"
    }
    return "bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400"
  }

  useEffect(() => {
    if (connectionState.status === "success") {
      setLinkedInConnectionState({ status: "idle" })
      return
    }
    if (connectionState.status === "error") {
      setLinkedInConnectionState({ status: "idle" })
    }
  }, [connectionState])

  return (
    <div className="flex h-screen bg-slate-50 dark:bg-slate-950 overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        <Navbar />
        <main className="flex-1 overflow-y-auto p-6 lg:p-8 space-y-6">
          <div>
            <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100">LinkedIn Accounts</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
              Connect and manage LinkedIn sessions used by automation campaigns.
            </p>
          </div>

          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-4">
            <h2 className="text-lg font-semibold text-slate-800 dark:text-slate-100">Connect LinkedIn Account</h2>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Open LinkedIn in a secure browser window to log in. Your session will be saved automatically.
            </p>
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">LinkedIn Email</label>
                <input
                  type="email"
                  value={linkedinEmail}
                  onChange={(e) => setLinkedinEmail(e.target.value)}
                  placeholder="your.email@linkedin.com"
                  className="w-full h-10 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">Proxy <span className="font-normal text-slate-400">(optional)</span></label>
                <select
                  value={proxyId}
                  onChange={(e) => setProxyId(e.target.value)}
                  className="w-full h-10 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
                >
                  <option value="">No Proxy</option>
                  {proxies.map((proxy) => (
                    <option key={proxy.id} value={String(proxy.id)}>
                      {proxy.host}:{proxy.port} ({proxy.type})
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <button
              onClick={handleRemoteLogin}
              disabled={connectionState.status === "connecting"}
              className="inline-flex items-center gap-2 h-10 px-4 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:opacity-60 text-white text-sm font-medium"
            >
              {connectionState.status === "connecting" ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />}
              Connect LinkedIn
            </button>
          </div>

          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-4">
            <h2 className="text-lg font-semibold text-slate-800 dark:text-slate-100">Advanced: Connect Using Cookie</h2>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              For advanced users: Open LinkedIn in your browser → DevTools → Application → Cookies → linkedin.com → copy the <strong>li_at</strong> value and paste it below.
            </p>
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">LinkedIn Email <span className="font-normal text-slate-400">(optional)</span></label>
                <input
                  type="email"
                  value={linkedinEmail}
                  onChange={(e) => setLinkedinEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full h-10 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">li_at Cookie</label>
                <textarea
                  value={liAtCookie}
                  onChange={(e) => setLiAtCookie(e.target.value)}
                  placeholder="Paste your li_at cookie value here…"
                  rows={3}
                  className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm font-mono resize-none focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">Proxy</label>
                <select
                  value={proxyId}
                  onChange={(e) => setProxyId(e.target.value)}
                  className="w-full h-10 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="">Select Proxy (optional)</option>
                  {proxies.map((proxy) => (
                    <option key={proxy.id} value={String(proxy.id)}>
                      {proxy.host}:{proxy.port} ({proxy.type})
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <button
              onClick={handleConnect}
              disabled={connectionState.status === "connecting"}
              className="inline-flex items-center gap-2 h-10 px-4 rounded-lg bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-sm font-medium"
            >
              {connectionState.status === "connecting" ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />}
              Connect Using Cookie
            </button>
          </div>

          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
              <h2 className="font-semibold text-slate-800 dark:text-slate-100">Connected Accounts</h2>
              <span className="text-xs text-slate-500 dark:text-slate-400">{accounts.length} total</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800">
                    <th className="px-5 py-3 text-left text-xs uppercase tracking-wide text-slate-500">Email</th>
                    <th className="px-5 py-3 text-left text-xs uppercase tracking-wide text-slate-500">Status</th>
                    <th className="px-5 py-3 text-right text-xs uppercase tracking-wide text-slate-500">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {loading ? (
                    <tr>
                      <td colSpan={3} className="px-5 py-8 text-center text-slate-500">Loading accounts...</td>
                    </tr>
                  ) : accounts.length === 0 ? (
                    <tr>
                      <td colSpan={3} className="px-5 py-8 text-center text-slate-500">No LinkedIn accounts connected.</td>
                    </tr>
                  ) : (
                    accounts.map((account) => (
                      <tr key={account.id} className="border-b border-slate-100 dark:border-slate-800">
                        <td className="px-5 py-4 text-slate-800 dark:text-slate-100">{account.email}</td>
                        <td className="px-5 py-4">
                          <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold ${statusBadgeClass(account.status)}`}>
                            {account.status}
                          </span>
                        </td>
                        <td className="px-5 py-4 text-right space-x-2">
                          <button
                            onClick={() => handleReconnect(account)}
                            disabled={connectionState.status === "connecting"}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-50 hover:bg-blue-100 dark:bg-blue-900/20 dark:hover:bg-blue-900/40 text-blue-700 dark:text-blue-300 disabled:opacity-60"
                          >
                            {connectionState.status === "connecting" ? <Loader2 size={13} className="animate-spin" /> : <RefreshCcw size={13} />}
                            Reconnect
                          </button>
                          <button
                            onClick={() => handleDelete(account.id)}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-red-50 hover:bg-red-100 dark:bg-red-900/20 dark:hover:bg-red-900/40 text-red-600 dark:text-red-400"
                          >
                            <Trash2 size={13} />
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
