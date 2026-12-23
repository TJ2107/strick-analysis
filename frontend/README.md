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

## Analysis exports and Stacks

Excel exports the currently filtered matches as an `.xlsx` workbook with the
application logo. The PDF action opens the browser's print dialog with a
landscape A4 report; choose **Save as PDF** there.

Stacks records are stored in this browser only and are not synchronized to an
account or another device.
