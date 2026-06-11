import { apiFetch, authHeaders, jsonHeaders } from "./api"

export interface Lead {
  id: number
  name: string
  company: string
  campaign: string
  campaign_id?: number
  linkedin_url: string
  status: string
  last_action?: string
  last_activity?: string
}

export interface LeadCreate {
  name: string
  company: string
  campaign?: string
  campaign_id?: number
  linkedin_url: string
}

export interface LeadActivity {
  action: string
  target: string
  status: string
  created_at: string
}

export interface LeadEngagement {
  target: string
  connections: number
  messages: number
  visits: number
  likes: number
  comments: number
  last_activity?: string
  last_action?: string
}

export const getLeadEngagement = () =>
  apiFetch<LeadEngagement[]>("/leads/engagement", { headers: authHeaders() })

export const getLeads = (campaignId?: number) =>
  apiFetch<Lead[]>(`/leads${campaignId ? `?campaign_id=${campaignId}` : ""}`, {
    headers: authHeaders(),
  })

export const createLead = (data: LeadCreate) =>
  apiFetch<Lead>("/leads", {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify(data),
  })

export const updateLead = (id: number, data: Partial<{ status: string; last_action: string }>) =>
  apiFetch<Lead>(`/leads/${id}`, {
    method: "PUT",
    headers: jsonHeaders(),
    body: JSON.stringify(data),
  })

export const deleteLead = (id: number) =>
  apiFetch<{ message: string }>(`/leads/${id}`, {
    method: "DELETE",
    headers: authHeaders(),
  })

export const getLeadActivity = (
  params: { lead_name?: string; linkedin_url?: string; limit?: number } = {},
) => {
  const qs = new URLSearchParams()
  if (params.lead_name)  qs.set("lead_name",   params.lead_name)
  if (params.linkedin_url) qs.set("linkedin_url", params.linkedin_url)
  if (params.limit !== undefined) qs.set("limit", String(params.limit))
  return apiFetch<LeadActivity[]>(`/leads/activity?${qs.toString()}`, { headers: authHeaders() })
}

export const getLeadTimeline = (leadId: number) =>
  apiFetch<LeadActivity[]>(`/leads/${leadId}/activity`, { headers: authHeaders() })

export interface LeadSummary {
  target: string
  connected: number
  messages: number
  visits: number
  likes: number
  comments: number
  last_activity?: string
  last_action?: string
}

export const getLatestLeadActivity = () =>
  apiFetch<LeadSummary[]>("/leads/latest", { headers: authHeaders() })

export const searchLeadActivity = (q: string) =>
  apiFetch<LeadSummary[]>(`/leads/search?q=${encodeURIComponent(q)}`, { headers: authHeaders() })
