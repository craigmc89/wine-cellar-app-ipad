/** @type {import('next').NextConfig} */
const nextConfig = {
  // The dashboard itself is the existing single-file app in public/index.html.
  // The root URL rewrites to it; API routes below provide the server side.
  async rewrites() {
    return [{ source: "/", destination: "/index.html" }];
  },
  // The cellar snapshot (photos included) legitimately exceeds Next's
  // 10 MB middleware body default as it grows; the state route caps
  // at 50 MB itself. Without this, saves over ~10 MB failed with a
  // misleading "Bad request" (truncated JSON).
  experimental: {
    middlewareClientMaxBodySize: "50mb",
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Content-Security-Policy", value: "frame-ancestors 'none'" },
          { key: "Referrer-Policy", value: "same-origin" },
          {
            key: "Permissions-Policy",
            value: "camera=(self), microphone=(), geolocation=()",
          },
        ],
      },
    ];
  },
};

module.exports = nextConfig;
