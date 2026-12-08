# QuickKart Compare — web

Next.js 15 (App Router) + TypeScript + Tailwind CSS frontend.

```bash
cp .env.local.example .env.local   # NEXT_PUBLIC_API_URL -> the API
npm install
npm run dev                        # http://localhost:3000
```

Routes are implemented per the plan in the repo root `docs/EXECUTION_PLAN.md`
(§4). The typed API client lives in `src/lib/api.ts`.
