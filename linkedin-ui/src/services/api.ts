/**
 * Base API client — single source of truth for the backend URL
 * and shared fetch helpers used by all service modules.
 */

const rawBaseUrl = process.env.NEXT_PUBLIC_API_URL || "/api"

export const BASE_URL = rawBaseUrl.endsWith("/")
  ? rawBaseUrl.slice(0, -1)
  : rawBaseUrl

export const getToken = (): string =>
  typeof window !== "undefined" ? localStorage.getItem("token") ?? "" : ""

export const authHeaders = (): HeadersInit => {
  const token = getToken()
  return token ? { Authorization: `Bearer ${token}` } : {}
}

export const jsonHeaders = (): HeadersInit => {
  const token = getToken()
  return {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  }
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`

  // Always merge JWT token into headers, even if not explicitly provided
  const token = getToken()
  const headers: HeadersInit = {
    ...init?.headers,
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  }

  const finalInit: RequestInit = {
    ...init,
    headers,
  }

  const res = await fetch(`${BASE_URL}${normalizedPath}`, finalInit)

  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText)
    
    // Handle 401 (authentication expired)
    if (res.status === 401) {
      // Clear stored token if authentication failed
      if (typeof window !== "undefined") {
        localStorage.removeItem("token")
        localStorage.removeItem("user")
      }
      // Optionally redirect to login
      if (typeof window !== "undefined" && !path.includes("/login")) {
        const event = new CustomEvent("auth-expired", { detail: text })
        window.dispatchEvent(event)
      }
    }
    
    throw new Error(`API ${res.status}: ${text}`)
  }

  return res.json() as Promise<T>
}