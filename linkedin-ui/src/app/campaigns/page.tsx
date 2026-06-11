"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import Sidebar from "../../components/sidebar/sidebar"
import Navbar from "../../components/navbar/navbar"
import {
  getCampaigns,
  getCampaignProgress,
  createCampaign,
  startCampaign,
  stopCampaign,
  resumeCampaign,
  deleteCampaign,
  Campaign,
  CampaignProgress,
} from "../../services/campaigns"
import { Plus, Play, Square, RotateCcw, Trash2, Megaphone, ChevronDown, UserPlus, MessageSquare, Eye, ThumbsUp, MessageCircle, ShieldCheck, Save } from "lucide-react"
import { getSettings, saveSettings } from "../../services/settings"
import { authGuard } from "../../utils/authGuard"
import toast from "react-hot-toast"

// Which action-limit cards are shown per campaign type
const TYPE_ACTIONS: Record<string, Array<{ key: string; label: string; icon: React.ElementType; color: string }>> = {
  lead: [
    { key: "connection_limit", label: "Connection Limit", icon: UserPlus,      color: "text-blue-500" },
    { key: "message_limit",    label: "Message Limit",    icon: MessageSquare, color: "text-indigo-500" },
    { key: "like_limit",       label: "Like Limit",       icon: ThumbsUp,      color: "text-pink-500" },
    { key: "comment_limit",    label: "Comment Limit",    icon: MessageCircle, color: "text-orange-500" },
  ],
  warmup: [
    { key: "profile_visit_limit", label: "Profile Visit Limit", icon: Eye,           color: "text-purple-500" },
    { key: "like_limit",          label: "Like Limit",          icon: ThumbsUp,      color: "text-pink-500" },
    { key: "comment_limit",       label: "Comment Limit",       icon: MessageCircle, color: "text-orange-500" },
  ],
  standard: [
    { key: "connection_limit",    label: "Connection Limit",    icon: UserPlus,      color: "text-blue-500" },
    { key: "message_limit",       label: "Message Limit",       icon: MessageSquare, color: "text-indigo-500" },
    { key: "profile_visit_limit", label: "Profile Visit Limit", icon: Eye,           color: "text-purple-500" },
    { key: "like_limit",          label: "Like Limit",          icon: ThumbsUp,      color: "text-pink-500" },
    { key: "comment_limit",       label: "Comment Limit",       icon: MessageCircle, color: "text-orange-500" },
  ],
}

const DEFAULT_LIMITS: Record<string, number> = {
  connection_limit: 50,
  message_limit: 50,
  profile_visit_limit: 20,
  like_limit: 15,
  comment_limit: 5,
}

const DAILY_LIMIT_FIELDS: Array<{ key: string; label: string; icon: React.ElementType; color: string }> = [
  { key: "daily_connection_limit",    label: "Connections / Day",  icon: UserPlus,      color: "text-blue-500"   },
  { key: "daily_message_limit",       label: "Messages / Day",     icon: MessageSquare, color: "text-indigo-500" },
  { key: "daily_profile_visit_limit", label: "Profile Visits / Day", icon: Eye,           color: "text-purple-500" },
  { key: "daily_like_limit",          label: "Likes / Day",        icon: ThumbsUp,      color: "text-pink-500"   },
  { key: "daily_comment_limit",       label: "Comments / Day",     icon: MessageCircle, color: "text-orange-500" },
]

const DAILY_DEFAULTS: Record<string, number> = {
  daily_connection_limit:    20,
  daily_message_limit:       40,
  daily_profile_visit_limit: 60,
  daily_like_limit:          50,
  daily_comment_limit:       20,
}

function ProgressBar({ completed, limit, label }: { completed: number; limit: number; label: string }) {
  const pct = limit > 0 ? Math.min(100, Math.round((completed / limit) * 100)) : 0
  const color = pct >= 100 ? "bg-emerald-500" : pct >= 60 ? "bg-blue-500" : "bg-slate-400"
  return (
    <div className="flex items-center gap-2 min-w-[120px]">
      <div className="flex-1 h-1.5 bg-slate-100 dark:bg-slate-700 rounded-full overflow-hidden">
        <div className={`h-full rounded-full transition-all ${color}`} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-[11px] text-slate-500 dark:text-slate-400 tabular-nums whitespace-nowrap">
        {Math.min(completed, limit)}/{limit}
      </span>
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    running:   "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400",
    completed: "bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400",
    stopped:   "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400",
    paused:    "bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400",
    failed:    "bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400",
  }
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold uppercase tracking-wide ${map[status] ?? map.stopped}`}>
      {status || "idle"}
    </span>
  )
}

function TypeBadge({ type }: { type: string }) {
  const map: Record<string, string> = {
    lead:     "bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400",
    warmup:   "bg-purple-100 text-purple-700 dark:bg-purple-900/30 dark:text-purple-400",
    standard: "bg-teal-100 text-teal-700 dark:bg-teal-900/30 dark:text-teal-400",
  }
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold uppercase tracking-wide ${map[type] ?? map.standard}`}>
      {type}
    </span>
  )
}

export default function Campaigns() {
  const router = useRouter()
  const [campaigns, setCampaigns] = useState<Campaign[]>([])
  const [progressMap, setProgressMap] = useState<Record<number, CampaignProgress>>({})
  const [name, setName] = useState("")
  const [message, setMessage] = useState("")
  const [campaignType, setCampaignType] = useState("lead")
  const [limits, setLimits] = useState<Record<string, number>>(DEFAULT_LIMITS)
  const [loading, setLoading] = useState(true)
  const [dailyLimits, setDailyLimits] = useState<Record<string, number>>(DAILY_DEFAULTS)
  const [limitsOpen, setLimitsOpen] = useState(false)
  const [limitsSaving, setLimitsSaving] = useState(false)

  // ── localStorage draft persistence ────────────────────────────────────────
  const DRAFT_KEY = "campaign_form_draft"

  const saveDraft = (
    n: string, msg: string, type: string, lim: Record<string, number>
  ) => {
    localStorage.setItem(DRAFT_KEY, JSON.stringify({ name: n, message: msg, campaignType: type, limits: lim }))
  }

  const clearDraft = () => localStorage.removeItem(DRAFT_KEY)
  // ─────────────────────────────────────────────────────────────────────────

  useEffect(() => {
    const token = authGuard(router)
    if (!token) return

    // Restore draft from localStorage
    try {
      const raw = localStorage.getItem(DRAFT_KEY)
      if (raw) {
        const draft = JSON.parse(raw)
        if (draft.name)         setName(draft.name)
        if (draft.message)      setMessage(draft.message)
        if (draft.campaignType) setCampaignType(draft.campaignType)
        if (draft.limits)       setLimits({ ...DEFAULT_LIMITS, ...draft.limits })
      }
    } catch { /* ignore corrupted draft */ }

    fetchCampaigns()
    getSettings().then((s) => {
      setDailyLimits({
        daily_connection_limit:    Number(s.daily_connection_limit)    || DAILY_DEFAULTS.daily_connection_limit,
        daily_message_limit:       Number(s.daily_message_limit)       || DAILY_DEFAULTS.daily_message_limit,
        daily_profile_visit_limit: Number(s.daily_profile_visit_limit) || DAILY_DEFAULTS.daily_profile_visit_limit,
        daily_like_limit:          Number(s.daily_like_limit)          || DAILY_DEFAULTS.daily_like_limit,
        daily_comment_limit:       Number(s.daily_comment_limit)       || DAILY_DEFAULTS.daily_comment_limit,
      })
    }).catch(() => {})
  }, [])

  const fetchCampaigns = async () => {
    try {
      setLoading(true)
      const data = await getCampaigns()
      setCampaigns(Array.isArray(data) ? data : [])
      const progEntries: Record<number, CampaignProgress> = {}
      await Promise.allSettled(
        (Array.isArray(data) ? data : []).map(async (c: Campaign) => {
          try {
            progEntries[c.id] = await getCampaignProgress(c.id)
          } catch {
            // progress unavailable for this campaign
          }
        })
      )
      setProgressMap(progEntries)
    } catch {
      // campaigns not available
    } finally {
      setLoading(false)
    }
  }

  const handleCreate = async () => {
    if (!name.trim()) return
    try {
      await createCampaign({
        name,
        message,
        type: campaignType,
        connection_limit:    limits.connection_limit,
        message_limit:       limits.message_limit,
        profile_visit_limit: limits.profile_visit_limit,
        like_limit:          limits.like_limit,
        comment_limit:       limits.comment_limit,
      })
      toast.success("Campaign created")
      setName("")
      setMessage("")
      setCampaignType("lead")
      setLimits(DEFAULT_LIMITS)
      clearDraft()
      fetchCampaigns()
    } catch {
      toast.error("Failed to create campaign")
    }
  }

  const handleStart = async (id: number) => {
    try {
      await startCampaign(id)
      toast.success("Campaign started")
      fetchCampaigns()
    } catch {
      toast.error("Failed to start campaign")
    }
  }

  const handleStop = async (id: number) => {
    try {
      await stopCampaign(id)
      fetchCampaigns()
    } catch {
      toast.error("Failed to stop campaign")
    }
  }

  const handleResume = async (id: number) => {
    try {
      await resumeCampaign(id)
      fetchCampaigns()
    } catch {
      toast.error("Failed to resume campaign")
    }
  }

  const handleDelete = async (id: number) => {
    try {
      await deleteCampaign(id)
      fetchCampaigns()
    } catch {
      toast.error("Failed to delete campaign")
    }
  }

  const handleSaveDailyLimits = async () => {
    setLimitsSaving(true)
    try {
      await saveSettings(dailyLimits)
    } catch {
      // best-effort
    }
    setLimitsSaving(false)
  }

  const visibleActions = TYPE_ACTIONS[campaignType] ?? TYPE_ACTIONS.standard

  return (
    <div className="flex h-screen bg-slate-50 dark:bg-slate-950 overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        <Navbar />
        <main className="flex-1 overflow-y-auto p-6 lg:p-8">

          {/* Page header */}
          <div className="flex items-start justify-between mb-8">
            <div>
              <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100">Campaigns</h1>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
                Manage and monitor your outreach campaigns
              </p>
            </div>
          </div>

          {/* Create campaign card */}
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm mb-6">
            <div className="flex items-center gap-2 mb-5">
              <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-blue-100 dark:bg-blue-900/40">
                <Megaphone size={16} className="text-blue-600 dark:text-blue-400" />
              </div>
              <h2 className="font-semibold text-slate-800 dark:text-slate-100">New Campaign</h2>
            </div>

            {/* Row 1: name + type + message + button */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
              <div>
                <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1.5">Campaign Name</label>
                <input
                  type="text"
                  placeholder="e.g. Q2 Outreach"
                  value={name}
                  onChange={(e) => { setName(e.target.value); saveDraft(e.target.value, message, campaignType, limits) }}
                  className="w-full h-9 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-700 dark:text-slate-300 outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1.5">Type</label>
                <div className="relative">
                  <select
                    value={campaignType}
                    onChange={(e) => { setCampaignType(e.target.value); saveDraft(name, message, e.target.value, limits) }}
                    className="w-full h-9 px-3 pr-8 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-700 dark:text-slate-300 outline-none focus:ring-2 focus:ring-blue-500 appearance-none"
                  >
                    <option value="lead">Lead Campaign</option>
                    <option value="warmup">Warmup Campaign</option>
                    <option value="standard">Standard (Daily)</option>
                  </select>
                  <ChevronDown size={13} className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1.5">Message Template</label>
                <input
                  type="text"
                  placeholder="Hi {name}, I'd love to connect..."
                  value={message}
                  onChange={(e) => { setMessage(e.target.value); saveDraft(name, e.target.value, campaignType, limits) }}
                  className="w-full h-9 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-700 dark:text-slate-300 outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
              </div>
              <div className="flex items-end">
                <button
                  onClick={handleCreate}
                  disabled={!name.trim()}
                  className="flex items-center gap-2 h-9 px-4 rounded-lg bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-medium transition-colors w-full justify-center"
                >
                  <Plus size={15} />
                  Create Campaign
                </button>
              </div>
            </div>

            {/* Row 2: per-action limit cards (type-dependent) */}
            <div className="border-t border-slate-100 dark:border-slate-800 pt-4">
              <p className="text-xs font-medium text-slate-400 dark:text-slate-500 mb-3 uppercase tracking-wide">Action Limits for this campaign</p>
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
                {visibleActions.map(({ key, label, icon: Icon, color }) => (
                  <div key={key} className="bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl p-3">
                    <div className="flex items-center gap-1.5 mb-2">
                      <Icon size={13} className={color} />
                      <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">{label}</span>
                    </div>
                    <input
                      type="number"
                      min={0}
                      value={limits[key] ?? DEFAULT_LIMITS[key]}
                      onChange={(e) => {
                        const newLimits = { ...limits, [key]: Math.max(0, parseInt(e.target.value) || 0) }
                        setLimits(newLimits)
                        saveDraft(name, message, campaignType, newLimits)
                      }}
                      className="w-full h-8 px-2 rounded-lg border border-slate-200 dark:border-slate-600 bg-white dark:bg-slate-700 text-sm font-semibold text-slate-700 dark:text-slate-200 outline-none focus:ring-2 focus:ring-blue-500"
                    />
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Daily Safety Limits card */}
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm mb-6 overflow-hidden">
            <button
              onClick={() => setLimitsOpen((o) => !o)}
              className="w-full flex items-center justify-between px-6 py-4 hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors"
            >
              <div className="flex items-center gap-2">
                <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-amber-100 dark:bg-amber-900/40">
                  <ShieldCheck size={16} className="text-amber-600 dark:text-amber-400" />
                </div>
                <div className="text-left">
                  <p className="font-semibold text-slate-800 dark:text-slate-100 text-sm">Daily Safety Limits</p>
                  <p className="text-xs text-slate-400 dark:text-slate-500">Global per-day caps applied across all campaigns</p>
                </div>
              </div>
              <ChevronDown size={16} className={`text-slate-400 transition-transform ${limitsOpen ? "rotate-180" : ""}`} />
            </button>

            {limitsOpen && (
              <div className="px-6 pb-6 border-t border-slate-100 dark:border-slate-800 pt-4">
                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 mb-4">
                  {DAILY_LIMIT_FIELDS.map(({ key, label, icon: Icon, color }) => (
                    <div key={key} className="bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl p-3">
                      <div className="flex items-center gap-1.5 mb-2">
                        <Icon size={13} className={color} />
                        <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">{label}</span>
                      </div>
                      <input
                        type="number"
                        min={1}
                        value={dailyLimits[key] ?? DAILY_DEFAULTS[key]}
                        onChange={(e) =>
                          setDailyLimits((prev) => ({ ...prev, [key]: parseInt(e.target.value) || 1 }))
                        }
                        className="w-full h-8 px-2 rounded-lg border border-slate-200 dark:border-slate-600 bg-white dark:bg-slate-700 text-sm font-semibold text-slate-700 dark:text-slate-200 outline-none focus:ring-2 focus:ring-blue-500"
                      />
                    </div>
                  ))}
                </div>
                <button
                  onClick={handleSaveDailyLimits}
                  disabled={limitsSaving}
                  className="flex items-center gap-2 h-9 px-4 rounded-lg bg-amber-500 hover:bg-amber-600 disabled:opacity-60 text-white text-sm font-medium transition-colors"
                >
                  <Save size={14} />
                  {limitsSaving ? "Saving…" : "Save Daily Limits"}
                </button>
              </div>
            )}
          </div>

          {/* Campaign Table */}
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 dark:border-slate-800">
              <h2 className="font-semibold text-slate-800 dark:text-slate-100">All Campaigns</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800">
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Campaign</th>
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Type</th>
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Status</th>
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Connections</th>
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Messages</th>
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Visits</th>
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Likes</th>
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Comments</th>
                    <th className="px-5 py-3.5 text-right text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {loading ? (
                    <tr>
                      <td colSpan={9} className="px-5 py-10 text-center text-slate-400 dark:text-slate-500">
                        <div className="flex flex-col items-center gap-2">
                          <div className="w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
                          <span className="text-sm">Loading campaigns...</span>
                        </div>
                      </td>
                    </tr>
                  ) : campaigns.length === 0 ? (
                    <tr>
                      <td colSpan={9} className="px-5 py-10 text-center text-slate-400 dark:text-slate-500 text-sm">
                        No campaigns yet. Create your first campaign above.
                      </td>
                    </tr>
                  ) : campaigns.map((c: Campaign) => {
                    const prog = progressMap[c.id]
                    return (
                      <tr key={c.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors">
                        <td className="px-5 py-4">
                          <div className="font-medium text-slate-800 dark:text-slate-100">{c.name}</div>
                          {c.message && (
                            <div className="text-xs text-slate-400 dark:text-slate-500 mt-0.5 truncate max-w-[180px]">
                              {c.message}
                            </div>
                          )}
                        </td>
                        <td className="px-5 py-4"><TypeBadge type={c.type} /></td>
                        <td className="px-5 py-4"><StatusBadge status={c.status} /></td>
                        <td className="px-5 py-4">
                          {prog ? (
                            <ProgressBar completed={prog.progress.connections.completed} limit={prog.progress.connections.limit} label="connections" />
                          ) : (
                            <span className="text-slate-400 tabular-nums">{c.connection_limit ?? "—"}</span>
                          )}
                        </td>
                        <td className="px-5 py-4">
                          {prog ? (
                            <ProgressBar completed={prog.progress.messages.completed} limit={prog.progress.messages.limit} label="messages" />
                          ) : (
                            <span className="text-slate-400 tabular-nums">{c.message_limit ?? "—"}</span>
                          )}
                        </td>
                        <td className="px-5 py-4">
                          {prog ? (
                            <ProgressBar completed={prog.progress.visits.completed} limit={prog.progress.visits.limit} label="visits" />
                          ) : (
                            <span className="text-slate-400 tabular-nums">{c.profile_visit_limit ?? "—"}</span>
                          )}
                        </td>
                        <td className="px-5 py-4">
                          {prog ? (
                            <ProgressBar completed={prog.progress.likes.completed} limit={prog.progress.likes.limit} label="likes" />
                          ) : (
                            <span className="text-slate-400 tabular-nums">{c.like_limit ?? "—"}</span>
                          )}
                        </td>
                        <td className="px-5 py-4">
                          {prog ? (
                            <ProgressBar completed={prog.progress.comments.completed} limit={prog.progress.comments.limit} label="comments" />
                          ) : (
                            <span className="text-slate-400 tabular-nums">{c.comment_limit ?? "—"}</span>
                          )}
                        </td>
                        <td className="px-5 py-4">
                          <div className="flex items-center justify-end gap-1.5">
                            {c.status === "running" ? (
                              <button
                                onClick={() => handleStop(c.id)}
                                title="Stop"
                                className="flex items-center justify-center w-8 h-8 rounded-lg bg-red-100 hover:bg-red-200 dark:bg-red-900/30 dark:hover:bg-red-900/50 text-red-600 dark:text-red-400 transition-colors"
                              >
                                <Square size={14} />
                              </button>
                            ) : c.status === "stopped" ? (
                              <button
                                onClick={() => handleResume(c.id)}
                                title="Resume"
                                className="flex items-center justify-center w-8 h-8 rounded-lg bg-blue-100 hover:bg-blue-200 dark:bg-blue-900/30 dark:hover:bg-blue-900/50 text-blue-600 dark:text-blue-400 transition-colors"
                              >
                                <RotateCcw size={14} />
                              </button>
                            ) : (
                              <button
                                onClick={() => handleStart(c.id)}
                                title="Start"
                                className="flex items-center justify-center w-8 h-8 rounded-lg bg-emerald-100 hover:bg-emerald-200 dark:bg-emerald-900/30 dark:hover:bg-emerald-900/50 text-emerald-600 dark:text-emerald-400 transition-colors"
                              >
                                <Play size={14} />
                              </button>
                            )}
                            {c.status !== "running" && (
                              <button
                                onClick={() => handleDelete(c.id)}
                                title="Delete"
                                className="flex items-center justify-center w-8 h-8 rounded-lg bg-slate-100 hover:bg-red-100 dark:bg-slate-800 dark:hover:bg-red-900/30 text-slate-500 hover:text-red-600 dark:text-slate-400 dark:hover:text-red-400 transition-colors"
                              >
                                <Trash2 size={14} />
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
    </div>
  )
}
