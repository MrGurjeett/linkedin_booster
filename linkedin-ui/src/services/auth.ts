import { BASE_URL } from "./api"

interface AuthResponse {
  access_token?: string
}

export interface CurrentUser {
  id: number
  email: string
  is_active: boolean
  is_approved: boolean
  is_admin: boolean
  created_at?: string
}

interface RegisterPayload {
  email: string
  password: string
  invite_code?: string
}

export function clearAuthCache(): void {
  localStorage.removeItem("token")
  localStorage.removeItem("user")
}

export async function login(email: string, password: string): Promise<string> {
  const res = await fetch(`${BASE_URL}/login`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      email,
      password
    })
  })

  if (!res.ok) {
    let message = "Invalid email or password"
    try {
      const payload = await res.json()
      if (payload?.detail) message = String(payload.detail)
    } catch {
      // keep default fallback message
    }
    throw new Error(message)
  }

  const data: AuthResponse = await res.json()

  if (data.access_token) {
    // Store the token immediately
    localStorage.setItem("token", data.access_token)
    
    // Also try to fetch and store user info
    try {
      const userRes = await fetch(`${BASE_URL}/me`, {
        method: "GET",
        headers: {
          "Authorization": `Bearer ${data.access_token}`
        }
      })
      if (userRes.ok) {
        const user = await userRes.json()
        localStorage.setItem("user", JSON.stringify(user))
      }
    } catch {
      // Non-critical: user fetch failed, but login still succeeds
    }
    
    return data.access_token
  }

  throw new Error("Invalid login response")
}

export function getToken(): string | null {
  return localStorage.getItem("token")
}

export function isAuthenticated(): boolean {
  return !!getToken()
}

export async function register(data: RegisterPayload): Promise<void> {
  const res = await fetch(`${BASE_URL}/register`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(data)
  })

  if (!res.ok) {
    const text = await res.text().catch(() => "Registration failed")
    throw new Error(text || "Registration failed")
  }
}

export async function logout(): Promise<void> {
  try {
    const token = getToken()
    await fetch(`${BASE_URL}/logout`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    })
  } catch {
    // Best-effort server logout marker; local logout still proceeds.
  } finally {
    clearAuthCache()
  }
}

export async function authFetch(url: string, options: RequestInit = {}) {
  const token = getToken()

  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string> || {})
  }

  if (token) {
    headers["Authorization"] = `Bearer ${token}`
  }

  return fetch(url, {
    ...options,
    headers
  })
}

export async function getCurrentUser(): Promise<CurrentUser> {
  const token = getToken()

  const res = await fetch(`${BASE_URL}/me`, {
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
  })

  if (!res.ok) {
    throw new Error("Unable to load current user")
  }

  return res.json() as Promise<CurrentUser>
}