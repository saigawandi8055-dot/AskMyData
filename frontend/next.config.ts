import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  output: process.env.BUNDLE_API === "1" ? undefined : "standalone",

  async rewrites() {
    const backend = process.env.BACKEND_URL ||
      (process.env.BUNDLE_API === "1"
        ? "http://127.0.0.1:8000"
        : "");

    return backend
      ? [{
          source: "/api/v1/:path*",
          destination: `${backend}/api/v1/:path*`,
        }]
      : [];
  },
};

export default nextConfig;