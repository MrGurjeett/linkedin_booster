"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import Sidebar from "../../components/sidebar/sidebar"
import Navbar from "../../components/navbar/navbar"
import { RemoteBrowserLogin } from "../../components/RemoteBrowserLogin"
import {
  getAccounts,
  createAccount,
  disconnectAccount,
  reconnectAccount,
  checkSessionValidity,
  Account,
  SessionCheckResult,
} from "../../services/accounts"
import { Plus, Wifi, WifiOff, UserCircle2, X, RefreshCw, Clock } from "lucide-react"

export default function Accounts() {
  const router = useRouter()
  const [accounts, setAccounts] = useState<Account[]>([])
  const [email, setEmail] = useState("")
  const [dailyLimit, setDailyLimit] = useState(100)
  const [showForm, setShowForm] = useState(false)
  const [showBrowserLogin, setShowBrowserLogin] = useState(false)
  const [selectedAccountId, setSelectedAccountId] = useState<number | null>(null)
  const [checkingSession, setCheckingSession] = useState<Set<number>>(new Set())
  const [sessionCheckResults, setSessionCheckResults] = useState<Map<number, SessionCheckResult>>(new Map())

  const fetchAccounts = async () => {
    const data = await getAccounts()
    setAccounts(data)
  }

  const handleConnectLinkedIn = async () => {
    try {
      // Create account with email and daily limit
      const newAccount = await createAccount({ email, daily_limit: dailyLimit })
      
      // Immediately trigger browser login for the new account
      setSelectedAccountId(newAccount.id)
      setShowBrowserLogin(true)
      
      // Clear form but keep it visible while login happens
      setEmail("")
      setDailyLimit(100)
    } catch (error) {
      console.error("[Accounts] Failed to create account:", error)
      // Don't close form on error so user can retry
    }
  }

  const handleDisconnect = async (id: number) => {
    await disconnectAccount(id)
    fetchAccounts()
  }

  const handleReconnect = (id: number) => {
    setSelectedAccountId(id)
    setShowBrowserLogin(true)
  }

  const handleCheckSession = async (id: number) => {
    try {
      setCheckingSession(prev => new Set([...prev, id]))
      const result = await checkSessionValidity(id)
      setSessionCheckResults(prev => new Map([...prev, [id, result]]))
    } catch (error) {
      console.error("[Accounts] Session check error:", error)
      setSessionCheckResults(prev => new Map([...prev, [id, {
        ok: false,
        valid: false,
        expired: true,
        detail: "Error checking session",
        status: "error" as const,
        last_checked: new Date().toISOString()
      }]]))
    } finally {
      setCheckingSession(prev => {
        const newSet = new Set(prev)
        newSet.delete(id)
        return newSet
      })
    }
  }

  const handleBrowserLoginSuccess = (sessionPath: string, accountData: any) => {
    console.log("[Accounts] Login successful:", sessionPath, accountData)
    setShowBrowserLogin(false)
    setShowForm(false)
    fetchAccounts()
  }

  const formatConnectedDate = (dateString?: string) => {
    if (!dateString) return "Never"
    try {
      const date = new Date(dateString)
      return date.toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit"
      })
    } catch {
      return "Invalid date"
    }
  }

  const getAccountStatus = (account: Account) => {
    // Check if we have a recent session check result
    const checkResult = sessionCheckResults.get(account.id)
    if (checkResult) {
      if (checkResult.valid) {
        return { state: "connected", label: "Connected" }
      } else if (checkResult.expired) {
        return { state: "expired", label: "Session Expired" }
      } else {
        return { state: "error", label: "Error" }
      }
    }

    // Fall back to account.status for initial display
    if (account.session_path && (account.status === "connected" || account.status === "active")) {
      return { state: "connected", label: "Connected" }
    } else if (account.status === "session_expired") {
      return { state: "expired", label: "Session Expired" }
    }
    return { state: "disconnected", label: "Disconnected" }
  }

  useEffect(() => {
    const token = localStorage.getItem("token")
    if (!token) {
      router.push("/login")
      return
    }
    fetchAccounts()
  }, [])

  return (
    <div className="flex h-screen bg-slate-50 dark:bg-slate-950 overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        <Navbar />
        <main className="flex-1 overflow-y-auto p-6 lg:p-8">

          {/* Page header */}
          <div className="flex items-start justify-between mb-8">
            <div>
              <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100">LinkedIn Accounts</h1>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
                Connect your LinkedIn accounts for automation. Sessions are securely stored and reused.
              </p>
            </div>
            <button
              onClick={() => setShowForm(!showForm)}
              className="flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium transition-colors"
            >
              {showForm ? <X size={15} /> : <Plus size={15} />}
              {showForm ? "Cancel" : "Connect LinkedIn"}
            </button>
          </div>

          {/* Connect LinkedIn form */}
          {showForm && (
            <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm mb-6">
              <div className="flex items-center gap-2 mb-5">
                <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-blue-100 dark:bg-blue-900/40">
                  <UserCircle2 size={16} className="text-blue-600 dark:text-blue-400" />
                </div>
                <h2 className="font-semibold text-slate-800 dark:text-slate-100">Connect LinkedIn Account</h2>
              </div>
              <div className="space-y-4">
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  We'll open a secure login window where you can authenticate with LinkedIn.
                  Your session will be saved and reused for all automations.
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div className="sm:col-span-2">
                    <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1.5">LinkedIn Email (optional)</label>
                    <input
                      type="email"
                      placeholder="your@email.com"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      className="w-full h-9 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-700 dark:text-slate-300 outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1.5">Daily Limit</label>
                    <input
                      type="number"
                      placeholder="100"
                      value={dailyLimit}
                      onChange={(e) => setDailyLimit(Number(e.target.value))}
                      className="w-full h-9 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-700 dark:text-slate-300 outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                    />
                  </div>
                </div>
                <div className="flex justify-end gap-3 pt-2">
                  <button
                    onClick={() => setShowForm(false)}
                    className="px-4 py-2 rounded-lg border border-slate-300 dark:border-slate-600 bg-slate-50 dark:bg-slate-800 text-slate-700 dark:text-slate-300 text-sm font-medium hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors"
                  >
                    Cancel
                  </button>
                  <button
                    onClick={handleConnectLinkedIn}
                    className="flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium transition-colors"
                  >
                    <UserCircle2 size={14} />
                    Start LinkedIn Login
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Accounts Table */}
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
              <h2 className="font-semibold text-slate-800 dark:text-slate-100">Connected Accounts</h2>
              <span className="text-xs text-slate-500 dark:text-slate-400">
                {accounts.filter(a => a.status === "active" || a.status === "connected").length} active · {accounts.length} total
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800">
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Account Email</th>
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Status</th>
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Connected</th>
                    <th className="px-5 py-3.5 text-right text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Daily Limit</th>
                    <th className="px-5 py-3.5 text-right text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {accounts.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-5 py-10 text-center text-slate-400 dark:text-slate-500 text-sm">
                        No accounts connected. Add your first LinkedIn account above.
                      </td>
                    </tr>
                  ) : accounts.map((a: Account) => {
                    const statusInfo = getAccountStatus(a)
                    const isConnected = statusInfo.state === "connected"
                    const isExpired = statusInfo.state === "expired"
                    
                    return (
                      <tr key={a.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors">
                        <td className="px-5 py-4">
                          <div className="flex items-center gap-3">
                            <div className="flex items-center justify-center w-8 h-8 rounded-full bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-400 text-xs font-bold">
                              {a.email?.charAt(0).toUpperCase()}
                            </div>
                            <span className="font-medium text-slate-800 dark:text-slate-100">{a.email}</span>
                          </div>
                        </td>
                        <td className="px-5 py-4">
                          <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold uppercase tracking-wide ${
                            isConnected
                              ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400"
                              : isExpired
                              ? "bg-yellow-100 text-yellow-700 dark:bg-yellow-900/30 dark:text-yellow-400"
                              : "bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400"
                          }`}>
                            {isConnected ? <Wifi size={11} /> : isExpired ? <Clock size={11} /> : <WifiOff size={11} />}
                            {statusInfo.label}
                          </span>
                        </td>
                        <td className="px-5 py-4">
                          <span className="text-xs text-slate-600 dark:text-slate-400">
                            {a.connected_at ? formatConnectedDate(a.connected_at) : "—"}
                          </span>
                        </td>
                        <td className="px-5 py-4 text-right font-medium text-slate-700 dark:text-slate-300 tabular-nums">
                          {a.daily_limit}
                        </td>
                        <td className="px-5 py-4">
                          <div className="flex justify-end gap-2">
                            {isConnected && (
                              <button
                                onClick={() => handleCheckSession(a.id)}
                                disabled={checkingSession.has(a.id)}
                                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 transition-colors disabled:opacity-50"
                              >
                                <RefreshCw size={13} className={checkingSession.has(a.id) ? "animate-spin" : ""} />
                                {checkingSession.has(a.id) ? "Checking..." : "Check"}
                              </button>
                            )}
                            {isConnected ? (
                              <button
                                onClick={() => handleDisconnect(a.id)}
                                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-red-50 hover:bg-red-100 dark:bg-red-900/20 dark:hover:bg-red-900/40 text-red-600 dark:text-red-400 transition-colors"
                              >
                                <WifiOff size={13} />
                                Disconnect
                              </button>
                            ) : (
                              <button
                                onClick={() => handleReconnect(a.id)}
                                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-50 hover:bg-blue-100 dark:bg-blue-900/20 dark:hover:bg-blue-900/40 text-blue-600 dark:text-blue-400 transition-colors"
                              >
                                <Wifi size={13} />
                                {isExpired ? "Reconnect" : "Connect"}
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </div>

        </main>
      </div>

      {/* Remote Browser Login Modal */}
      {selectedAccountId && (
        <RemoteBrowserLogin
          isOpen={showBrowserLogin}
          onClose={() => setShowBrowserLogin(false)}
          onSuccess={handleBrowserLoginSuccess}
          accountId={selectedAccountId}
          vncServerUrl="http://localhost:6080/vnc.html"
        />
      )}
    </div>
  )
}