"use client"

import { useEffect, useState, useCallback } from "react"
import { useRouter } from "next/navigation"
import Sidebar from "../../components/sidebar/sidebar"
import Navbar from "../../components/navbar/navbar"
import {
  getCurrentCampaignStats, getCampaignTypeStats,
  CurrentCampaignStats, TypeStat,
} from "../../services/campaigns"
import {
  getLatestLeadActivity, searchLeadActivity,
  LeadSummary,
} from "../../services/leads"
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Cell, Legend,
} from "recharts"
import {
  Users, MessageSquare, CornerDownRight, Eye, ThumbsUp, MessageCircle,
  RefreshCw, Search, Zap, Layers, UserCheck,
} from "lucide-react"

type View = "current" | "type" | "leads"

const STAT_META = [
  { key: "connections", label: "Connections Sent",  Icon: Users,           color: "#3b82f6", bg: "bg-blue-50 dark:bg-blue-900/20",     text: "text-blue-600 dark:text-blue-400"     },
  { key: "messages",    label: "Messages Sent",     Icon: MessageSquare,   color: "#10b981", bg: "bg-emerald-50 dark:bg-emerald-900/20", text: "text-emerald-600 dark:text-emerald-400" },
  { key: "replies",     label: "Replies Received",  Icon: CornerDownRight, color: "#8b5cf6", bg: "bg-violet-50 dark:bg-violet-900/20",   text: "text-violet-600 dark:text-violet-400"   },
  { key: "visits",      label: "Profile Visits",    Icon: Eye,             color: "#f59e0b", bg: "bg-amber-50 dark:bg-amber-900/20",     text: "text-amber-600 dark:text-amber-400"     },
  { key: "likes",       label: "Posts Liked",       Icon: ThumbsUp,        color: "#ec4899", bg: "bg-pink-50 dark:bg-pink-900/20",       text: "text-pink-600 dark:text-pink-400"       },
  { key: "comments",    label: "Posts Commented",   Icon: MessageCircle,   color: "#14b8a6", bg: "bg-teal-50 dark:bg-teal-900/20",       text: "text-teal-600 dark:text-teal-400"       },
]

const TYPE_COLORS: Record<string, string> = {
  connection: "#3b82f6", messaging: "#10b981", engagement: "#f59e0b",
  lead: "#8b5cf6", outreach: "#ec4899",
}
const typeColor = (t: string) => TYPE_COLORS[t?.toLowerCase()] ?? "#94a3b8"

const TT = { background: "#1e293b", border: "1px solid #334155", borderRadius: "10px", color: "#f1f5f9", fontSize: "12px", padding: "8px 12px" }

function StatCards({ stats }: { stats: Partial<Record<string, number>> }) {
  return (
    <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 mb-6">
      {STAT_META.map(({ key, label, Icon, bg, text }) => (
        <div key={key} className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-4 shadow-sm">
          <div className={`w-8 h-8 rounded-lg ${bg} flex items-center justify-center mb-3`}>
            <Icon className={`w-4 h-4 ${text}`} />
          </div>
          <p className="text-2xl font-bold text-slate-900 dark:text-slate-100 tabular-nums">{(stats[key] ?? 0).toLocaleString()}</p>
          <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5 font-medium leading-tight">{label}</p>
        </div>
      ))}
    </div>
  )
}

function StatPill({ value, color }: { value: number; color: string }) {
  const s: Record<string, string> = {
    blue:    "bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-400",
    emerald: "bg-emerald-100 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-400",
    amber:   "bg-amber-100 dark:bg-amber-900/30 text-amber-700 dark:text-amber-400",
    pink:    "bg-pink-100 dark:bg-pink-900/30 text-pink-700 dark:text-pink-400",
    teal:    "bg-teal-100 dark:bg-teal-900/30 text-teal-700 dark:text-teal-400",
  }
  if (value === 0) return <span className="text-slate-300 dark:text-slate-600 text-xs">—</span>
  return <span className={`inline-flex items-center justify-center px-2 py-0.5 rounded-md text-xs font-semibold tabular-nums ${s[color] ?? s.blue}`}>{value}</span>
}

export default function AnalyticsPage() {
  const router = useRouter()
  const [view, setView] = useState<View>("current")
  const [loading, setLoading] = useState(false)

  const [currentStats, setCurrentStats] = useState<CurrentCampaignStats | null>(null)
  const [typeStats, setTypeStats] = useState<TypeStat[]>([])
  const [latestLeads, setLatestLeads] = useState<LeadSummary[]>([])
  const [searchQuery, setSearchQuery] = useState("")
  const [searchResults, setSearchResults] = useState<LeadSummary[]>([])
  const [searching, setSearching] = useState(false)

  const loadView = useCallback(async (v: View) => {
    setLoading(true)
    try {
      if (v === "current")       { setCurrentStats(await getCurrentCampaignStats()) }
      else if (v === "type")     { setTypeStats(await getCampaignTypeStats()) }
      else                       { setLatestLeads(await getLatestLeadActivity()) }
    } catch { /* ignore */ } finally { setLoading(false) }
  }, [])

  useEffect(() => {
    const token = localStorage.getItem("token")
    if (!token) { router.push("/login"); return }
    loadView("current")
  }, [])

  const handleTab = (v: View) => { setView(v); loadView(v) }

  // Debounced search
  useEffect(() => {
    if (view !== "leads") return
    const t = setTimeout(async () => {
      if (!searchQuery.trim()) { setSearchResults([]); return }
      setSearching(true)
      try { setSearchResults(await searchLeadActivity(searchQuery)) }
      catch { /* ignore */ } finally { setSearching(false) }
    }, 350)
    return () => clearTimeout(t)
  }, [searchQuery, view])

  const statValues: Partial<Record<string, number>> = currentStats
    ? { connections: currentStats.connections, messages: currentStats.messages, replies: currentStats.replies, visits: currentStats.visits, likes: currentStats.likes, comments: currentStats.comments }
    : {}

  const barData = STAT_META.map(m => ({
    name: m.key === "visits" ? "Visits" : m.key === "comments" ? "Comments" : m.label.split(" ")[0],
    value: (statValues[m.key] ?? 0),
    fill: m.color,
  }))

  const typeBarData = typeStats.map(t => ({
    type: t.type,
    connections: t.connections, messages: t.messages, replies: t.replies,
    visits: t.visits, likes: t.likes, comments: t.comments,
  }))

  const tabs = [
    { id: "current" as const, label: "Current Campaign", Icon: Zap },
    { id: "type"    as const, label: "By Campaign Type", Icon: Layers },
    { id: "leads"   as const, label: "Lead Activity",    Icon: UserCheck },
  ]

  const fmtAction = (a: string) => a.split("_").map(w => w[0].toUpperCase() + w.slice(1)).join(" ")
  const fmtDate = (d: string) => {
    const dt = new Date(d); if (isNaN(dt.getTime())) return "—"
    const m = Math.floor((Date.now() - dt.getTime()) / 60000)
    if (m < 1) return "Just now"; if (m < 60) return `${m}m ago`
    const h = Math.floor(m / 60); if (h < 24) return `${h}h ago`
    return `${Math.floor(h / 24)}d ago`
  }

  return (
    <div className="flex h-screen bg-slate-50 dark:bg-slate-950 overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        <Navbar />
        <main className="flex-1 overflow-y-auto p-6 lg:p-8">

          {/* Header */}
          <div className="flex items-center justify-between mb-6">
            <div>
              <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">Analytics</h1>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">Deep dive into your automation performance</p>
            </div>
            <button
              onClick={() => loadView(view)}
              className="inline-flex items-center gap-2 px-4 py-2 border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300 text-sm font-medium rounded-xl transition-colors"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </button>
          </div>

          {/* Tab switcher */}
          <div className="flex gap-1 p-1 bg-slate-100 dark:bg-slate-800/60 rounded-xl mb-6 w-fit">
            {tabs.map(({ id, label, Icon }) => (
              <button
                key={id}
                onClick={() => handleTab(id)}
                className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                  view === id
                    ? "bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 shadow-sm"
                    : "text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-300"
                }`}
              >
                <Icon className="w-4 h-4" />
                {label}
              </button>
            ))}
          </div>

          {loading ? (
            <div className="flex items-center justify-center py-32">
              <div className="w-10 h-10 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
            </div>
          ) : (
            <>
              {/* ─── VIEW 1: Current Campaign ─── */}
              {view === "current" && (
                <div>
                  {currentStats?.campaign_name ? (
                    <div className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-xl text-sm font-medium mb-5 ${
                      currentStats.campaign_status === "running"
                        ? "bg-emerald-100 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-400"
                        : "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400"
                    }`}>
                      <span className={`w-2 h-2 rounded-full ${currentStats.campaign_status === "running" ? "bg-emerald-500 animate-pulse" : "bg-slate-400"}`} />
                      {currentStats.campaign_name}
                      <span className="opacity-60 capitalize">· {currentStats.campaign_status}</span>
                    </div>
                  ) : (
                    <div className="inline-flex items-center gap-2 px-3 py-1.5 bg-slate-100 dark:bg-slate-800 rounded-xl text-sm text-slate-500 mb-5">
                      No campaign data found
                    </div>
                  )}
                  <StatCards stats={statValues} />
                  <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm">
                    <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-300 mb-4">Activity Breakdown</h3>
                    <ResponsiveContainer width="100%" height={240}>
                      <BarChart data={barData} barSize={36}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                        <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#94a3b8" }} axisLine={false} tickLine={false} />
                        <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} axisLine={false} tickLine={false} width={32} />
                        <Tooltip contentStyle={TT} cursor={{ fill: "rgba(148,163,184,0.08)" }} />
                        <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                          {barData.map((_, i) => <Cell key={i} fill={barData[i].fill} />)}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              )}

              {/* ─── VIEW 2: By Campaign Type ─── */}
              {view === "type" && (
                <div>
                  {typeStats.length === 0 ? (
                    <div className="flex flex-col items-center py-20 text-center">
                      <Layers className="w-10 h-10 text-slate-300 dark:text-slate-600 mb-3" />
                      <p className="text-slate-500 dark:text-slate-400 text-sm">No campaign type data available</p>
                    </div>
                  ) : (
                    <>
                      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-6">
                        {typeStats.map(t => (
                          <div key={t.type} className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
                            <div className="flex items-center gap-2 mb-4">
                              <span className="w-3 h-3 rounded-sm flex-shrink-0" style={{ background: typeColor(t.type) }} />
                              <h3 className="font-semibold text-slate-800 dark:text-slate-100 capitalize">{t.type}</h3>
                            </div>
                            <div className="grid grid-cols-3 gap-3">
                              {[
                                { label: "Connections", value: t.connections },
                                { label: "Messages",    value: t.messages    },
                                { label: "Replies",     value: t.replies     },
                                { label: "Visits",      value: t.visits      },
                                { label: "Likes",       value: t.likes       },
                                { label: "Comments",    value: t.comments    },
                              ].map(({ label, value }) => (
                                <div key={label}>
                                  <p className="text-lg font-bold text-slate-900 dark:text-slate-100 tabular-nums">{value}</p>
                                  <p className="text-[10px] text-slate-400 font-medium">{label}</p>
                                </div>
                              ))}
                            </div>
                          </div>
                        ))}
                      </div>
                      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm">
                        <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-300 mb-4">Cumulative Stats by Campaign Type</h3>
                        <ResponsiveContainer width="100%" height={260}>
                          <BarChart data={typeBarData} barSize={14} barGap={2}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                            <XAxis dataKey="type" tick={{ fontSize: 11, fill: "#94a3b8" }} axisLine={false} tickLine={false} />
                            <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} axisLine={false} tickLine={false} width={32} />
                            <Tooltip contentStyle={TT} cursor={{ fill: "rgba(148,163,184,0.08)" }} />
                            <Legend iconType="circle" iconSize={7} wrapperStyle={{ fontSize: "11px", paddingTop: "12px" }} />
                            {STAT_META.map(m => (
                              <Bar key={m.key} dataKey={m.key} name={m.label} fill={m.color} radius={[3, 3, 0, 0]} />
                            ))}
                          </BarChart>
                        </ResponsiveContainer>
                      </div>
                    </>
                  )}
                </div>
              )}

              {/* ─── VIEW 3: Lead Activity ─── */}
              {view === "leads" && (
                <div>
                  <div className="relative w-full sm:w-72 mb-5">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
                    <input
                      type="text"
                      placeholder="Search by lead name or URL…"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      className="w-full h-10 pl-9 pr-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-sm text-slate-700 dark:text-slate-300 placeholder-slate-400 outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition"
                    />
                  </div>

                  {searchQuery.trim() ? (
                    <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
                      <div className="px-5 py-3.5 border-b border-slate-100 dark:border-slate-800 flex items-center gap-2">
                        <Search className="w-3.5 h-3.5 text-slate-400" />
                        <span className="text-sm font-medium text-slate-700 dark:text-slate-300">
                          {searching ? "Searching…" : `${searchResults.length} result${searchResults.length !== 1 ? "s" : ""} for “${searchQuery}”`}
                        </span>
                      </div>
                      {searching ? (
                        <div className="flex justify-center py-10">
                          <div className="w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
                        </div>
                      ) : searchResults.length === 0 ? (
                        <p className="text-sm text-slate-400 text-center py-10">No activity found</p>
                      ) : (
                        <div className="overflow-x-auto">
                          <table className="w-full text-sm">
                            <thead>
                              <tr className="border-b border-slate-100 dark:border-slate-800">
                                {["Target", "Connected", "Messages", "Visits", "Likes", "Comments"].map(h => (
                                  <th key={h} className="px-5 py-3 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">{h}</th>
                                ))}
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                              {searchResults.map((r, i) => (
                                <tr key={i} className="hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors">
                                  <td className="px-5 py-3.5 font-medium text-slate-800 dark:text-slate-100 max-w-[220px] truncate text-xs">{r.target}</td>
                                  <td className="px-5 py-3.5"><StatPill value={r.connected} color="blue" /></td>
                                  <td className="px-5 py-3.5"><StatPill value={r.messages} color="emerald" /></td>
                                  <td className="px-5 py-3.5"><StatPill value={r.visits} color="amber" /></td>
                                  <td className="px-5 py-3.5"><StatPill value={r.likes} color="pink" /></td>
                                  <td className="px-5 py-3.5"><StatPill value={r.comments} color="teal" /></td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
                      <div className="px-5 py-3.5 border-b border-slate-100 dark:border-slate-800">
                        <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-300">Most Recent Lead Activity</h3>
                        <p className="text-xs text-slate-400 mt-0.5">Top 5 targets by latest action</p>
                      </div>
                      {latestLeads.length === 0 ? (
                        <div className="flex flex-col items-center py-16 text-center">
                          <UserCheck className="w-10 h-10 text-slate-300 dark:text-slate-600 mb-3" />
                          <p className="text-slate-500 dark:text-slate-400 text-sm">No lead activity recorded yet</p>
                        </div>
                      ) : (
                        <div className="overflow-x-auto">
                          <table className="w-full text-sm">
                            <thead>
                              <tr className="border-b border-slate-100 dark:border-slate-800">
                                {["Target", "Connected", "Messages", "Visits", "Likes", "Comments"].map(h => (
                                  <th key={h} className="px-5 py-3 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">{h}</th>
                                ))}
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                              {latestLeads.map((l, i) => (
                                <tr key={i} className="hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors">
                                  <td className="px-5 py-3.5 font-medium text-slate-800 dark:text-slate-100 max-w-[220px] truncate text-xs">{l.target}</td>
                                  <td className="px-5 py-3.5"><StatPill value={l.connected} color="blue" /></td>
                                  <td className="px-5 py-3.5"><StatPill value={l.messages} color="emerald" /></td>
                                  <td className="px-5 py-3.5"><StatPill value={l.visits} color="amber" /></td>
                                  <td className="px-5 py-3.5"><StatPill value={l.likes} color="pink" /></td>
                                  <td className="px-5 py-3.5"><StatPill value={l.comments} color="teal" /></td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </>
          )}

        </main>
      </div>
    </div>
  )
}
