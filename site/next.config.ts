import type { NextConfig } from "next";

// A static export (D-078): `next build` writes plain HTML, CSS and JS to `out/`, with no
// server. Cache Components and partial prefetching are off because static export does not
// support them.
const nextConfig: NextConfig = {
  output: "export",
  // Each page as <route>/index.html, so any static host serves /scoreboard/ without rewrites.
  trailingSlash: true,
  images: { unoptimized: true },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
