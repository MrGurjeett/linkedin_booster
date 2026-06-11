/** @type {import('next').NextConfig} */
const buildId = process.env.BUILD_ID || Date.now().toString()

const nextConfig = {
  env: {
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || "/api",
    NEXT_PUBLIC_BUILD_ID: buildId,
  },
  generateBuildId: async () => buildId,
  allowedDevOrigins: [
    "http://192.168.29.187:3000"
  ]
}

module.exports = nextConfig
