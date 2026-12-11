/** @type {import('next').NextConfig} */
const nextConfig = {
  // The dashboard itself is the existing single-file app in public/index.html.
  // The root URL rewrites to it; API routes below provide the server side.
  async rewrites() {
    return [{ source: "/", destination: "/index.html" }];
  },
};

module.exports = nextConfig;
