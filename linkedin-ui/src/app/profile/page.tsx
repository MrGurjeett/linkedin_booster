"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import toast from "react-hot-toast"
import Sidebar from "../../components/sidebar/sidebar"
import Navbar from "../../components/navbar/navbar"
import { authGuard } from "../../utils/authGuard"
import { getProfile, updateProfile, type ProfileData } from "../../services/profile"

export default function ProfilePage() {
  const router = useRouter()
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [profile, setProfile] = useState<ProfileData>({
    name: "",
    mobile: "",
    primary_email: "",
    alternate_email: "",
    address: "",
  })

  useEffect(() => {
    const token = authGuard(router)
    if (!token) return

    const loadProfile = async () => {
      try {
        const data = await getProfile()
        setProfile(data)
      } catch {
        toast.error("Failed to load profile")
      } finally {
        setLoading(false)
      }
    }

    void loadProfile()
  }, [router])

  const handleUpdate = async () => {
    setSaving(true)
    try {
      const updated = await updateProfile({
        name: profile.name,
        mobile: profile.mobile,
        alternate_email: profile.alternate_email,
        address: profile.address,
      })
      setProfile(updated)
      toast.success("Profile updated")
    } catch {
      toast.error("Failed to update profile")
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="flex h-screen bg-slate-50 dark:bg-slate-950 overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        <Navbar />
        <main className="flex-1 overflow-y-auto p-6 lg:p-8">
          <div className="mb-6">
            <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100">Profile</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
              Manage your account details.
            </p>
          </div>

          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm max-w-2xl space-y-4">
            {loading ? (
              <p className="text-sm text-slate-500">Loading profile...</p>
            ) : (
              <>
                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1.5">Name</label>
                  <input
                    type="text"
                    value={profile.name}
                    onChange={(e) => setProfile((p) => ({ ...p, name: e.target.value }))}
                    className="w-full h-10 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
                    placeholder="Your name"
                  />
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1.5">Mobile</label>
                  <input
                    type="text"
                    value={profile.mobile}
                    onChange={(e) => setProfile((p) => ({ ...p, mobile: e.target.value }))}
                    className="w-full h-10 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
                    placeholder="+1 555 000 0000"
                  />
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1.5">Primary Email</label>
                  <input
                    type="email"
                    value={profile.primary_email}
                    readOnly
                    className="w-full h-10 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-100 dark:bg-slate-800 text-slate-500"
                  />
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1.5">Alternate Email</label>
                  <input
                    type="email"
                    value={profile.alternate_email}
                    onChange={(e) => setProfile((p) => ({ ...p, alternate_email: e.target.value }))}
                    className="w-full h-10 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
                    placeholder="alternate@company.com"
                  />
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-500 mb-1.5">Address</label>
                  <input
                    type="text"
                    value={profile.address}
                    onChange={(e) => setProfile((p) => ({ ...p, address: e.target.value }))}
                    className="w-full h-10 px-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
                    placeholder="Your address"
                  />
                </div>

                <button
                  onClick={handleUpdate}
                  disabled={saving}
                  className="h-10 px-4 rounded-lg bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-sm font-medium"
                >
                  {saving ? "Updating..." : "Update Profile"}
                </button>
              </>
            )}
          </div>
        </main>
      </div>
    </div>
  )
}
