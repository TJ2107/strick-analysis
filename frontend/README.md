# Strick Analysis Web

React + TypeScript client for the Strick Analysis FastAPI backend.

```powershell
npm ci
npm run dev
npm run lint
npm run build
```

Vite's development and preview servers proxy `/api` to
`http://127.0.0.1:8000`; keep the Python API running while using either server.
For a hosted frontend, set `VITE_API_BASE_URL` to the deployed API base URL
during the build and allow the frontend's exact origin in the backend's
`STRICK_ALLOWED_ORIGINS` setting.
