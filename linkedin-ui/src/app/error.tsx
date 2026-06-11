"use client"

import { useEffect } from "react"

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string }
  reset: () => void
}) {
  useEffect(() => {
    console.error("[App Error Boundary]", error)
  }, [error])

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950 text-white p-6">
      <div className="max-w-lg w-full rounded-2xl border border-slate-700 bg-slate-900 p-6 space-y-4">
        <h2 className="text-xl font-semibold">Something went wrong</h2>
        <p className="text-sm text-slate-300">
          The application hit an unexpected error. You can retry without leaving this page.
        </p>
        <button
          onClick={() => reset()}
          className="h-10 px-4 rounded-lg bg-blue-600 hover:bg-blue-700 text-sm font-medium"
        >
          Try again
        </button>
      </div>
    </div>
  )
}
