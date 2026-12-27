import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // standalone output only for the Docker image (NEXT_OUTPUT=standalone); `pnpm start` uses the normal build
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  async rewrites() {
    if (process.env.NEXT_PUBLIC_DEMO !== "1") return [];
    return ["api", "assets"].map(prefix => ({
      source: `/${prefix}/:path*`,
      destination: `http://127.0.0.1:8765/${prefix}/:path*`,
    }));
  },
  reactStrictMode: true,
};

export default nextConfig;
