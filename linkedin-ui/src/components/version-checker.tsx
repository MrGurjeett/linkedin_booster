"use client"

import { useEffect } from "react"
import { getAppVersion } from "../services/version"

const VERSION_POLL_MS = 30000

export default function VersionChecker() {
  useEffect(() => {
    const currentBuildId = process.env.NEXT_PUBLIC_BUILD_ID

    if (!currentBuildId) {
      return
    }

    let cancelled = false

    const checkVersion = async () => {
      try {
        const data = await getAppVersion()
        if (!cancelled && data.build && data.build !== currentBuildId) {
          window.location.reload()
        }
      } catch {
        // Ignore intermittent network issues and keep polling.
      }
    }

    void checkVersion()
    const intervalId = window.setInterval(() => {
      void checkVersion()
    }, VERSION_POLL_MS)

    return () => {
      cancelled = true
      window.clearInterval(intervalId)
    }
  }, [])

  return null
}