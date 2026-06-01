/** @type {import('next').NextConfig} */
const nextConfig = {
  // API proxy configuration
  // WHY REWRITES:
  // In development, frontend runs on :3000 and backend on :8000.
  // To avoid CORS issues and simplify API calls, we proxy 
  // all /api requests from the frontend to the backend.
  // Frontend code just calls /api/chat/... and Next.js forwards it.
  // In production, you'd use Nginx for this instead.
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: process.env.NEXT_PUBLIC_API_URL 
          ? `${process.env.NEXT_PUBLIC_API_URL}/:path*`
          : 'http://localhost:8000/api/:path*',
      },
    ]
  },
}

module.exports = nextConfig
