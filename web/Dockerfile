# CardGen AI — фронтенд (Next.js, output: standalone)
FROM node:24-alpine AS build
WORKDIR /web
ENV NEXT_TELEMETRY_DISABLED=1
COPY package.json package-lock.json* bun.lock* ./
RUN npm install --no-audit --no-fund
COPY . .
# адрес API, куда Next проксирует /api, /yookassa-emu, /tg-emu (rewrites фиксируются на этапе сборки)
ARG API_URL=http://api:8000
ENV API_URL=$API_URL
RUN npm run build

FROM node:24-alpine
WORKDIR /web
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
COPY --from=build --chown=node /web/.next/standalone ./
USER node
EXPOSE 3000
CMD ["node", "server.js"]
