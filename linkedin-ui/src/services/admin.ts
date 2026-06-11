import { apiFetch, authHeaders } from "./api"

export interface AdminUser {
  id: number
  email: string
  is_active: boolean
  is_approved: boolean
  is_admin: boolean
  created_at?: string
}

export const getAdminUsers = () =>
  apiFetch<AdminUser[]>("/admin/users", { headers: authHeaders() })

export const approveAdminUser = (userId: number) =>
  apiFetch<{ message: string }>(`/admin/users/${userId}/approve`, {
    method: "PATCH",
    headers: authHeaders(),
  })

export const disableAdminUser = (userId: number) =>
  apiFetch<{ message: string }>(`/admin/users/${userId}/disable`, {
    method: "PATCH",
    headers: authHeaders(),
  })

export const enableAdminUser = (userId: number) =>
  apiFetch<{ message: string }>(`/admin/users/${userId}/enable`, {
    method: "PATCH",
    headers: authHeaders(),
  })

export const deleteAdminUser = (userId: number) =>
  apiFetch<{ message: string }>(`/admin/users/${userId}`, {
    method: "DELETE",
    headers: authHeaders(),
  })

// ── Automation Limits ──────────────────────────────────────────────────────

export interface AutomationLimits {
  id: number
  profile_visit_limit: number
  like_limit: number
  comment_limit: number
  connection_limit: number
  message_limit: number
  updated_at?: string
}

export interface AutomationLimitsUpdate {
  profile_visit_limit: number
  like_limit: number
  comment_limit: number
  connection_limit: number
  message_limit: number
}

export const getAutomationLimits = () =>
  apiFetch<AutomationLimits>("/admin/limits", { headers: authHeaders() })

export const updateAutomationLimits = (data: AutomationLimitsUpdate) =>
  apiFetch<AutomationLimits>("/admin/limits", {
    method: "PUT",
    headers: { ...authHeaders(), "Content-Type": "application/json" },
    body: JSON.stringify(data),
  })
