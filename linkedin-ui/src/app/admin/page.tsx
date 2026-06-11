"use client"

import { useEffect } from "react"
import { useRouter } from "next/navigation"
import { authGuard } from "../../utils/authGuard"

export default function AdminRootPage() {
  const router = useRouter()

  useEffect(() => {
    const token = authGuard(router)
    if (!token) return
    router.replace("/admin/users")
  }, [router])

  return null
}
