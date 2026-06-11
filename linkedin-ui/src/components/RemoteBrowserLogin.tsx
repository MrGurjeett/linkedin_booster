"use client";

import React, { useEffect, useState, useCallback } from "react";
import { AlertCircle, Loader, CheckCircle, XCircle } from "lucide-react";
import { apiFetch } from "../services/api";

interface RemoteBrowserLoginProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (sessionPath: string, accountData: any) => void;
  accountId: number;
  vncServerUrl?: string; // Optional override for VNC server URL
}

type LoginEvent = "init" | "browser_ready" | "status" | "login_success" | "login_failed" | "error";

interface LoginMessage {
  event: LoginEvent;
  account_id?: number;
  message?: string;
  vnc_url?: string;
  display?: string;
  status?: string;
  session_path?: string;
  detail?: string;
}

interface LoginSessionResponse {
  session_token?: string;
  token?: string;
  account_id?: number;
  status?: string;
  [key: string]: unknown; // Allow additional properties
}

export const RemoteBrowserLogin: React.FC<RemoteBrowserLoginProps> = ({
  isOpen,
  onClose,
  onSuccess,
  accountId,
  vncServerUrl = "http://localhost:6080/vnc.html",
}) => {
  const [sessionToken, setSessionToken] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string>("Initializing...");
  // Construct VNC URL based on current hostname instead of hardcoded localhost
  const getDefaultVncUrl = () => {
    if (typeof window === "undefined") return vncServerUrl;
    // Serve noVNC through nginx (/novnc/) to avoid mixed-content issues on HTTPS.
    const origin = window.location.origin;
    return `${origin}/novnc/vnc.html?path=websockify&autoconnect=true&resize=scale&reconnect=true`;
  };
  const [vncUrl, setVncUrl] = useState<string>(getDefaultVncUrl());
  const [isLoading, setIsLoading] = useState(true);
  const [isError, setIsError] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string>("");
  const [isSuccess, setIsSuccess] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string>("");
  const [ws, setWs] = useState<WebSocket | null>(null);

  // Initialize session and WebSocket connection
  useEffect(() => {
    if (!isOpen) return;

    const initializeSession = async () => {
      try {
        setIsLoading(true);
        setIsError(false);
        setIsSuccess(false);
        
        // Get browser session token from backend using apiFetch
        // apiFetch automatically includes JWT token from localStorage
        const data = await apiFetch<LoginSessionResponse>("/browser/start-login", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ account_id: accountId }),
        });
        
        const typedData = data as LoginSessionResponse;
        const token = typedData.session_token || typedData.token;
        
        if (!token) {
          throw new Error("No session token received from server");
        }

        setSessionToken(token);
        setStatusMessage("Connecting to remote browser...");

        // Connect to WebSocket - CRITICAL: use /api/ws/browser/{token} endpoint
        const wsProtocol = window.location.protocol === "https:" ? "wss:" : "ws:";
        const wsHost = window.location.host;
        const wsUrl = `${wsProtocol}//${wsHost}/api/ws/browser/${token}`;
        console.log("[RemoteBrowserLogin] WebSocket URL:", wsUrl);
        const websocket = new WebSocket(wsUrl);

        websocket.onopen = () => {
          console.log("[RemoteBrowserLogin] WebSocket connected");
          setStatusMessage("Connecting to remote browser...");
        };

        websocket.onmessage = (event) => {
          try {
            const message: LoginMessage = JSON.parse(event.data);
            console.log("[RemoteBrowserLogin] Received event:", message.event, message);

            switch (message.event) {
              case "init":
                setStatusMessage("Initializing session...");
                break;

              case "browser_ready":
                setStatusMessage(
                  message.message ||
                    "Browser is ready. Use the window below to log in to LinkedIn."
                );
                // Use VNC URL from backend if available, otherwise use frontend-computed URL
                if (message.vnc_url) {
                  console.log("[RemoteBrowserLogin] Using VNC URL from backend:", message.vnc_url);
                  setVncUrl(message.vnc_url);
                } else {
                  // Fallback: serve noVNC through nginx (/novnc/) to avoid mixed-content issues
                  const origin = window.location.origin;
                  const fallbackUrl = `${origin}/novnc/vnc.html?path=websockify&autoconnect=true&resize=scale&reconnect=true`;
                  console.log("[RemoteBrowserLogin] Using fallback VNC URL:", fallbackUrl);
                  setVncUrl(fallbackUrl);
                }
                setIsLoading(false);
                break;

              case "status":
                setStatusMessage(message.message || "Processing...");
                break;

              case "login_success":
                setIsSuccess(true);
                setSuccessMessage(
                  message.message || "LinkedIn login successful!"
                );
                setStatusMessage("Login completed successfully!");
                
                // Wait a moment for user to see success message
                setTimeout(() => {
                  onSuccess(message.session_path || "", {
                    account_id: accountId,
                    status: message.status,
                    vnc_url: message.vnc_url,
                  });
                  onClose();
                }, 2000);
                break;

              case "login_failed":
                setIsError(true);
                setErrorMessage(
                  message.message ||
                    "Login failed. Please check your credentials and try again."
                );
                setStatusMessage(`Error: ${message.status}`);
                break;

              case "error":
                setIsError(true);
                setErrorMessage(message.message || "An unexpected error occurred");
                setStatusMessage("Error occurred");
                break;
            }
          } catch (err) {
            console.error("[RemoteBrowserLogin] Error parsing message:", err);
          }
        };

        websocket.onerror = (error) => {
          console.error("[RemoteBrowserLogin] WebSocket error:", error);
          setIsError(true);
          setErrorMessage("Connection error. Please try again.");
          setStatusMessage("Connection error");
        };

        websocket.onclose = () => {
          console.log("[RemoteBrowserLogin] WebSocket closed");
          setWs(null);
        };

        setWs(websocket);
      } catch (err) {
        console.error("[RemoteBrowserLogin] Initialization error:", err);
        setIsError(true);
        
        let message = "Failed to initialize session";
        if (err instanceof Error) {
          message = err.message;
          // Handle specific auth errors
          if (message.includes("401")) {
            message = "Session expired. Please log in again.";
          } else if (message.includes("404")) {
            message = "Account not found.";
          }
        }
        
        setErrorMessage(message);
        setStatusMessage("Initialization failed");
      }
    };

    initializeSession();

    return () => {
      if (ws) {
        ws.close();
        setWs(null);
      }
    };
  }, [isOpen, accountId, onClose, onSuccess]);

  // Close handler
  const handleClose = useCallback(() => {
    if (ws) {
      ws.close();
      setWs(null);
    }
    onClose();
  }, [ws, onClose]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50">
      <div className="flex flex-col w-11/12 h-5/6 max-w-4xl bg-white rounded-lg shadow-xl">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200">
          <h2 className="text-xl font-semibold text-gray-900">
            LinkedIn Login - Remote Browser
          </h2>
          <button
            onClick={handleClose}
            className="text-gray-500 hover:text-gray-700"
          >
            ✕
          </button>
        </div>

        {/* Status Bar */}
        <div className="px-6 py-3 bg-gray-50 border-b border-gray-200">
          <div className="flex items-center gap-2">
            {isLoading && !isSuccess && !isError && (
              <>
                <Loader className="w-4 h-4 animate-spin text-blue-500" />
                <span className="text-sm text-gray-700">{statusMessage}</span>
              </>
            )}
            {isSuccess && (
              <>
                <CheckCircle className="w-4 h-4 text-green-500" />
                <span className="text-sm text-green-700">{successMessage}</span>
              </>
            )}
            {isError && (
              <>
                <XCircle className="w-4 h-4 text-red-500" />
                <span className="text-sm text-red-700">{statusMessage}</span>
              </>
            )}
          </div>
          {!isLoading && !isSuccess && !isError && (
            <div className="text-xs text-gray-600 mt-1">
              Display: <code className="bg-gray-100 px-1 rounded">{sessionToken ? "Virtual Display" : "N/A"}</code>
            </div>
          )}
        </div>

        {/* Main Content */}
        <div className="flex-1 overflow-hidden relative bg-gray-900">
          {isError && (
            <div className="absolute inset-0 flex flex-col items-center justify-center z-10 bg-white">
              <AlertCircle className="w-12 h-12 text-red-500 mb-4" />
              <h3 className="text-lg font-semibold text-gray-900 mb-2">
                Login Failed
              </h3>
              <p className="text-gray-700 text-center max-w-md mb-4">
                {errorMessage}
              </p>
              <button
                onClick={handleClose}
                className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
              >
                Close
              </button>
            </div>
          )}

          {isSuccess && (
            <div className="absolute inset-0 flex flex-col items-center justify-center z-10 bg-white">
              <CheckCircle className="w-12 h-12 text-green-500 mb-4" />
              <h3 className="text-lg font-semibold text-gray-900 mb-2">
                Login Successful
              </h3>
              <p className="text-gray-700 text-center">
                {successMessage}
              </p>
            </div>
          )}

          {!isError && !isSuccess && (
            <>
              {isLoading && (
                <div className="absolute inset-0 flex items-center justify-center z-10 bg-gray-900">
                  <div className="text-center">
                    <Loader className="w-8 h-8 animate-spin text-blue-400 mb-3 mx-auto" />
                    <p className="text-white text-sm">{statusMessage}</p>
                  </div>
                </div>
              )}

              {/* VNC iFrame */}
              <iframe
                key={vncUrl}
                src={vncUrl}
                title="LinkedIn Login - Remote Browser"
                className="w-full h-full border-none"
                allow="camera; microphone; clipboard-read; clipboard-write"
                sandbox="allow-same-origin allow-scripts allow-popups allow-forms allow-pointer-lock"
                onLoad={() => {
                  console.log("[RemoteBrowserLogin] iframe loaded:", vncUrl);
                }}
                onError={() => {
                  console.error("[RemoteBrowserLogin] iframe failed to load:", vncUrl);
                }}
              />
            </>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-3 bg-gray-50 border-t border-gray-200 flex items-center justify-between">
          <div className="flex items-center gap-2 text-xs text-gray-600">
            <span>🕒 Login timeout: 5 minutes</span>
          </div>
          <button
            onClick={handleClose}
            disabled={isLoading}
            className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50 disabled:opacity-50"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
};
