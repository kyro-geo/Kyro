import type { NextConfig } from "next";

const config: NextConfig = {
  poweredByHeader: false,
  // The shared package ships TypeScript source.
  transpilePackages: ["@kyro/shared"],
};

export default config;
