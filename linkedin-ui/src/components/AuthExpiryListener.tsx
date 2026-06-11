"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import toast from "react-hot-toast";

/**
 * Global listener for auth-expired events.
 * When the API returns 401, this redirects to login and shows a notification.
 */
export default function AuthExpiryListener() {
  const router = useRouter();

  useEffect(() => {
    const handleAuthExpired = (event: Event) => {
      const customEvent = event as CustomEvent<string>;
      const detail = customEvent.detail || "Your session has expired";

      // Show toast notification
      toast.error("Session expired. Please log in again.", {
        duration: 5000,
      });

      // Clear auth state
      if (typeof window !== "undefined") {
        localStorage.removeItem("token");
        localStorage.removeItem("user");
      }

      // Redirect to login after a brief delay
      setTimeout(() => {
        router.push("/login");
      }, 1000);
    };

    if (typeof window !== "undefined") {
      window.addEventListener("auth-expired", handleAuthExpired as EventListener);

      return () => {
        window.removeEventListener(
          "auth-expired",
          handleAuthExpired as EventListener
        );
      };
    }
  }, [router]);

  return null;
}
