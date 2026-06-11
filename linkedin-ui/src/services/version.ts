export interface AppVersion {
  version: string
  build: string
}

export async function getAppVersion(): Promise<AppVersion> {
  const res = await fetch("/api/version", {
    cache: "no-store",
    headers: {
      "Cache-Control": "no-store",
    },
  })

  if (!res.ok) {
    throw new Error(`Version API ${res.status}`)
  }

  return res.json() as Promise<AppVersion>
}