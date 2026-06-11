"use client"

import { useEffect, useState, useCallback } from "react"
import { useRouter } from "next/navigation"
import Sidebar from "../../components/sidebar/sidebar"
import Navbar from "../../components/navbar/navbar"
import {
  getLeads, createLead, deleteLead, getLeadTimeline, getLeadEngagement, searchLeadActivity,
  Lead, LeadActivity, LeadEngagement,
} from "../../services/leads"
import { getCampaigns, Campaign } from "../../services/campaigns"
import {
  Plus, Trash2, ExternalLink, Users, Search, Eye, UserPlus,
  MessageSquare, ThumbsUp, MessageCircle, X, Clock, CornerDownRight, Activity,
} from "lucide-react"

const formatAction = (action: string | null): string => {
  if (!action) return "None"
  return action
    .split("_")
    .map((w: string) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ")
}

const formatDate = (dateStr: string | null): string => {
  if (!dateStr) return "—"
  const d = new Date(dateStr)
  if (isNaN(d.getTime())) return "—"
  const diff = Date.now() - d.getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return "Just now"
  if (mins < 60) return `${mins}m ago`
  const hours = Math.floor(mins / 60)
  if (hours < 24) return `${hours}h ago`
  const days = Math.floor(hours / 24)
  if (days < 7) return `${days}d ago`
  return d.toLocaleDateString()
}

const actionIconMap: Record<string, React.ElementType> = {
  profile_visited: Eye,
  connection_sent: UserPlus,
  message_sent:    MessageSquare,
  reply_received:  CornerDownRight,
  post_liked:      ThumbsUp,
  post_commented:  MessageCircle,
}

const actionColorMap: Record<string, string> = {
  profile_visited: "bg-violet-100 dark:bg-violet-900/30 text-violet-600 dark:text-violet-400",
  connection_sent: "bg-blue-100 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400",
  message_sent:    "bg-emerald-100 dark:bg-emerald-900/30 text-emerald-600 dark:text-emerald-400",
  reply_received:  "bg-amber-100 dark:bg-amber-900/30 text-amber-600 dark:text-amber-400",
  post_liked:      "bg-pink-100 dark:bg-pink-900/30 text-pink-600 dark:text-pink-400",
  post_commented:  "bg-teal-100 dark:bg-teal-900/30 text-teal-600 dark:text-teal-400",
}

function LeadStatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    contacted:  "bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400",
    converted:  "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400",
    pending:    "bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400",
    replied:    "bg-violet-100 text-violet-700 dark:bg-violet-900/30 dark:text-violet-400",
    skipped:    "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400",
  }
  const key = status?.toLowerCase() || "pending"
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold uppercase tracking-wide ${map[key] ?? map.pending}`}>
      {status || "pending"}
    </span>
  )
}

function ActivityModal({ lead, onClose }: { lead: Lead; onClose: () => void }) {
  const [logs, setLogs] = useState<LeadActivity[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    getLeadTimeline(lead.id)
      .then(setLogs)
      .catch(() => setLogs([]))
      .finally(() => setLoading(false))
  }, [lead.id])

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4">
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-2xl w-full max-w-lg max-h-[80vh] flex flex-col">
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200 dark:border-slate-800">
          <div>
            <h2 className="font-semibold text-slate-800 dark:text-slate-100">{lead.name}</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{lead.company || "Activity Timeline"}</p>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 flex items-center justify-center rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500 transition-colors"
          >
            <X size={16} />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-6 py-4">
          {loading ? (
            <div className="flex justify-center py-10">
              <div className="w-7 h-7 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
            </div>
          ) : logs.length === 0 ? (
            <div className="flex flex-col items-center py-12 text-center">
              <Activity size={32} className="text-slate-300 dark:text-slate-600 mb-3" />
              <p className="text-slate-500 dark:text-slate-400 text-sm">No activity recorded yet</p>
            </div>
          ) : (
            <div className="relative">
              <div className="absolute left-4 top-0 bottom-0 w-px bg-slate-200 dark:bg-slate-700" />
              <div className="space-y-1">
                {logs.map((log, i) => {
                  const Icon = actionIconMap[log.action] ?? Activity
                  const colorClass = actionColorMap[log.action] ?? "bg-slate-100 dark:bg-slate-800 text-slate-500"
                  return (
                    <div key={i} className="relative flex gap-4 pl-10">
                      <div className={`absolute left-0 w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 ${colorClass}`}>
                        <Icon size={14} />
                      </div>
                      <div className="flex-1 min-w-0 pb-4 border-b border-slate-100 dark:border-slate-800 last:border-0 last:pb-0">
                        <div className="flex items-start justify-between gap-2">
                          <p className="text-sm font-medium text-slate-800 dark:text-slate-100">{formatAction(log.action)}</p>
                          <span className="text-xs text-slate-400 dark:text-slate-500 whitespace-nowrap flex-shrink-0">{formatDate(log.created_at)}</span>
                        </div>
                        {log.target && (
                          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5 truncate">{log.target}</p>
                        )}
                        {log.status && (
                          <span className="inline-block mt-1 px-2 py-0.5 bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 text-[10px] rounded-md font-medium">
                            {log.status}
                          </span>
                        )}
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

export default function Leads() {

  const router = useRouter()
  const [leads,           setLeads]           = useState<Lead[]>([])
  const [campaigns,       setCampaigns]       = useState<Campaign[]>([])
  const [name,            setName]            = useState("")
  const [company,         setCompany]         = useState("")
  const [campaignId,      setCampaignId]      = useState<number | "">("")
  const [linkedinUrl,     setLinkedinUrl]     = useState("")
  const [engagement,      setEngagement]      = useState<LeadEngagement[]>([])
  const [engLoading,      setEngLoading]      = useState(false)
  const [engSearch,       setEngSearch]       = useState("")
  const [searchResults,   setSearchResults]   = useState<LeadEngagement[] | null>(null)
  const [activeLead,      setActiveLead]      = useState<Lead | null>(null)

  // ── localStorage draft persistence ────────────────────────────────────────
  const DRAFT_KEY = "lead_form_draft"

  const saveDraft = useCallback((
    n: string, co: string, cId: number | "", url: string
  ) => {
    localStorage.setItem(DRAFT_KEY, JSON.stringify({ name: n, company: co, campaignId: cId, linkedinUrl: url }))
  }, [])

  const clearDraft = () => localStorage.removeItem(DRAFT_KEY)
  // ─────────────────────────────────────────────────────────────────────────

  const fetchLeads = async () => {
    const data = await getLeads()
    setLeads(data)
  }

  const fetchEngagement = useCallback(async () => {
    setEngLoading(true)
    try {
      setEngagement(await getLeadEngagement())
    } catch { /* ignore */ }
    setEngLoading(false)
  }, [])

  const handleCreate = async () => {
    const selectedCampaign = campaigns.find((c) => c.id === campaignId)
    await createLead({
      name,
      company,
      campaign: selectedCampaign?.name ?? "",
      campaign_id: campaignId !== "" ? campaignId : undefined,
      linkedin_url: linkedinUrl,
    })
    setName("")
    setCompany("")
    setCampaignId("")
    setLinkedinUrl("")
    clearDraft()
    fetchLeads()
  }

  const handleDelete = async (id: number) => {
    await deleteLead(id)
    fetchLeads()
  }

  useEffect(() => {
    const token = localStorage.getItem("token")
    if (!token) {
      router.push("/login")
      return
    }

    // Restore draft from localStorage
    try {
      const raw = localStorage.getItem(DRAFT_KEY)
      if (raw) {
        const draft = JSON.parse(raw)
        if (draft.name)        setName(draft.name)
        if (draft.company)     setCompany(draft.company)
        if (draft.campaignId !== undefined) setCampaignId(draft.campaignId)
        if (draft.linkedinUrl) setLinkedinUrl(draft.linkedinUrl)
      }
    } catch { /* ignore corrupted draft */ }

    fetchLeads()
    fetchEngagement()
    getCampaigns().then(setCampaigns).catch(() => {})
  }, [])

  // debounced engagement search
  useEffect(() => {
    if (!engSearch.trim()) { setSearchResults(null); return }
    const timer = setTimeout(async () => {
      try {
        const rows = await searchLeadActivity(engSearch)
        setSearchResults(rows.map(r => ({ ...r, connections: r.connected })))
      } catch { setSearchResults([]) }
    }, 350)
    return () => clearTimeout(timer)
  }, [engSearch])

  return (
    <div className="flex h-screen bg-slate-50 dark:bg-slate-950 overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        <Navbar />
        <main className="flex-1 overflow-y-auto p-6 lg:p-8">

          {/* Page header */}
          <div className="flex items-start justify-between mb-8">
            <div>
              <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100">Leads</h1>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
                Manage your outreach leads and track engagement
              </p>
            </div>
          </div>

          {/* Add Lead form */}
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm mb-6">
            <div className="flex items-center gap-2 mb-5">
              <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-emerald-100 dark:bg-emerald-900/40">
                <Users size={16} className="text-emerald-600 dark:text-emerald-400" />
              </div>
              <h2 className="font-semibold text-slate-800 dark:text-slate-100">Add Lead</h2>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1.5">Name</label>
                <input
                  type="text"
                  placeholder="Full name"
                  value={name}
                  onChange={(e) => { setName(e.target.value); saveDraft(e.target.value, company, campaignId, linkedinUrl) }}
                  className="w-full h-9 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-700 dark:text-slate-300 outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1.5">Company</label>
                <input
                  type="text"
                  placeholder="Company name"
                  value={company}
                  onChange={(e) => { setCompany(e.target.value); saveDraft(name, e.target.value, campaignId, linkedinUrl) }}
                  className="w-full h-9 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-700 dark:text-slate-300 outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1.5">Campaign</label>
                <select
                  value={campaignId}
                  onChange={(e) => {
                    const val = e.target.value === "" ? "" : Number(e.target.value)
                    setCampaignId(val as number | "")
                    saveDraft(name, company, val as number | "", linkedinUrl)
                  }}
                  className="w-full h-9 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-700 dark:text-slate-300 outline-none focus:ring-2 focus:ring-blue-500 appearance-none"
                >
                  <option value="">— Select campaign —</option>
                  {campaigns.map((c) => (
                    <option key={c.id} value={c.id}>{c.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1.5">LinkedIn Profile URL</label>
                <input
                  type="url"
                  placeholder="https://linkedin.com/in/..."
                  value={linkedinUrl}
                  onChange={(e) => { setLinkedinUrl(e.target.value); saveDraft(name, company, campaignId, e.target.value) }}
                  className="w-full h-9 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-700 dark:text-slate-300 outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
              </div>
              <div className="flex items-end">
                <button
                  onClick={handleCreate}
                  className="flex items-center gap-2 h-9 px-4 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium transition-colors w-full justify-center"
                >
                  <Plus size={15} />
                  Add Lead
                </button>
              </div>
            </div>
          </div>

          {/* Lead Engagement Summary */}
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm mb-6">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-blue-100 dark:bg-blue-900/40">
                  <Activity size={16} className="text-blue-600 dark:text-blue-400" />
                </div>
                <div>
                  <h2 className="font-semibold text-slate-800 dark:text-slate-100">Lead Engagement Summary</h2>
                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">Top leads by recent activity</p>
                </div>
              </div>
              <div className="relative w-64">
                <Search size={13} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" />
                <input
                  type="text"
                  placeholder="Search by name or LinkedIn URL…"
                  value={engSearch}
                  onChange={(e) => setEngSearch(e.target.value)}
                  className="w-full h-9 pl-9 pr-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-700 dark:text-slate-300 outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                />
              </div>
            </div>

            {engLoading ? (
              <div className="flex justify-center py-8">
                <div className="w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
              </div>
            ) : (() => {
              const rows = searchResults ?? engagement
              if (rows.length === 0) {
                return (
                  <p className="text-sm text-slate-400 dark:text-slate-500 py-4 text-center">
                    {engSearch ? "No leads match your search." : "No engagement data yet."}
                  </p>
                )
              }
              return (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-slate-100 dark:border-slate-800 text-slate-500 dark:text-slate-400 text-xs uppercase tracking-wide">
                        <th className="text-left pb-3 font-medium">Lead</th>
                        <th className="text-center pb-3 px-3 font-medium">Connections</th>
                        <th className="text-center pb-3 px-3 font-medium">Messages</th>
                        <th className="text-center pb-3 px-3 font-medium">Visits</th>
                        <th className="text-center pb-3 px-3 font-medium">Likes</th>
                        <th className="text-center pb-3 px-3 font-medium">Comments</th>
                        <th className="text-left pb-3 px-3 font-medium">Last Action</th>
                        <th className="text-left pb-3 px-3 font-medium">Last Activity</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {rows.map((row, i) => {
                        const matchedLead = leads.find((l) => l.linkedin_url === row.target)
                        const displayName = matchedLead?.name || (() => {
                          try { return new URL(row.target).pathname.replace(/^\/in\//, "").replace(/\/$/, "") || row.target }
                          catch { return row.target }
                        })()
                        return (
                          <tr key={i} className="hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors">
                            <td className="py-3 pr-3">
                              <p className="font-medium text-slate-700 dark:text-slate-200 truncate max-w-[160px]" title={row.target}>{displayName}</p>
                              {matchedLead && (
                                <p className="text-[11px] text-slate-400 dark:text-slate-500 truncate max-w-[160px]">{row.target}</p>
                              )}
                            </td>
                            {(["connections","messages","visits","likes","comments"] as const).map((key) => {
                              const colorMap: Record<string, string> = {
                                connections: "text-blue-600 dark:text-blue-400",
                                messages:    "text-emerald-600 dark:text-emerald-400",
                                visits:      "text-orange-500 dark:text-orange-400",
                                likes:       "text-pink-600 dark:text-pink-400",
                                comments:    "text-teal-600 dark:text-teal-400",
                              }
                              const val = row[key]
                              return (
                                <td key={key} className="py-3 px-3 text-center">
                                  {val > 0
                                    ? <span className={`font-semibold tabular-nums ${colorMap[key]}`}>{val}</span>
                                    : <span className="text-slate-300 dark:text-slate-600">—</span>}
                                </td>
                              )
                            })}
                            <td className="py-3 px-3">
                              <span className="text-xs text-slate-600 dark:text-slate-300">
                                {row.last_action ? row.last_action.split("_").map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(" ") : "—"}
                              </span>
                            </td>
                            <td className="py-3 px-3">
                              <div className="flex items-center gap-1 text-xs text-slate-400 dark:text-slate-500">
                                <Clock size={11} />
                                {row.last_activity ? formatDate(row.last_activity) : "—"}
                              </div>
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              )
            })()}
          </div>

          {/* Leads Table */}
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
              <h2 className="font-semibold text-slate-800 dark:text-slate-100">All Leads</h2>
              <span className="text-xs text-slate-500 dark:text-slate-400">{leads.length} total</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800">
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Name</th>
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Company</th>
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Campaign</th>
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Status</th>
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Last Action</th>
                    <th className="px-5 py-3.5 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Last Activity</th>
                    <th className="px-5 py-3.5 text-right text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {leads.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="px-5 py-10 text-center text-slate-400 dark:text-slate-500 text-sm">
                        No leads yet. Add your first lead above.
                      </td>
                    </tr>
                  ) : leads.map((lead) => (
                    <tr key={lead.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors">
                      <td className="px-5 py-4">
                        <div className="flex items-center gap-1.5">
                          <span className="font-medium text-slate-800 dark:text-slate-100">{lead.name}</span>
                          {lead.linkedin_url && (
                            <a
                              href={lead.linkedin_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-slate-400 hover:text-blue-500 transition-colors"
                              title="View LinkedIn Profile"
                            >
                              <ExternalLink size={12} />
                            </a>
                          )}
                        </div>
                      </td>
                      <td className="px-5 py-4 text-slate-600 dark:text-slate-300">{lead.company || "—"}</td>
                      <td className="px-5 py-4 text-slate-600 dark:text-slate-300">{lead.campaign || "—"}</td>
                      <td className="px-5 py-4"><LeadStatusBadge status={lead.status} /></td>
                      <td className="px-5 py-4">
                        <span className="text-xs text-slate-500 dark:text-slate-400">
                          {formatAction(lead.last_action ?? null)}
                        </span>
                      </td>
                      <td className="px-5 py-4">
                        <div className="flex items-center gap-1 text-xs text-slate-500 dark:text-slate-400">
                          <Clock size={11} />
                          {formatDate(lead.last_activity ?? null)}
                        </div>
                      </td>
                      <td className="px-5 py-4">
                        <div className="flex justify-end gap-1.5">
                          <button
                            onClick={() => setActiveLead(lead)}
                            title="View activity timeline"
                            className="flex items-center gap-1.5 h-8 px-3 rounded-lg bg-blue-50 hover:bg-blue-100 dark:bg-blue-900/20 dark:hover:bg-blue-900/40 text-blue-600 dark:text-blue-400 text-xs font-medium transition-colors"
                          >
                            <Eye size={13} />
                            Activity
                          </button>
                          <button
                            onClick={() => handleDelete(lead.id)}
                            title="Delete lead"
                            className="flex items-center justify-center w-8 h-8 rounded-lg bg-slate-100 hover:bg-red-100 dark:bg-slate-800 dark:hover:bg-red-900/30 text-slate-500 hover:text-red-600 dark:text-slate-400 dark:hover:text-red-400 transition-colors"
                          >
                            <Trash2 size={14} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

        </main>
      </div>

      {activeLead && (
        <ActivityModal lead={activeLead} onClose={() => setActiveLead(null)} />
      )}
    </div>
  )
}