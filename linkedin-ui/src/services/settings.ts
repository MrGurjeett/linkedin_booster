import { apiFetch, authHeaders, jsonHeaders } from "./api"

export interface Settings {
  openai_api_key?: string
  daily_connection_limit?: string | number
  daily_message_limit?: string | number
  daily_profile_visit_limit?: string | number
  daily_like_limit?: string | number
  daily_comment_limit?: string | number
  proxy_server?: string
  action_delay_seconds?: string | number
}

export const getSettings = () =>
  apiFetch<Settings>("/settings", { headers: authHeaders() })

export const saveSettings = (data: Settings) =>
  apiFetch<Settings>("/settings", {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify(data),
  })
