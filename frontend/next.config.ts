import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* Dev-only floating indicator ("N" button) is hidden so it doesn't overlap
     the app's bottom navigation. It only exists in dev mode anyway. */
  devIndicators: false,
};

export default nextConfig;
