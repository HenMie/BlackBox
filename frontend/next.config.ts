import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const DEFAULT_BACKEND_ORIGIN = "http://127.0.0.1:8080";

function getBackendOrigin() {
  const raw = process.env.BACKEND_ORIGIN || DEFAULT_BACKEND_ORIGIN;
  return raw.replace(/\/+$/, "");
}

const nextConfig: NextConfig = {
  output: "standalone",
  experimental: {
    proxyTimeout: 300_000,
  },
  turbopack: {
    root: __dirname,
  },
  async rewrites() {
    const backendOrigin = getBackendOrigin();
    return [
      {
        source: "/api/:path*",
        destination: `${backendOrigin}/api/:path*`,
      },
    ];
  },
};

const withNextIntl = createNextIntlPlugin();
export default withNextIntl(nextConfig);
