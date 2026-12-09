import type { NextConfig } from "next";

// One codebase, two deployment modes:
//
// - Cloud (Vercel): NEXT_PUBLIC_API_URL is set to the hosted API origin
//   (e.g. https://quickkart-api.onrender.com) and the browser calls it
//   directly — no rewrites are registered.
// - Local / tunnel demo: NEXT_PUBLIC_API_URL is empty or unset, the
//   browser calls the API same-origin (see src/lib/api.ts), and this
//   rewrite proxies /api/v1/* to the local FastAPI process. The proxy
//   target defaults to the demo's :8100 and can be overridden with
//   API_PROXY_TARGET (e.g. http://localhost:8000 for the no-Docker
//   local-dev flow in the README).
const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "";

const nextConfig: NextConfig = apiUrl
  ? {}
  : {
      async rewrites() {
        return [
          {
            source: "/api/v1/:path*",
            destination: `${
              process.env.API_PROXY_TARGET ?? "http://localhost:8100"
            }/api/v1/:path*`,
          },
        ];
      },
    };

export default nextConfig;
