import { apiFetch, authHeaders, jsonHeaders } from "./api"

export interface Account {
  id: number
  email: string
  status: string
  daily_limit: number
  session_path?: string | null
  connected_at?: string | null
  created_at?: string
  updated_at?: string
}

export interface AccountCreate {
  email: string
  daily_limit: number
}

export interface SessionCheckResult {
  ok: boolean
  valid: boolean
  expired: boolean
  detail: string
  status: "connected" | "session_expired" | "error"
  last_checked: string
}

export const getAccounts = () =>
  apiFetch<Account[]>("/accounts", { headers: authHeaders() })

export const createAccount = (data: AccountCreate) =>
  apiFetch<Account>("/accounts", {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify(data),
  })

export const disconnectAccount = (id: number) =>
  apiFetch<{ message: string }>(`/accounts/${id}/disconnect`, {
    method: "POST",
    headers: authHeaders(),
  })

export const reconnectAccount = (id: number) =>
  apiFetch<{ message: string }>(`/accounts/${id}/reconnect`, {
    method: "POST",
    headers: authHeaders(),
  })

export const checkSessionValidity = (account_id: number) =>
  apiFetch<SessionCheckResult>("/browser/check-session", {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify({ account_id }),
  })
