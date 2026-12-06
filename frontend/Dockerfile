# BALKADU web image (Next.js, standalone output). Build from the frontend folder:
#   docker build -t balkadu-web \
#     --build-arg NEXT_PUBLIC_API_MODE=live \
#     --build-arg BALKADU_API_ORIGIN=http://api:8000 frontend
# Both arguments are read at BUILD time: the mode is compiled into the pages, and the /api/* forwarding
# rule is written into the build. In production /api/* is routed to the API at the load balancer instead,
# so BALKADU_API_ORIGIN only matters for local runs and previews.

FROM node:22-bookworm-slim AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

FROM node:22-bookworm-slim AS build
WORKDIR /app
ARG NEXT_PUBLIC_API_MODE=demo
ARG BALKADU_API_ORIGIN=http://127.0.0.1:8000
ENV NEXT_PUBLIC_API_MODE=$NEXT_PUBLIC_API_MODE BALKADU_API_ORIGIN=$BALKADU_API_ORIGIN \
    NEXT_OUTPUT=standalone NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:22-bookworm-slim AS run
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
WORKDIR /app
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin app
COPY --from=build --chown=10001 /app/.next/standalone ./
COPY --from=build --chown=10001 /app/.next/static ./.next/static
COPY --from=build --chown=10001 /app/public ./public
USER 10001
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD node -e "fetch('http://127.0.0.1:'+(process.env.PORT||3000)+'/manifest.webmanifest').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
CMD ["node", "server.js"]
