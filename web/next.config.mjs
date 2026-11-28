/** @type {import('next').NextConfig} */
const config = {
  devIndicators: false,
  async rewrites() {
    const port = Number(process.env.STUDIO_API_PORT || 8772);
    return [{ source: "/api/:path*", destination: `http://127.0.0.1:${port}/api/:path*` }];
  },
};

export default config;
