import { apiFetch, authHeaders } from "./api"
import { useSyncExternalStore } from "react"

export interface LinkedInAccount {
  id: number
  user_id: number
  email: string
  linkedin_email?: string | null
  session_path?: string | null
  proxy?: string | null
  proxy_id?: number | null
  status: string
  created_at?: string
}

export interface LinkedInConnectPayload {
  email: string
  password: string
  proxy?: string
}

export interface LinkedInCookieConnectPayload {
  li_at: string
  linkedin_email?: string
  proxy_id?: number
}

export interface LinkedInConnectSessionResponse {
  session_id: string
  ws_url: string
}

export interface RemoteLoginRequest {
  linkedin_email: string
  proxy_id?: number
}

export interface RemoteLoginResponse {
  account_id: number
  ws_url: string
}

export interface ProxyItem {
  id: number
  host: string
  port: number
  username?: string | null
  password?: string | null
  type: string
  status: string
}

export type LinkedInConnectStatus = "idle" | "connecting" | "success" | "error"

export interface LinkedInConnectionState {
  status: LinkedInConnectStatus
  lastError?: string
}

let connectionState: LinkedInConnectionState = { status: "idle" }
const listeners = new Set<() => void>()

const emit = () => {
  listeners.forEach((listener) => listener())
}

export const setLinkedInConnectionState = (next: LinkedInConnectionState) => {
  connectionState = next
  emit()
}

const subscribe = (listener: () => void) => {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

const getSnapshot = () => connectionState

export const useLinkedInConnectionState = () =>
  useSyncExternalStore(subscribe, getSnapshot, getSnapshot)

export const connectLinkedInAccount = async (data: LinkedInConnectPayload) => {
  setLinkedInConnectionState({ status: "connecting" })
  try {
    const response = await apiFetch<{ message: string; account_id: number; email: string; status: string }>("/linkedin/connect", {
      method: "POST",
      headers: {
        ...authHeaders(),
        "Content-Type": "application/json",
      },
      body: JSON.stringify(data),
    })
    setLinkedInConnectionState({ status: "success" })
    return response
  } catch (error) {
    const message = error instanceof Error ? error.message : "LinkedIn connection failed"
    setLinkedInConnectionState({ status: "error", lastError: message })
    throw error
  }
}

export const connectLinkedInWithCookie = async (data: LinkedInCookieConnectPayload) => {
  setLinkedInConnectionState({ status: "connecting" })
  try {
    const response = await apiFetch<{ message: string; account_id: number; email: string; status: string }>("/linkedin/connect-cookie", {
      method: "POST",
      headers: {
        ...authHeaders(),
        "Content-Type": "application/json",
      },
      body: JSON.stringify(data),
    })
    setLinkedInConnectionState({ status: "success" })
    return response
  } catch (error) {
    const message = error instanceof Error ? error.message : "LinkedIn cookie connection failed"
    setLinkedInConnectionState({ status: "error", lastError: message })
    throw error
  }
}

export const startLinkedInRemoteLogin = (account_id: number) =>
  apiFetch<LinkedInConnectSessionResponse>("/linkedin/connect-session", {
    method: "POST",
    headers: {
      ...authHeaders(),
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ account_id }),
  })

export const startRemoteLogin = (data: RemoteLoginRequest) =>
  apiFetch<RemoteLoginResponse>("/linkedin/start-remote-login", {
    method: "POST",
    headers: {
      ...authHeaders(),
      "Content-Type": "application/json",
    },
    body: JSON.stringify(data),
  })

export const getLinkedInAccounts = () =>
  apiFetch<LinkedInAccount[]>("/linkedin/accounts", { headers: authHeaders() })

export const reconnectLinkedInAccount = (id: number, data: LinkedInConnectPayload) =>
  apiFetch<{ message: string; account_id: number; email: string; status: string }>(`/linkedin/${id}/reconnect`, {
    method: "POST",
    headers: {
      ...authHeaders(),
      "Content-Type": "application/json",
    },
    body: JSON.stringify(data),
  })

export const reconnectLinkedInWithCookie = (id: number, data: LinkedInCookieConnectPayload) =>
  apiFetch<{ message: string; account_id: number; email: string; status: string }>(`/linkedin/${id}/reconnect-cookie`, {
    method: "POST",
    headers: {
      ...authHeaders(),
      "Content-Type": "application/json",
    },
    body: JSON.stringify(data),
  })

export const deleteLinkedInAccount = (id: number) =>
  apiFetch<{ message: string; account_id: number }>(`/linkedin/accounts/${id}`, {
    method: "DELETE",
    headers: authHeaders(),
  })

export const getProxies = () =>
  apiFetch<ProxyItem[]>("/proxies", { headers: authHeaders() })

export const assignProxyToLinkedInAccount = (id: number, proxy_id: number) =>
  apiFetch<LinkedInAccount>(`/linkedin/${id}/assign-proxy`, {
    method: "PATCH",
    headers: {
      ...authHeaders(),
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ proxy_id }),
  })
