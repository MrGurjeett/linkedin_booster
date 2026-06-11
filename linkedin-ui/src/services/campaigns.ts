import { apiFetch, authHeaders, jsonHeaders } from "./api"

export interface Campaign {
  id: number
  name: string
  type: string
  status: string
  message?: string
  message_template?: string
  connection_limit?: number
  message_limit?: number
  profile_visit_limit?: number
  like_limit?: number
  comment_limit?: number
}

export interface CampaignStats {
  connections: number
  messages: number
  replies: number
  profile_visits: number
  likes: number
  comments: number
}

export interface CampaignCreate {
  name: string
  message: string
  type: string
  connection_limit?: number
  message_limit?: number
  profile_visit_limit?: number
  like_limit?: number
  comment_limit?: number
}

export interface ActionProgress {
  completed: number
  limit: number
  pct: number
}

export interface CampaignProgress {
  campaign_id: number
  campaign_name: string
  campaign_type: string
  progress: {
    connections: ActionProgress
    messages: ActionProgress
    visits: ActionProgress
    likes: ActionProgress
    comments: ActionProgress
  }
}

export const getCampaigns = () =>
  apiFetch<Campaign[]>("/campaigns", { headers: authHeaders() })

export const getCampaignStats = (id: number) =>
  apiFetch<CampaignStats>(`/campaigns/${id}/stats`, { headers: authHeaders() })

export const createCampaign = (data: CampaignCreate) =>
  apiFetch<Campaign>("/campaigns", {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify(data),
  })

export const startCampaign = (id: number) =>
  apiFetch<{ message: string }>(`/campaigns/${id}/start`, {
    method: "POST",
    headers: authHeaders(),
  })

export const stopCampaign = (id: number) =>
  apiFetch<{ message: string }>(`/campaigns/${id}/stop`, {
    method: "POST",
    headers: authHeaders(),
  })

export const resumeCampaign = (id: number) =>
  apiFetch<{ message: string }>(`/campaigns/${id}/resume`, {
    method: "POST",
    headers: authHeaders(),
  })

export const deleteCampaign = (id: number) =>
  apiFetch<{ message: string }>(`/campaigns/${id}`, {
    method: "DELETE",
    headers: authHeaders(),
  })

export interface CurrentCampaignStats {
  campaign_id: number | null
  campaign_name: string | null
  campaign_status: string | null
  campaign_type: string | null
  connections: number
  messages: number
  replies: number
  visits: number
  likes: number
  comments: number
}

export interface TypeStat {
  type: string
  connections: number
  messages: number
  replies: number
  visits: number
  likes: number
  comments: number
}

export const getCampaignProgress = (id: number) =>
  apiFetch<CampaignProgress>(`/campaigns/${id}/progress`, { headers: authHeaders() })

export const getCurrentCampaignStats = () =>
  apiFetch<CurrentCampaignStats>("/campaigns/current-stats", { headers: authHeaders() })

export const getCampaignTypeStats = () =>
  apiFetch<TypeStat[]>("/campaigns/type-stats", { headers: authHeaders() })
