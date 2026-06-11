import { apiFetch, authHeaders, jsonHeaders } from "./api"
import { getCurrentUser } from "./auth"

export interface ProfileData {
  name: string
  mobile: string
  primary_email: string
  alternate_email: string
  address: string
}

export interface ProfileUpdatePayload {
  name: string
  mobile: string
  alternate_email: string
  address: string
}

function mapUserToProfile(user: Awaited<ReturnType<typeof getCurrentUser>>): ProfileData {
  return {
    name: "",
    mobile: "",
    primary_email: user.email,
    alternate_email: "",
    address: "",
  }
}

export async function getProfile(): Promise<ProfileData> {
  try {
    return await apiFetch<ProfileData>("/profile", { headers: authHeaders() })
  } catch {
    const me = await getCurrentUser()
    return mapUserToProfile(me)
  }
}

export async function updateProfile(payload: ProfileUpdatePayload): Promise<ProfileData> {
  return apiFetch<ProfileData>("/profile", {
    method: "PATCH",
    headers: jsonHeaders(),
    body: JSON.stringify(payload),
  })
}
