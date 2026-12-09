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

// Security headers on every response (red-team F-06/D-13). The CSP is
// pragmatic for this app: Next.js needs inline script/style allowances
// without a nonce pipeline; product imagery comes from retailer CDNs
// (img-src https:); API calls go same-origin (local proxy) or to the
// hosted API origin. frame-ancestors 'none' + X-Frame-Options DENY
// close the clickjacking gap.
const CONTENT_SECURITY_POLICY = [
  "default-src 'self'",
  "script-src 'self' 'unsafe-inline' https://vercel.live",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob: https:",
  "font-src 'self' data:",
  "connect-src 'self' https://quickkart-api-7eu4.onrender.com" +
    " http://localhost:8000 http://localhost:8100 https://vercel.live" +
    " wss://ws-us3.pusher.com",
  "frame-src https://vercel.live",
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: CONTENT_SECURITY_POLICY },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  {
    key: "Permissions-Policy",
    value: "camera=(), microphone=(), geolocation=()",
  },
];

const nextConfig: NextConfig = {
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  ...(apiUrl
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
      }),
};

export default nextConfig;
