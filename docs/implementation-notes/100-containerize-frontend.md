# #100 Containerize the frontend and run the full stack with Compose

## Acceptance criteria

- [x] `docker compose up` starts the database, the API and the frontend
  (`docker compose up -d --build --wait`: all three report healthy)
- [x] A user can log in and browse findings in the containerized frontend (checked in a
  browser; see Verification)
- [x] Both images build in CI (`container` job in `.github/workflows/backend-ci.yml`)
- [x] README updated ("Run Sentinel with Docker")

## Files

| File | Purpose |
|---|---|
| `frontend/Dockerfile` | Build with `node:22-alpine` (`npm ci`, `npm run build`), serve with `nginxinc/nginx-unprivileged:1.27-alpine` |
| `frontend/nginx/default.conf.template` | Static files with SPA fallback, `/api` proxy, cache headers |
| `frontend/.dockerignore` | Keeps `node_modules`, `dist` and local env files out of the build context |
| `docker-compose.yml` | New `frontend` service on port 8080, after a healthy backend |
| `scripts/container-smoke-test.sh` | Also checks the frontend: app served, client-side route fallback, sign-in and findings through the proxy |
| `frontend/src/config.ts` | Documents (and a test pins) that `VITE_API_BASE_URL=/` means same origin |

## Decisions

- **Same-origin API through nginx.** The backend has no CORS configuration, so a browser on
  another origin cannot call it. The image is built with `VITE_API_BASE_URL=/`, so the app calls
  `/api/...` on its own origin, and nginx proxies `/api/` to `API_UPSTREAM` (default
  `http://backend:8000`, rendered into the config by the nginx image's envsubst template step at
  start). The browser never needs the backend's address. A build can still target another API
  with `--build-arg VITE_API_BASE_URL=https://...`.
- **Non-root.** `nginx-unprivileged` runs as uid 101 and listens on 8080.
- **Mocks out of the build.** `VITE_API_MOCKING=false`, so Vite drops the mock handlers, and the
  MSW service worker file is removed from `dist`.
- **Caching.** `/assets/` (hashed file names) is cached for a year; `index.html` and client-side
  routes are served with `Cache-Control: no-cache`, so a new build is picked up.
- **Healthcheck** fetches `/` from inside the container: healthy means nginx serves the app.
  It does not depend on the API, so a backend restart does not mark the frontend unhealthy.
- **No security headers in nginx yet.** Response hardening is #102's scope.

## Verification (local, Windows 11, Docker 29.1.3, Compose 2.40.3)

Run as a separate Compose project (other ports, fresh volume) next to the development stack:

- `docker compose build backend frontend`: both build.
- `docker compose up -d --wait`: db, backend and frontend healthy.
- `scripts/container-smoke-test.sh` (with `API_URL` / `WEB_URL` for the other ports): `PASS`.
- In the frontend container, `id` shows uid 101 (`nginx`).
- Browser (Chrome), against the frontend container: `/findings` redirected to `/login`; sign-in
  as an admin created with `manage_users` landed back on the findings list with the scanned
  findings; a finding's detail page and history loaded. The browser's API requests went to the
  frontend's own origin (`/api/v1/findings/...`, 200).
- Frontend: lint, format check, typecheck and tests pass.

On this machine Docker Desktop could not bind-mount a directory on drive `D:`
(`mkdir /run/desktop/mnt/host/d: file exists`), so the check used `SENTINEL_REPOS_DIR` on `C:`.
That is a host issue, not part of this change.
