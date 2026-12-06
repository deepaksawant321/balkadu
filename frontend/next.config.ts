import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const withNextIntl = createNextIntlPlugin("./src/i18n/request.ts");

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // The container image runs the self-contained server (`NEXT_OUTPUT=standalone`, set in the Dockerfile).
  ...(process.env.NEXT_OUTPUT === "standalone" ? { output: "standalone" as const } : {}),
  // Development: the browser calls /api/* on the app's own origin (cookies, CSRF and the
  // backend's origin check stay same-origin); Next forwards it to FastAPI. Production routes
  // /api/* at the load balancer instead.
  async rewrites() {
    const api = process.env.BALKADU_API_ORIGIN ?? "http://127.0.0.1:8000";
    return [{ source: "/api/:path*", destination: `${api}/api/:path*` }];
  },
};

export default withNextIntl(nextConfig);
