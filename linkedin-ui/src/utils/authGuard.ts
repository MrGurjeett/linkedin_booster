import type { AppRouterInstance } from "next/dist/shared/lib/app-router-context.shared-runtime"

export function authGuard(router: AppRouterInstance): string | null {
  const token = typeof window !== "undefined" ? localStorage.getItem("token") : null

  if (!token) {
    router.replace("/login")
    return null
  }

  return token
}
