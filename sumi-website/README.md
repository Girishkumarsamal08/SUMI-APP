# SUMI Website

Official marketing and interactive showcase site for **SUMI** — a living 3D personal AI companion for macOS & iPhone.

Built with Next.js (App Router), TypeScript, Tailwind CSS, Framer Motion, and Lucide React, reusing the real transparent 3D SUMI character sprites in `public/sumi/`.

> Note: Interactive character controls and the conversation simulator on this website are simulated client-side demonstrations so the site works standalone without connecting to paid APIs or private backend endpoints.

## Local Development

```bash
npm install
npm run dev
```

Open http://localhost:3000.

## Production Build

```bash
npm run build
npm run start
```

## Deploy to Vercel

1. Push the repository to GitHub.
2. Import the repository in Vercel.
3. Set **Root Directory** to `sumi-website`.
4. Leave the default Next.js build settings (`vercel.json` is preconfigured).
5. No environment variables or API keys are required for this showcase site.
