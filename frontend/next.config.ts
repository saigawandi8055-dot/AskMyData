import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  output: process.env.BUNDLE_API === "1" ? undefined : "standalone",
  async rewrites() {
    return process.env.BUNDLE_API === "1"
      ? [{ source: "/api/v1/:path*", destination: "http://127.0.0.1:8000/api/v1/:path*" }]
      : [];
  },
};

export default nextConfig;
