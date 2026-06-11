import { apiFetch, authHeaders, jsonHeaders } from "./api"

export interface NotificationItem {
  id: number
  message: string
  type: string
  is_read: boolean
  created_at: string
}

const fallbackNotifications: NotificationItem[] = [
  {
    id: 1,
    message: "Campaign completed",
    type: "campaign",
    is_read: false,
    created_at: new Date().toISOString(),
  },
  {
    id: 2,
    message: "LinkedIn account connected",
    type: "account",
    is_read: false,
    created_at: new Date(Date.now() - 1000 * 60 * 12).toISOString(),
  },
  {
    id: 3,
    message: "Campaign started",
    type: "campaign",
    is_read: true,
    created_at: new Date(Date.now() - 1000 * 60 * 48).toISOString(),
  },
]

export async function getNotifications(): Promise<NotificationItem[]> {
  try {
    const data = await apiFetch<NotificationItem[]>("/notifications", {
      headers: authHeaders(),
    })
    return Array.isArray(data) ? data : []
  } catch {
    return fallbackNotifications
  }
}

export async function markNotificationsRead(ids: number[]): Promise<void> {
  try {
    await apiFetch<{ success?: boolean }>("/notifications/read", {
      method: "POST",
      headers: jsonHeaders(),
      body: JSON.stringify({ ids }),
    })
  } catch {
    // No-op fallback when backend endpoint is unavailable.
  }
}
