import type { NextConfig } from 'next'

// Куда проксировать /api: в docker-compose это http://api:8000, локально — http://localhost:8000
const API_URL = process.env.API_URL || 'http://localhost:8000'

const nextConfig: NextConfig = {
  output: 'standalone',
  poweredByHeader: false,
  // потоковый ответ генератора (text/event-stream) не должен буферизоваться сжатием; gzip делает nginx
  compress: false,
  typescript: { ignoreBuildErrors: true }, // типы проверяются отдельно: npm run typecheck
  allowedDevOrigins: ['*.e2b.app', '*.e2b.dev'],
  experimental: {
    cpus: Number(process.env.NEXT_BUILD_CPUS || 1),
    workerThreads: false,
    webpackMemoryOptimizations: true,
  },
  // LOWMEM=1 — сборка на машине с 2 ГБ RAM: без минификации, один поток webpack
  ...(process.env.LOWMEM === '1' && {
    productionBrowserSourceMaps: false,
    webpack: (config: { optimization: { minimize: boolean }; devtool: unknown; parallelism: number; cache: unknown }) => {
      config.optimization.minimize = false
      config.devtool = false
      config.parallelism = 1
      config.cache = false
      return config
    },
  }),
  async rewrites() {
    // фронтенд и API на одном домене: cookie сессии httpOnly, без CORS
    return [
      { source: '/api/:path*', destination: `${API_URL}/api/:path*` },
      { source: '/yookassa-emu/:path*', destination: `${API_URL}/yookassa-emu/:path*` },
      { source: '/tg-emu/:path*', destination: `${API_URL}/tg-emu/:path*` },
    ]
  },
  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
        ],
      },
    ]
  },
}

export default nextConfig
