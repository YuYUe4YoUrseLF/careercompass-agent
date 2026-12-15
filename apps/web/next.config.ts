import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // standalone output only for the Docker image (NEXT_OUTPUT=standalone); `pnpm start` uses the normal build
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  reactStrictMode: true,
};

export default nextConfig;
