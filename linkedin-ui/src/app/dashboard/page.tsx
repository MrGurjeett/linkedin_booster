"use client"

import { useEffect, useState, useCallback, useRef } from "react"
import { useRouter } from "next/navigation"
import Sidebar from "../../components/sidebar/sidebar"
import Navbar from "../../components/navbar/navbar"
import {
  getCurrentCampaignStats,
  getCampaignTypeStats,
  getCampaigns,
  getCampaignProgress,
  type CurrentCampaignStats,
  type TypeStat,
  type Campaign,
  type CampaignProgress,
} from "../../services/campaigns"
import {
  getDashboardAnalytics,
  type DashboardAnalytics,
  type DayPoint,
} from "../../services/dashboard"
import {
  getLeads,
  getLatestLeadActivity,
  searchLeadActivity,
  type LeadSummary,
} from "../../services/leads"
import {
  Users, MessageSquare, CornerDownRight, Eye, ThumbsUp, MessageCircle,
  RefreshCw, Search, CheckCircle2, XCircle, Clock,
  ArrowUpRight, ArrowDownRight, Minus, ChevronDown,
} from "lucide-react"
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Cell, AreaChart, Area,
} from "recharts"
import { authGuard } from "../../utils/authGuard"

// ── stat config ───────────────────────────────────────────────────────────────
const STAT_CONFIG = [
  { key: "connections" as const, label: "Connections Sent",  Icon: Users,           bg: "bg-blue-50 dark:bg-blue-950/40",       iconColor: "text-blue-600 dark:text-blue-400",       border: "border-blue-100 dark:border-blue-900/50",      color: "#3B82F6" },
  { key: "messages"    as const, label: "Messages Sent",     Icon: MessageSquare,   bg: "bg-emerald-50 dark:bg-emerald-950/40", iconColor: "text-emerald-600 dark:text-emerald-400", border: "border-emerald-100 dark:border-emerald-900/50", color: "#10B981" },
  { key: "replies"     as const, label: "Replies Received",  Icon: CornerDownRight, bg: "bg-violet-50 dark:bg-violet-950/40",   iconColor: "text-violet-600 dark:text-violet-400",   border: "border-violet-100 dark:border-violet-900/50",  color: "#8B5CF6" },
  { key: "visits"      as const, label: "Profile Visits",    Icon: Eye,             bg: "bg-orange-50 dark:bg-orange-950/40",   iconColor: "text-orange-500 dark:text-orange-400",   border: "border-orange-100 dark:border-orange-900/50",  color: "#F59E0B" },
  { key: "likes"       as const, label: "Posts Liked",       Icon: ThumbsUp,        bg: "bg-pink-50 dark:bg-pink-950/40",       iconColor: "text-pink-600 dark:text-pink-400",       border: "border-pink-100 dark:border-pink-900/50",      color: "#EC4899" },
  { key: "comments"    as const, label: "Posts Commented",   Icon: MessageCircle,   bg: "bg-teal-50 dark:bg-teal-950/40",       iconColor: "text-teal-600 dark:text-teal-400",       border: "border-teal-100 dark:border-teal-900/50",      color: "#14B8A6" },
]

type RangeOption = "7d" | "30d" | "90d"

const RANGE_LABELS: Record<RangeOption, string> = {
  "7d":  "Last 7 Days",
  "30d": "Last 30 Days",
  "90d": "Last 90 Days",
}

type ProgressKey = "connections" | "messages" | "visits" | "likes" | "comments"

const PROGRESS_ACTIONS: Array<{
  key: ProgressKey
  label: string
  Icon: React.ElementType
  color: string
  bg: string
  bar: string
}> = [
  { key: "connections", label: "Connections", Icon: Users,           color: "text-blue-600 dark:text-blue-400",       bg: "bg-blue-50 dark:bg-blue-950/40",       bar: "bg-blue-500"    },
  { key: "messages",    label: "Messages",    Icon: MessageSquare,   color: "text-emerald-600 dark:text-emerald-400", bg: "bg-emerald-50 dark:bg-emerald-950/40", bar: "bg-emerald-500" },
  { key: "visits",      label: "Visits",      Icon: Eye,             color: "text-orange-500 dark:text-orange-400",   bg: "bg-orange-50 dark:bg-orange-950/40",   bar: "bg-orange-500"  },
  { key: "likes",       label: "Likes",       Icon: ThumbsUp,        color: "text-pink-600 dark:text-pink-400",       bg: "bg-pink-50 dark:bg-pink-950/40",       bar: "bg-pink-500"    },
  { key: "comments",    label: "Comments",    Icon: MessageCircle,   color: "text-teal-600 dark:text-teal-400",       bg: "bg-teal-50 dark:bg-teal-950/40",       bar: "bg-teal-500"    },
]

type StatKey = (typeof STAT_CONFIG)[number]["key"]

const TYPE_META: Record<string, { dot: string; badge: string }> = {
  lead:     { dot: "bg-blue-500",  badge: "bg-blue-50 dark:bg-blue-950/40 text-blue-700 dark:text-blue-300 border border-blue-200 dark:border-blue-800"    },
  warmup:   { dot: "bg-amber-500", badge: "bg-amber-50 dark:bg-amber-950/40 text-amber-700 dark:text-amber-300 border border-amber-200 dark:border-amber-800" },
  standard: { dot: "bg-slate-500", badge: "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-slate-700"   },
}

function getTypeMeta(type: string | null | undefined) {
  return TYPE_META[(type ?? "").toLowerCase()] ?? TYPE_META.standard
}

// ── helpers ───────────────────────────────────────────────────────────────────
function pct(num: number, den: number): string {
  if (!den) return "—"
  return `${Math.round((num / den) * 100)}%`
}

function formatDate(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime()
  const m = Math.floor(diff / 60000)
  if (m < 1) return "just now"
  if (m < 60) return `${m}m ago`
  const h = Math.floor(m / 60)
  if (h < 24) return `${h}h ago`
  return `${Math.floor(h / 24)}d ago`
}

function shortTarget(url: string): string {
  try { return new URL(url).pathname.replace(/^\/in\//, "").replace(/\/$/, "") || url }
  catch { return url }
}

interface AggRow {
  target: string
  connected: number
  messages: number
  visits: number
  likes: number
  comments: number
  lastActivity?: string
  lastAction?: string
}

function fmtAction(a?: string | null): string {
  if (!a) return "—"
  return a.split("_").map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(" ")
}

// ── sub-components ────────────────────────────────────────────────────────────
function ConnectedBadge({ value }: { value: number }) {
  return value > 0 ? (
    <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700 dark:text-emerald-300 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 rounded-full px-2.5 py-0.5">
      <CheckCircle2 size={10} /> Yes
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 text-xs font-semibold text-red-600 dark:text-red-400 bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-800 rounded-full px-2.5 py-0.5">
      <XCircle size={10} /> No
    </span>
  )
}

function SectionHeader({ title, description }: { title: string; description: string }) {
  return (
    <div className="mb-5 pb-4 border-b border-slate-200 dark:border-slate-800">
      <h2 className="text-lg font-semibold text-slate-800 dark:text-slate-100">{title}</h2>
      <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">{description}</p>
    </div>
  )
}

// ── page ──────────────────────────────────────────────────────────────────────
export default function Dashboard() {
  const router = useRouter()

  const [stats,             setStats]             = useState<CurrentCampaignStats | null>(null)
  const [analytics,         setAnalytics]         = useState<DashboardAnalytics | null>(null)
  const [range,             setRange]             = useState<RangeOption>("7d")
  const [typeStats,         setTypeStats]         = useState<TypeStat[]>([])
  const [summaries,         setSummaries]         = useState<LeadSummary[]>([])
  const [nameMap,           setNameMap]           = useState<Record<string, string>>({})
  const [searchQ,           setSearchQ]           = useState("")
  const [searchRows,        setSearchRows]        = useState<LeadSummary[] | null>(null)
  const [loading,           setLoading]           = useState(true)
  const [apiErrors,         setApiErrors]         = useState<string[]>([])
  const [allCampaigns,      setAllCampaigns]      = useState<Campaign[]>([])
  const [selectedCampaignId, setSelectedCampaignId] = useState<number | null>(null)
  const [campaignProgress,  setCampaignProgress]  = useState<CampaignProgress | null>(null)
  const [progressLoading,   setProgressLoading]   = useState(false)

  // useRef keeps the latest range value accessible inside fetchAll
  // without needing it in the useCallback dependency array
  const rangeRef = useRef<RangeOption>("7d")

  const fetchAll = useCallback(async (r?: RangeOption) => {
    const activeRange = r ?? rangeRef.current
    setLoading(true)
    setApiErrors([])
    const [csR, tsR, lsR, leadsR, anR, campsR] = await Promise.allSettled([
      getCurrentCampaignStats(),
      getCampaignTypeStats(),
      getLatestLeadActivity(),
      getLeads(),
      getDashboardAnalytics(activeRange),
      getCampaigns(),
    ])
    const labels = ["campaign-stats", "type-stats", "lead-activity", "leads", "analytics", "campaigns"]
    const results = [csR, tsR, lsR, leadsR, anR, campsR]
    const errors: string[] = []
    results.forEach((r, i) => {
      if (r.status === "rejected") {
        const msg = `${labels[i]}: ${r.reason?.message ?? r.reason}`
        console.error("[Dashboard API error]", msg)
        errors.push(msg)
      }
    })
    if (errors.length) setApiErrors(errors)
    if (csR.status    === "fulfilled") setStats(csR.value)
    if (tsR.status    === "fulfilled") setTypeStats(tsR.value)
    if (lsR.status    === "fulfilled") setSummaries(lsR.value)
    if (anR.status    === "fulfilled") setAnalytics(anR.value)
    if (leadsR.status === "fulfilled") {
      const m: Record<string, string> = {}
      for (const l of leadsR.value) if (l.linkedin_url) m[l.linkedin_url] = l.name
      setNameMap(m)
    }
    if (campsR.status === "fulfilled") {
      const camps = campsR.value
      setAllCampaigns(camps)
      // Auto-select the first running campaign, falling back to first campaign
      const initial = camps.find((c: Campaign) => c.status === "running") ?? camps[0]
      if (initial) {
        setSelectedCampaignId(initial.id)
        getCampaignProgress(initial.id).then(setCampaignProgress).catch(() => {})
      }
    }
    setLoading(false)
  }, []) // stable — uses rangeRef instead of range state

  useEffect(() => {
    const token = authGuard(router)
    if (!token) return
    fetchAll("7d")
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const handleRangeChange = (r: RangeOption) => {
    setRange(r)
    rangeRef.current = r
    fetchAll(r)
  }

  const handleCampaignSelect = async (id: number) => {
    setSelectedCampaignId(id)
    setProgressLoading(true)
    try {
      setCampaignProgress(await getCampaignProgress(id))
    } catch {
      setCampaignProgress(null)
    }
    setProgressLoading(false)
  }

  // debounced lead search
  useEffect(() => {
    if (!searchQ.trim()) { setSearchRows(null); return }
    const timer = setTimeout(async () => {
      try { setSearchRows(await searchLeadActivity(searchQ)) }
      catch { setSearchRows([]) }
    }, 350)
    return () => clearTimeout(timer)
  }, [searchQ])

  const chartData = STAT_CONFIG.map((s) => ({
    name:  s.label.split(" ")[0],
    value: stats ? (stats as Pick<CurrentCampaignStats, StatKey>)[s.key] : 0,
    color: s.color,
  }))

  const leadRows: AggRow[] = (searchRows ?? summaries).map((s) => ({
    target:       s.target,
    connected:    s.connected,
    messages:     s.messages,
    visits:       s.visits,
    likes:        s.likes,
    comments:     s.comments,
    lastActivity: s.last_activity,
    lastAction:   s.last_action,
  }))

  return (
    <div className="flex h-screen bg-slate-50 dark:bg-slate-950 overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        <Navbar />
        <main className="flex-1 overflow-y-auto p-6 lg:p-8 space-y-10">

          {/* ── API error banner ── */}
          {apiErrors.length > 0 && (
            <div className="rounded-xl border border-red-200 dark:border-red-800 bg-red-50 dark:bg-red-950/40 px-4 py-3">
              <p className="text-sm font-semibold text-red-700 dark:text-red-400 mb-1">Some data failed to load:</p>
              {apiErrors.map((e, i) => (
                <p key={i} className="text-xs text-red-600 dark:text-red-300 font-mono">{e}</p>
              ))}
            </div>
          )}

          {/* ── Header ── */}
          <div className="flex items-start justify-between">
            <div>
              <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100">Dashboard</h1>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">LinkedIn automation analytics</p>
            </div>
            <div className="flex items-center gap-3">
              {/* Time range selector */}
              <div className="flex rounded-xl border border-slate-200 dark:border-slate-700 overflow-hidden">
                {(["7d", "30d", "90d"] as RangeOption[]).map((r) => (
                  <button
                    key={r}
                    onClick={() => handleRangeChange(r)}
                    className={`px-3 py-2 text-xs font-medium transition-colors ${
                      range === r
                        ? "bg-blue-600 text-white"
                        : "bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-400 hover:bg-slate-50 dark:hover:bg-slate-800"
                    }`}
                  >
                    {RANGE_LABELS[r]}
                  </button>
                ))}
              </div>
              <button
                onClick={() => fetchAll(range)}
                disabled={loading}
                className="flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium transition-colors disabled:opacity-60"
              >
                <RefreshCw size={14} className={loading ? "animate-spin" : ""} />
                Refresh
              </button>
            </div>
          </div>

          {/* ── TOP: 6 KPI Cards with sparkline + trend ── */}
          <div className="grid grid-cols-2 lg:grid-cols-3 gap-4">
            {STAT_CONFIG.map((s) => {
              // Value, trend, and sparkline all come from the same time-ranged analytics response.
              // This ensures the card numbers update when the range selector changes.
              const value       = analytics ? (analytics as unknown as Record<string, number>)[s.key] ?? 0 : 0
              const trendVal    = analytics?.trend?.[s.key as StatKey] ?? null
              const sparkData   = analytics?.sparklines?.[s.key as StatKey] as DayPoint[] | undefined
              const isUp        = trendVal !== null && trendVal > 0
              const isDown      = trendVal !== null && trendVal < 0
              return (
                <div key={s.key} className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm hover:shadow-md transition-shadow">
                  {/* top row: label + icon */}
                  <div className="flex items-start justify-between mb-2">
                    <p className="text-xs font-medium text-slate-500 dark:text-slate-400 uppercase tracking-wide">{s.label}</p>
                    <div className={`${s.bg} rounded-xl p-2 border ${s.border} flex-shrink-0`}>
                      <s.Icon size={16} className={s.iconColor} />
                    </div>
                  </div>
                  {/* value */}
                  <p className={`text-3xl font-bold text-slate-800 dark:text-slate-100 tabular-nums ${loading ? "opacity-30" : ""}`}>
                    {value.toLocaleString()}
                  </p>
                  {/* trend badge */}
                  <div className="flex items-center gap-1.5 mt-1.5 mb-3">
                    {trendVal === null ? (
                      <span className="flex items-center gap-0.5 text-xs text-slate-400 dark:text-slate-500">
                        <Minus size={11} /> No prior data
                      </span>
                    ) : isUp ? (
                      <span className="flex items-center gap-0.5 text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                        <ArrowUpRight size={12} /> +{trendVal}%
                      </span>
                    ) : isDown ? (
                      <span className="flex items-center gap-0.5 text-xs font-semibold text-red-500 dark:text-red-400">
                        <ArrowDownRight size={12} /> {trendVal}%
                      </span>
                    ) : (
                      <span className="flex items-center gap-0.5 text-xs text-slate-400 dark:text-slate-500">
                        <Minus size={11} /> No change
                      </span>
                    )}
                    <span className="text-[10px] text-slate-400 dark:text-slate-500">vs prev period</span>
                  </div>
                  {/* sparkline */}
                  {sparkData && sparkData.length > 0 && (
                    <AreaChart width={160} height={40} data={sparkData} margin={{ top: 0, right: 0, bottom: 0, left: 0 }}>
                      <defs>
                        <linearGradient id={`spark-${s.key}`} x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%"  stopColor={s.color} stopOpacity={0.3} />
                          <stop offset="95%" stopColor={s.color} stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <Area
                        type="monotone" dataKey="value"
                        stroke={s.color} strokeWidth={2} dot={false}
                        fill={`url(#spark-${s.key})`}
                      />
                    </AreaChart>
                  )}
                </div>
              )
            })}
          </div>

          {/* ── Campaign Execution Progress ── */}
          <section>
            <SectionHeader
              title="Campaign Execution Progress"
              description="Per-action progress vs campaign limits for the selected campaign"
            />

            {/* Campaign selector */}
            <div className="flex flex-wrap items-center gap-3 mb-6">
              <label className="text-sm text-slate-500 dark:text-slate-400 whitespace-nowrap">Campaign:</label>
              {allCampaigns.length === 0 ? (
                <span className="text-sm text-slate-400 dark:text-slate-500">No campaigns found</span>
              ) : (
                <div className="relative">
                  <select
                    value={selectedCampaignId ?? ""}
                    onChange={(e) => handleCampaignSelect(Number(e.target.value))}
                    className="h-9 pl-3 pr-8 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm text-slate-700 dark:text-slate-200 outline-none focus:ring-2 focus:ring-blue-500 appearance-none min-w-[200px]"
                  >
                    {allCampaigns.map((c) => (
                      <option key={c.id} value={c.id}>{c.name} ({c.status})</option>
                    ))}
                  </select>
                  <ChevronDown size={13} className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" />
                </div>
              )}
              {progressLoading && (
                <div className="w-4 h-4 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
              )}
            </div>

            {/* Per-action progress cards */}
            {campaignProgress ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4">
                {PROGRESS_ACTIONS.map(({ key, label, Icon, color, bg, bar }) => {
                  const ap = campaignProgress.progress[key]
                  if (!ap) return null
                  const pct = ap.limit > 0 ? Math.min(100, Math.round((ap.completed / ap.limit) * 100)) : 0
                  const barColor = pct >= 100 ? "bg-emerald-500" : bar
                  const displayDone = Math.min(ap.completed, ap.limit)
                  return (
                    <div key={key} className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
                      <div className="flex items-start justify-between mb-3">
                        <p className="text-xs font-medium text-slate-500 dark:text-slate-400 uppercase tracking-wide">{label}</p>
                        <div className={`${bg} rounded-xl p-1.5`}>
                          <Icon size={14} className={color} />
                        </div>
                      </div>
                      <p className={`text-2xl font-bold tabular-nums text-slate-800 dark:text-slate-100 ${progressLoading ? "opacity-30" : ""}`}>
                        {displayDone}<span className="text-base font-medium text-slate-400 dark:text-slate-500">/{ap.limit}</span>
                      </p>
                      <div className="mt-3 h-1.5 bg-slate-100 dark:bg-slate-700 rounded-full overflow-hidden">
                        <div className={`h-full rounded-full transition-all ${barColor}`} style={{ width: `${pct}%` }} />
                      </div>
                      <p className="mt-1.5 text-[11px] text-slate-400 dark:text-slate-500 tabular-nums">{pct}% complete</p>
                    </div>
                  )
                })}
              </div>
            ) : (
              <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-6 py-10 text-center text-slate-400 dark:text-slate-500">
                {allCampaigns.length === 0 ? "Create a campaign to see execution progress here." : "Select a campaign above to view progress."}
              </div>
            )}
          </section>

          {/* ── VIEW 1: Current Campaign Performance ── */}
          <section>
            <SectionHeader
              title="Current Campaign Performance"
              description={stats?.campaign_name ? `Showing: ${stats.campaign_name}` : "No active campaign data available"}
            />

            {/* Campaign identity row */}
            {stats?.campaign_name && (
              <div className="flex flex-wrap items-center gap-3 mb-6">
                <span className={`w-2.5 h-2.5 rounded-full flex-shrink-0 ${stats.campaign_status === "running" ? "bg-emerald-500 animate-pulse" : "bg-slate-400"}`} />
                <span className="font-semibold text-slate-700 dark:text-slate-200">{stats.campaign_name}</span>
                <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border capitalize ${
                  stats.campaign_status === "running"
                    ? "bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800"
                    : "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700"
                }`}>
                  {stats.campaign_status}
                </span>
                {stats.campaign_type && (() => {
                  const meta = getTypeMeta(stats.campaign_type)
                  return (
                    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize ${meta.badge}`}>
                      <span className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${meta.dot}`} />
                      {stats.campaign_type}
                    </span>
                  )
                })()}
              </div>
            )}

            {/* Bar chart + acceptance rates */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
              <div className="lg:col-span-2 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm">
                <p className="text-sm font-semibold text-slate-700 dark:text-slate-200 mb-4">Activity Breakdown</p>
                <ResponsiveContainer width="100%" height={200}>
                  <BarChart data={chartData} barSize={32} barGap={6}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="name" tick={{ fontSize: 12, fill: "#94a3b8" }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 12, fill: "#94a3b8" }} axisLine={false} tickLine={false} width={32} />
                    <Tooltip
                      contentStyle={{ background: "#1e293b", border: "1px solid #334155", borderRadius: "10px", color: "#f1f5f9", fontSize: "13px", padding: "8px 12px" }}
                      itemStyle={{ color: "#94a3b8" }}
                      cursor={{ fill: "rgba(148,163,184,0.08)" }}
                    />
                    <Bar dataKey="value" radius={[5, 5, 0, 0]}>
                      {chartData.map((entry, i) => <Cell key={i} fill={entry.color} />)}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="flex flex-col gap-4">
                {[
                  { label: "Connection Acceptance Rate", value: stats ? pct(stats.replies, stats.connections) : "—", sub: "replies ÷ connections", color: "text-violet-600 dark:text-violet-400" },
                  { label: "Message Reply Rate",         value: stats ? pct(stats.replies, stats.messages)    : "—", sub: "replies ÷ messages",    color: "text-emerald-600 dark:text-emerald-400" },
                ].map((m) => (
                  <div key={m.label} className="flex-1 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm flex flex-col justify-center">
                    <p className="text-xs font-medium text-slate-500 dark:text-slate-400 uppercase tracking-wide leading-snug">{m.label}</p>
                    <p className={`text-3xl font-bold mt-2 tabular-nums ${m.color} ${loading ? "opacity-30" : ""}`}>{m.value}</p>
                    <p className="text-xs text-slate-400 dark:text-slate-500 mt-1.5">{m.sub}</p>
                  </div>
                ))}
              </div>
            </div>
          </section>

          {/* ── VIEW 2: Campaign Performance Overview ── */}
          <section>
            <SectionHeader
              title="Campaign Performance Overview"
              description="Cumulative statistics grouped by campaign type"
            />
            <div className="overflow-x-auto rounded-2xl border border-slate-200 dark:border-slate-800">
              <table className="w-full text-sm">
                <thead>
                  <tr className="bg-slate-50 dark:bg-slate-800/60 text-slate-500 dark:text-slate-400 text-xs uppercase tracking-wide">
                    <th className="text-left px-5 py-3.5 font-medium">Campaign Type</th>
                    {STAT_CONFIG.map((s) => (
                      <th key={s.key} className="text-center px-4 py-3.5 font-medium">{s.label.split(" ")[0]}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {typeStats.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="px-5 py-8 text-center text-slate-400 dark:text-slate-500">
                        No campaign type data available.
                      </td>
                    </tr>
                  ) : typeStats.map((ts) => {
                    const meta = getTypeMeta(ts.type)
                    return (
                      <tr key={ts.type} className="bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800/60 transition-colors">
                        <td className="px-5 py-4">
                          <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold capitalize ${meta.badge}`}>
                            <span className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${meta.dot}`} />
                            {ts.type}
                          </span>
                        </td>
                        {STAT_CONFIG.map((s) => {
                          const val = (ts as Pick<TypeStat, StatKey>)[s.key] ?? 0
                          return (
                            <td key={s.key} className="px-4 py-4 text-center">
                              {val > 0
                                ? <span className={`font-semibold tabular-nums ${s.iconColor}`}>{val.toLocaleString()}</span>
                                : <span className="text-slate-300 dark:text-slate-600">—</span>
                              }
                            </td>
                          )
                        })}
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </section>

          {/* ── VIEW 3: Recent Lead Activity ── */}
          <section className="pb-8">
            <SectionHeader
              title="Recent Lead Activity"
              description="Latest activity from your top LinkedIn leads"
            />

            {/* Search box */}
            <div className="mb-4 relative">
              <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" />
              <input
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                placeholder="Search leads by name or LinkedIn URL…"
                className="w-full pl-9 pr-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm text-slate-700 dark:text-slate-200 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>

            <div className="overflow-x-auto rounded-2xl border border-slate-200 dark:border-slate-800">
              <table className="w-full text-sm">
                <thead>
                  <tr className="bg-slate-50 dark:bg-slate-800/60 text-slate-500 dark:text-slate-400 text-xs uppercase tracking-wide">
                    <th className="text-left px-5 py-3.5 font-medium">Lead Name</th>
                    <th className="text-center px-4 py-3.5 font-medium">Connected</th>
                    <th className="text-center px-4 py-3.5 font-medium">Messages Sent</th>
                    <th className="text-center px-4 py-3.5 font-medium">Profile Visits</th>
                    <th className="text-center px-4 py-3.5 font-medium">Likes</th>
                    <th className="text-center px-4 py-3.5 font-medium">Comments</th>
                    <th className="text-left px-4 py-3.5 font-medium">Last Action</th>
                    <th className="text-left px-4 py-3.5 font-medium">Last Activity</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {leadRows.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="px-5 py-8 text-center text-slate-400 dark:text-slate-500">
                        {searchQ ? "No leads found matching your search." : "No lead activity yet."}
                      </td>
                    </tr>
                  ) : leadRows.map((row, i) => {
                    const name = nameMap[row.target] || shortTarget(row.target)
                    return (
                      <tr key={i} className="bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800/60 transition-colors">
                        <td className="px-5 py-3.5">
                          <p className="font-medium text-slate-700 dark:text-slate-200 truncate max-w-[180px]" title={row.target}>{name}</p>
                          {nameMap[row.target] && (
                            <p className="text-[11px] text-slate-400 dark:text-slate-500 truncate max-w-[180px]">{shortTarget(row.target)}</p>
                          )}
                        </td>
                        <td className="px-4 py-3.5 text-center">
                          <ConnectedBadge value={row.connected} />
                        </td>
                        <td className="px-4 py-3.5 text-center">
                          {row.messages > 0
                            ? <span className="font-semibold tabular-nums text-emerald-600 dark:text-emerald-400">{row.messages}</span>
                            : <span className="text-slate-300 dark:text-slate-600">—</span>}
                        </td>
                        <td className="px-4 py-3.5 text-center">
                          {row.visits > 0
                            ? <span className="font-semibold tabular-nums text-orange-500 dark:text-orange-400">{row.visits}</span>
                            : <span className="text-slate-300 dark:text-slate-600">—</span>}
                        </td>
                        <td className="px-4 py-3.5 text-center">
                          {row.likes > 0
                            ? <span className="font-semibold tabular-nums text-pink-600 dark:text-pink-400">{row.likes}</span>
                            : <span className="text-slate-300 dark:text-slate-600">—</span>}
                        </td>
                        <td className="px-4 py-3.5 text-center">
                          {row.comments > 0
                            ? <span className="font-semibold tabular-nums text-teal-600 dark:text-teal-400">{row.comments}</span>
                            : <span className="text-slate-300 dark:text-slate-600">—</span>}
                        </td>
                        <td className="px-4 py-3.5">
                          <span className="text-xs font-medium text-slate-600 dark:text-slate-300">
                            {fmtAction(row.lastAction)}
                          </span>
                        </td>
                        <td className="px-4 py-3.5">
                          {row.lastActivity ? (
                            <div className="flex items-center gap-1.5 text-slate-400 dark:text-slate-500">
                              <Clock size={12} />
                              <span>{formatDate(row.lastActivity)}</span>
                            </div>
                          ) : (
                            <span className="text-slate-300 dark:text-slate-600">—</span>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </section>

        </main>
      </div>
    </div>
  )
}