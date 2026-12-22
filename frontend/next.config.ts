import type { NextConfig } from "next";

// Other hosts allowed to use the dev server, comma-separated. localhost always
// works, so this is only for opening the app from another device.
const allowedDevOrigins = (process.env.ALLOWED_DEV_ORIGINS ?? "")
  .split(",")
  .map((origin) => origin.trim())
  .filter(Boolean);

const nextConfig: NextConfig = { allowedDevOrigins };

export default nextConfig;
