"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import Sidebar from "../../components/sidebar/sidebar"
import Navbar from "../../components/navbar/navbar"
import { getSettings, saveSettings } from "../../services/settings"
import { Key, Gauge, Server, Timer, Pencil, Save, X, CheckCircle2, Eye, ThumbsUp, MessageCircle } from "lucide-react"

export default function Settings() {
  const router = useRouter()
  const [apiKey, setApiKey] = useState("")
  const [connectionLimit, setConnectionLimit] = useState("")
  const [messageLimit, setMessageLimit] = useState("")
  const [profileVisitLimit, setProfileVisitLimit] = useState("")
  const [likeLimit, setLikeLimit] = useState("")
  const [commentLimit, setCommentLimit] = useState("")
  const [proxy, setProxy] = useState("")
  const [actionDelay, setActionDelay] = useState("")
  const [editing, setEditing] = useState(true)
  const [savedConfig, setSavedConfig] = useState<Record<string, string> | null>(null)
  const [saving, setSaving] = useState(false)

  const fetchSettings = async () => {
    try {
      const data = await getSettings()
      setApiKey(data.openai_api_key || "")
      setConnectionLimit(String(data.daily_connection_limit || ""))
      setMessageLimit(String(data.daily_message_limit || ""))
      setProfileVisitLimit(String(data.daily_profile_visit_limit || ""))
      setLikeLimit(String(data.daily_like_limit || ""))
      setCommentLimit(String(data.daily_comment_limit || ""))
      setProxy(data.proxy_server || "")
      setActionDelay(String(data.action_delay_seconds || ""))

      const hasSettings = data.openai_api_key || data.daily_connection_limit || data.daily_message_limit || data.proxy_server || data.action_delay_seconds
      if (hasSettings) {
        setSavedConfig({
          openai_api_key: data.openai_api_key || "",
          daily_connection_limit: String(data.daily_connection_limit || ""),
          daily_message_limit: String(data.daily_message_limit || ""),
          daily_profile_visit_limit: String(data.daily_profile_visit_limit || ""),
          daily_like_limit: String(data.daily_like_limit || ""),
          daily_comment_limit: String(data.daily_comment_limit || ""),
          proxy_server: data.proxy_server || "",
          action_delay_seconds: String(data.action_delay_seconds || ""),
        })
        setEditing(false)
      }
    } catch {
      // settings not available yet
    }
  }

  const handleSave = async () => {
    setSaving(true)
    await saveSettings({
      openai_api_key: apiKey,
      daily_connection_limit: Number(connectionLimit) || 20,
      daily_message_limit: Number(messageLimit) || 40,
      daily_profile_visit_limit: Number(profileVisitLimit) || 60,
      daily_like_limit: Number(likeLimit) || 50,
      daily_comment_limit: Number(commentLimit) || 20,
      proxy_server: proxy,
      action_delay_seconds: Number(actionDelay) || 20,
    })
    await fetchSettings()
    setSaving(false)
  }

  useEffect(() => {
    const token = localStorage.getItem("token")
    if (!token) {
      router.push("/login")
      return
    }
    fetchSettings()
  }, [])

  const configItems = savedConfig ? [
    { icon: Key,           label: "OpenAI / Azure API Key",     value: savedConfig.openai_api_key ? "••••••••••••••••" : "Not set", color: "bg-violet-100 dark:bg-violet-900/30 text-violet-600 dark:text-violet-400" },
    { icon: Gauge,         label: "Daily Connection Limit",     value: savedConfig.daily_connection_limit || "20",             color: "bg-blue-100 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400" },
    { icon: Gauge,         label: "Daily Message Limit",        value: savedConfig.daily_message_limit || "40",               color: "bg-emerald-100 dark:bg-emerald-900/30 text-emerald-600 dark:text-emerald-400" },
    { icon: Eye,           label: "Daily Profile Visit Limit",  value: savedConfig.daily_profile_visit_limit || "60",         color: "bg-purple-100 dark:bg-purple-900/30 text-purple-600 dark:text-purple-400" },
    { icon: ThumbsUp,      label: "Daily Like Limit",           value: savedConfig.daily_like_limit || "50",                  color: "bg-pink-100 dark:bg-pink-900/30 text-pink-600 dark:text-pink-400" },
    { icon: MessageCircle, label: "Daily Comment Limit",        value: savedConfig.daily_comment_limit || "20",               color: "bg-orange-100 dark:bg-orange-900/30 text-orange-600 dark:text-orange-400" },
    { icon: Server,        label: "Proxy Server",               value: savedConfig.proxy_server || "Not configured",          color: "bg-amber-100 dark:bg-amber-900/30 text-amber-600 dark:text-amber-400" },
    { icon: Timer,         label: "Action Delay (seconds)",     value: savedConfig.action_delay_seconds || "20",              color: "bg-rose-100 dark:bg-rose-900/30 text-rose-600 dark:text-rose-400" },
  ] : []

  return (
    <div className="flex h-screen bg-slate-50 dark:bg-slate-950 overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        <Navbar />
        <main className="flex-1 overflow-y-auto p-6 lg:p-8">
          {/* Page Header */}
          <div className="flex items-center justify-between mb-8">
            <div>
              <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">Settings</h1>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">Configure your automation parameters and API credentials</p>
            </div>
            {!editing && savedConfig && (
              <button
                onClick={() => setEditing(true)}
                className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-xl transition-colors"
              >
                <Pencil className="w-4 h-4" />
                Edit Settings
              </button>
            )}
          </div>

          {!editing && savedConfig ? (
            /* View Mode */
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {configItems.map((item) => {
                const Icon = item.icon
                return (
                  <div key={item.label} className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
                    <div className="flex items-start gap-3">
                      <div className={`p-2 rounded-lg ${item.color}`}>
                        <Icon className="w-4 h-4" />
                      </div>
                      <div className="min-w-0">
                        <p className="text-xs font-medium text-slate-500 dark:text-slate-400 uppercase tracking-wide">{item.label}</p>
                        <p className="mt-1 text-sm font-semibold text-slate-900 dark:text-slate-100 truncate">{item.value}</p>
                      </div>
                    </div>
                  </div>
                )
              })}
              <div className="sm:col-span-2 lg:col-span-3 flex items-center gap-2 px-5 py-3 bg-emerald-50 dark:bg-emerald-900/20 border border-emerald-200 dark:border-emerald-800 rounded-2xl text-emerald-700 dark:text-emerald-400 text-sm font-medium">
                <CheckCircle2 className="w-4 h-4" />
                Configuration saved and active
              </div>
            </div>
          ) : (
            /* Edit Mode */
            <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm max-w-2xl">
              <div className="p-6 border-b border-slate-100 dark:border-slate-800">
                <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">Automation Configuration</h2>
                <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">Update your API credentials and rate limits</p>
              </div>
              <div className="p-6 space-y-5">
                {/* API Key */}
                <div>
                  <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                    <span className="inline-flex items-center gap-1.5"><Key className="w-3.5 h-3.5" /> OpenAI / Azure API Key</span>
                  </label>
                  <input
                    type="password"
                    placeholder="sk-••••••••••••••••••••••••••••"
                    value={apiKey}
                    onChange={(e) => setApiKey(e.target.value)}
                    className="w-full px-3 py-2.5 text-sm bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition"
                  />
                  <p className="mt-1 text-xs text-slate-400">Used for AI-powered message generation</p>
                </div>

                {/* Rate Limits */}
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                      <span className="inline-flex items-center gap-1.5"><Gauge className="w-3.5 h-3.5" /> Daily Connection Limit</span>
                    </label>
                    <input
                      type="number"
                      placeholder="20"
                      value={connectionLimit}
                      onChange={(e) => setConnectionLimit(e.target.value)}
                      className="w-full px-3 py-2.5 text-sm bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                      <span className="inline-flex items-center gap-1.5"><Gauge className="w-3.5 h-3.5" /> Daily Message Limit</span>
                    </label>
                    <input
                      type="number"
                      placeholder="40"
                      value={messageLimit}
                      onChange={(e) => setMessageLimit(e.target.value)}
                      className="w-full px-3 py-2.5 text-sm bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                      <span className="inline-flex items-center gap-1.5"><Eye className="w-3.5 h-3.5" /> Daily Profile Visit Limit</span>
                    </label>
                    <input
                      type="number"
                      placeholder="60"
                      value={profileVisitLimit}
                      onChange={(e) => setProfileVisitLimit(e.target.value)}
                      className="w-full px-3 py-2.5 text-sm bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                      <span className="inline-flex items-center gap-1.5"><ThumbsUp className="w-3.5 h-3.5" /> Daily Like Limit</span>
                    </label>
                    <input
                      type="number"
                      placeholder="50"
                      value={likeLimit}
                      onChange={(e) => setLikeLimit(e.target.value)}
                      className="w-full px-3 py-2.5 text-sm bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                      <span className="inline-flex items-center gap-1.5"><MessageCircle className="w-3.5 h-3.5" /> Daily Comment Limit</span>
                    </label>
                    <input
                      type="number"
                      placeholder="20"
                      value={commentLimit}
                      onChange={(e) => setCommentLimit(e.target.value)}
                      className="w-full px-3 py-2.5 text-sm bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition"
                    />
                  </div>
                </div>

                {/* Proxy & Delay */}
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                      <span className="inline-flex items-center gap-1.5"><Server className="w-3.5 h-3.5" /> Proxy Server</span>
                    </label>
                    <input
                      type="text"
                      placeholder="ip:port"
                      value={proxy}
                      onChange={(e) => setProxy(e.target.value)}
                      className="w-full px-3 py-2.5 text-sm bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                      <span className="inline-flex items-center gap-1.5"><Timer className="w-3.5 h-3.5" /> Action Delay (secs)</span>
                    </label>
                    <input
                      type="number"
                      placeholder="20"
                      value={actionDelay}
                      onChange={(e) => setActionDelay(e.target.value)}
                      className="w-full px-3 py-2.5 text-sm bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition"
                    />
                  </div>
                </div>
              </div>

              <div className="px-6 py-4 border-t border-slate-100 dark:border-slate-800 flex items-center gap-3">
                <button
                  onClick={handleSave}
                  disabled={saving}
                  className="inline-flex items-center gap-2 px-5 py-2.5 bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-sm font-medium rounded-xl transition-colors"
                >
                  <Save className="w-4 h-4" />
                  {saving ? "Saving..." : "Save Settings"}
                </button>
                {savedConfig && (
                  <button
                    onClick={() => setEditing(false)}
                    className="inline-flex items-center gap-2 px-5 py-2.5 border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300 text-sm font-medium rounded-xl transition-colors"
                  >
                    <X className="w-4 h-4" />
                    Cancel
                  </button>
                )}
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  )
}