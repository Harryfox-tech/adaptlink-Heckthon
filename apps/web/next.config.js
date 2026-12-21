const path = require("path");
const { existsSync } = require("fs");

const referencePreview =
  process.env.OPEN_REFERENCE_PREVIEW === "true" &&
  existsSync(path.join(__dirname, "public/rubens-preview-assets/index.html"));

/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  outputFileTracingRoot: path.join(__dirname, "../.."),
  experimental: {
    serverActions: {
      bodySizeLimit: "2mb",
    },
  },
  async redirects() {
    return referencePreview ? [] : [
      { source: "/rubens-preview/:path*", destination: "/", permanent: false },
      { source: "/rubens-preview-assets/:path*", destination: "/", permanent: false },
      { source: "/api/rubens-preview/:path*", destination: "/", permanent: false },
    ];
  },
  async rewrites() {
    return {
      beforeFiles: [
        { source: "/", destination: "/adaptlink-home-assets/index.html" },
        { source: "/work/:case*", destination: "/adaptlink-home-assets/index.html" },
      ],
      afterFiles: referencePreview ? [
        { source: "/rubens-preview", destination: "/rubens-preview-assets/index.html" },
        { source: "/rubens-preview/work/:case*", destination: "/rubens-preview-assets/index.html" },
      ] : [],
    };
  },
  async headers() {
    return [
      {
        source: "/rubens-preview/:path*",
        headers: [
          { key: "X-Robots-Tag", value: "noindex, nofollow" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        ],
      },
      {
        source: "/rubens-preview-assets/index.html",
        headers: [{ key: "X-Robots-Tag", value: "noindex, nofollow" }],
      },
      {
        source: "/adaptlink-home-assets/index.html",
        headers: [{ key: "X-Robots-Tag", value: "noindex, nofollow" }],
      },
    ];
  },
};

module.exports = nextConfig;
