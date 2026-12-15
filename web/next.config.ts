import type { NextConfig } from "next";
import { DOCS_URL } from "./lib/docs-url";

// The session can change infrastructure: no other site may frame these pages.
const securityHeaders = [
  { key: "Content-Security-Policy", value: "frame-ancestors 'none'; base-uri 'self'; object-src 'none'" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
  // Browsers ignore it over plain HTTP, so a local install is not affected.
  { key: "Strict-Transport-Security", value: "max-age=31536000" },
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  headers: async () => [{ source: "/:path*", headers: securityHeaders }],
  // Before the session check, so the documentation opens without signing in.
  redirects: async () =>
    ["/docs", "/guide"].map((source) => ({ source, destination: DOCS_URL, permanent: false })),
  output: "standalone", // the image ships only the files the server needs
  transpilePackages: ["@sld/ui"],
  // The BFF forwards `/api/…/` paths as they are; the API's collections end in `/`.
  skipTrailingSlashRedirect: true,
};

export default nextConfig;
