import { apiFetch, authHeaders } from "./api"

export interface LogEntry {
  id: number
  campaign_id?: number
  campaign?: string
  action: string
  target: string
  status: string
  created_at: string
}

export const getLogs = () =>
  apiFetch<LogEntry[]>("/logs", { headers: authHeaders() })
