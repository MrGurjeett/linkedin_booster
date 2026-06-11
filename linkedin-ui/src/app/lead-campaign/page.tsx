"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import Sidebar from "../../components/sidebar/sidebar"
import Navbar from "../../components/navbar/navbar"
import { getCampaigns, startCampaign, stopCampaign, resumeCampaign, deleteCampaign } from "../../services/campaigns"
import { Target, Play, Square, RotateCcw, Trash2, Plus } from "lucide-react"

interface Campaign {
  id: number
  name: string
  type: string
  status: string
  leads_count?: number
  connected?: number
  replied?: number
}

function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    running:  "bg-emerald-100 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-400",
    stopped:  "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400",
    paused:   "bg-amber-100 dark:bg-amber-900/30 text-amber-700 dark:text-amber-400",
    created:  "bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-400",
    completed:"bg-violet-100 dark:bg-violet-900/30 text-violet-700 dark:text-violet-400",
  }
  const cls = map[status?.toLowerCase()] ?? "bg-slate-100 dark:bg-slate-800 text-slate-500"
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium capitalize ${cls}`}>
      {status}
    </span>
  )
}

export default function LeadCampaignPage() {
  const router = useRouter()
  const [campaigns, setCampaigns] = useState<Campaign[]>([])
  const [loading, setLoading] = useState(true)

  const fetchData = async () => {
    setLoading(true)
    try {
      const all = await getCampaigns()
      const leadCampaigns = all.filter((c: Campaign) =>
        c.type?.toLowerCase().includes("lead") || c.type?.toLowerCase() === "lead_generation"
      )
      setCampaigns(leadCampaigns)
    } catch {
      // handle error
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    const token = localStorage.getItem("token")
    if (!token) { router.push("/login"); return }
    fetchData()
  }, [])

  const handleAction = async (action: string, id: number) => {
    if (action === "start") await startCampaign(id)
    else if (action === "stop") await stopCampaign(id)
    else if (action === "resume") await resumeCampaign(id)
    else if (action === "delete") await deleteCampaign(id)
    await fetchData()
  }

  return (
    <div className="flex h-screen bg-slate-50 dark:bg-slate-950 overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        <Navbar />
        <main className="flex-1 overflow-y-auto p-6 lg:p-8">
          {/* Header */}
          <div className="flex items-center justify-between mb-8">
            <div>
              <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">Lead Campaigns</h1>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">Manage your lead generation campaigns</p>
            </div>
            <button
              onClick={() => router.push("/campaigns")}
              className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-xl transition-colors"
            >
              <Plus className="w-4 h-4" />
              New Campaign
            </button>
          </div>

          {/* Table */}
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-100 dark:border-slate-800 flex items-center gap-2">
              <Target className="w-4 h-4 text-slate-400" />
              <span className="text-sm font-medium text-slate-700 dark:text-slate-300">
                {campaigns.length} lead campaign{campaigns.length !== 1 ? "s" : ""}
              </span>
            </div>

            {loading ? (
              <div className="flex items-center justify-center py-20">
                <div className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
              </div>
            ) : campaigns.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-20 text-center">
                <Target className="w-12 h-12 text-slate-300 dark:text-slate-600 mb-3" />
                <p className="text-slate-600 dark:text-slate-400 font-medium">No lead campaigns found</p>
                <p className="text-slate-400 dark:text-slate-600 text-sm mt-1">Create a campaign with type &quot;lead&quot; in the Campaigns section</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead>
                    <tr className="border-b border-slate-100 dark:border-slate-800">
                      {["Campaign", "Status", "Leads", "Connected", "Replied", "Actions"].map(h => (
                        <th key={h} className="px-6 py-3 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wide">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {campaigns.map((c) => (
                      <tr key={c.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/50 transition-colors">
                        <td className="px-6 py-4">
                          <span className="font-medium text-slate-900 dark:text-slate-100 text-sm">{c.name}</span>
                        </td>
                        <td className="px-6 py-4"><StatusBadge status={c.status} /></td>
                        <td className="px-6 py-4 text-sm text-slate-600 dark:text-slate-400">{c.leads_count ?? "—"}</td>
                        <td className="px-6 py-4 text-sm text-slate-600 dark:text-slate-400">{c.connected ?? "—"}</td>
                        <td className="px-6 py-4 text-sm text-slate-600 dark:text-slate-400">{c.replied ?? "—"}</td>
                        <td className="px-6 py-4">
                          <div className="flex items-center gap-1">
                            <button onClick={() => handleAction("start", c.id)} className="p-1.5 rounded-lg hover:bg-emerald-100 dark:hover:bg-emerald-900/30 text-slate-400 hover:text-emerald-600 transition-colors" title="Start"><Play className="w-4 h-4" /></button>
                            <button onClick={() => handleAction("stop", c.id)} className="p-1.5 rounded-lg hover:bg-amber-100 dark:hover:bg-amber-900/30 text-slate-400 hover:text-amber-600 transition-colors" title="Stop"><Square className="w-4 h-4" /></button>
                            <button onClick={() => handleAction("resume", c.id)} className="p-1.5 rounded-lg hover:bg-blue-100 dark:hover:bg-blue-900/30 text-slate-400 hover:text-blue-600 transition-colors" title="Resume"><RotateCcw className="w-4 h-4" /></button>
                            <button onClick={() => handleAction("delete", c.id)} className="p-1.5 rounded-lg hover:bg-red-100 dark:hover:bg-red-900/30 text-slate-400 hover:text-red-600 transition-colors" title="Delete"><Trash2 className="w-4 h-4" /></button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </main>
      </div>
    </div>
  )
}
