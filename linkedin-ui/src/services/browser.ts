import { apiFetch, authHeaders, jsonHeaders } from "./api";

export interface BrowserSession {
  session_token: string;
  display?: string;
  vnc_url?: string;
  account_id: number;
}

export interface RemoteBrowserResponse {
  success: boolean;
  message: string;
  session_token?: string;
  vnc_url?: string;
  display?: string;
}

/**
 * Start a remote browser login session for a LinkedIn account
 */
export async function startBrowserLogin(
  accountId: number
): Promise<BrowserSession> {
  return apiFetch("/browser/start-login", {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify({ account_id: accountId }),
  });
}

/**
 * Get the status of an ongoing browser login session
 */
export async function getBrowserLoginStatus(
  sessionToken: string
): Promise<{
  status: string;
  message: string;
  logged_in: boolean;
}> {
  return apiFetch(`/browser/status/${sessionToken}`, {
    method: "GET",
    headers: authHeaders(),
  });
}

/**
 * Complete a browser login session and store the authentication
 */
export async function completeBrowserLogin(
  sessionToken: string,
  accountId: number
): Promise<{
  success: boolean;
  message: string;
  session_path?: string;
}> {
  return apiFetch("/browser/complete-login", {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify({
      session_token: sessionToken,
      account_id: accountId,
    }),
  });
}

/**
 * Cancel an ongoing browser login session
 */
export async function cancelBrowserLogin(sessionToken: string): Promise<void> {
  return apiFetch(`/browser/cancel/${sessionToken}`, {
    method: "POST",
    headers: authHeaders(),
  });
}

/**
 * Get all available remote browser instances
 */
export async function getAvailableBrowsers(): Promise<
  Array<{
    id: string;
    status: string;
    display: string;
    vnc_url: string;
  }>
> {
  return apiFetch("/browser/available", {
    method: "GET",
    headers: authHeaders(),
  });
}

/**
 * Get the VNC URL for a display
 */
export async function getVncUrl(display: string): Promise<{
  vnc_url: string;
  display: string;
}> {
  return apiFetch("/browser/vnc-url", {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify({ display }),
  });
}
