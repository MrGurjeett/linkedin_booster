"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import toast from "react-hot-toast"
import Sidebar from "../../../components/sidebar/sidebar"
import Navbar from "../../../components/navbar/navbar"
import { authGuard } from "../../../utils/authGuard"
import { getCurrentUser } from "../../../services/auth"
import {
  getAutomationLimits,
  updateAutomationLimits,
  type AutomationLimitsUpdate,
} from "../../../services/admin"

interface FormState {
  connection_limit: string
  message_limit: string
  profile_visit_limit: string
  like_limit: string
  comment_limit: string
}

const FIELDS: { key: keyof FormState; label: string; min: number; max: number }[] = [
  { key: "connection_limit",    label: "Daily Connections",    min: 1, max: 100 },
  { key: "message_limit",       label: "Daily Messages",       min: 1, max: 200 },
  { key: "profile_visit_limit", label: "Daily Profile Visits", min: 1, max: 500 },
  { key: "like_limit",          label: "Daily Likes",          min: 1, max: 500 },
  { key: "comment_limit",       label: "Daily Comments",       min: 1, max: 100 },
]

const DEFAULTS: FormState = {
  connection_limit:    "15",
  message_limit:       "20",
  profile_visit_limit: "80",
  like_limit:          "30",
  comment_limit:       "10",
}

export default function AdminLimitsPage() {
  const router = useRouter()
  const [form, setForm] = useState<FormState>(DEFAULTS)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const token = authGuard(router)
    if (!token) return

    getCurrentUser()
      .then((u) => {
        if (!u.is_admin) {
          router.replace("/dashboard")
          return
        }
        return getAutomationLimits()
          .then((limits) => {
            setForm({
              connection_limit:    String(limits.connection_limit),
              message_limit:       String(limits.message_limit),
              profile_visit_limit: String(limits.profile_visit_limit),
              like_limit:          String(limits.like_limit),
              comment_limit:       String(limits.comment_limit),
            })
          })
          .catch(() => toast.error("Failed to load current limits"))
      })
      .catch(() => router.replace("/dashboard"))
      .finally(() => setLoading(false))
  }, [router])

  const handleChange = (key: keyof FormState, value: string) => {
    setForm((prev) => ({ ...prev, [key]: value }))
  }

  const handleSave = async () => {
    const parsed: AutomationLimitsUpdate = {
      connection_limit:    parseInt(form.connection_limit,    10),
      message_limit:       parseInt(form.message_limit,       10),
      profile_visit_limit: parseInt(form.profile_visit_limit, 10),
      like_limit:          parseInt(form.like_limit,          10),
      comment_limit:       parseInt(form.comment_limit,       10),
    }

    for (const [k, v] of Object.entries(parsed)) {
      if (isNaN(v) || v < 1) {
        toast.error(`Invalid value for ${k}`)
        return
      }
    }

    setSaving(true)
    try {
      await updateAutomationLimits(parsed)
      toast.success("Safety limits saved")
    } catch {
      toast.error("Failed to save limits")
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="flex h-screen bg-gray-950 text-white overflow-hidden">
      <Sidebar />
      <div className="flex flex-col flex-1 overflow-hidden">
        <Navbar />
        <main className="flex-1 overflow-y-auto p-6">
          <div className="max-w-xl mx-auto">
            <h1 className="text-2xl font-bold mb-1">LinkedIn Safety Limits</h1>
            <p className="text-gray-400 text-sm mb-6">
              Global daily caps per LinkedIn account. Campaigns will be paused once
              any cap is reached to protect the account from LinkedIn restrictions.
            </p>

            {loading ? (
              <p className="text-gray-400">Loading limits…</p>
            ) : (
              <div className="bg-gray-900 rounded-xl border border-gray-800 p-6 space-y-5">
                {FIELDS.map(({ key, label, min, max }) => (
                  <div key={key}>
                    <label
                      htmlFor={key}
                      className="block text-sm font-medium text-gray-300 mb-1"
                    >
                      {label}
                    </label>
                    <input
                      id={key}
                      type="number"
                      min={min}
                      max={max}
                      value={form[key]}
                      onChange={(e) => handleChange(key, e.target.value)}
                      className="w-full rounded-lg bg-gray-800 border border-gray-700 px-3 py-2 text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
                    />
                    <p className="text-xs text-gray-500 mt-0.5">Range: {min} – {max}</p>
                  </div>
                ))}

                <button
                  onClick={handleSave}
                  disabled={saving}
                  className="w-full mt-2 py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 font-semibold transition-colors"
                >
                  {saving ? "Saving…" : "Save Limits"}
                </button>
              </div>
            )}
          </div>
        </main>
      </div>
    </div>
  )
}
