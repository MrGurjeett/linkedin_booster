import { apiFetch, authHeaders } from "./api"

export interface DashboardStats {
  connections: number
  messages: number
  replies: number
  visits: number
  likes: number
  comments: number
}

export interface DayPoint { day: string; value: number }

export interface DashboardAnalytics extends DashboardStats {
  trend: {
    connections: number | null
    messages:    number | null
    replies:     number | null
    visits:      number | null
    likes:       number | null
    comments:    number | null
  }
  sparklines: {
    connections: DayPoint[]
    messages:    DayPoint[]
    replies:     DayPoint[]
    visits:      DayPoint[]
    likes:       DayPoint[]
    comments:    DayPoint[]
  }
}

export const getDashboardStats = () =>
  apiFetch<DashboardStats>("/dashboard/stats", { headers: authHeaders() })

export const getDashboardAnalytics = (range: "7d" | "30d" | "90d" = "7d") =>
  apiFetch<DashboardAnalytics>(`/dashboard/analytics?range=${range}`, { headers: authHeaders() })
