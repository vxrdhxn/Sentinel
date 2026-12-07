# Deploying Sentinel

Two supported paths: Docker Compose on one host, or Kubernetes. Both run the same two
images, built with `docker compose build`:

- `sentinel-backend`: the API, with Gitleaks and git; applies database migrations at start
  (`RUN_MIGRATIONS=false` skips them)
- `sentinel-frontend`: nginx serving the app and proxying `/api` to the API, so browsers
  use a single origin

**Run exactly one API process.** Scans run as background tasks inside it, and at startup
it fails any scan a previous process left unfinished. Two API processes would fail each
other's running scans.

## Docker Compose

```bash
export JWT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export POSTGRES_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(24))')"
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
docker compose exec backend python -m backend.scripts.manage_users create admin@example.com --role admin
```

`docker-compose.prod.yml` changes the development stack:

| | Development | Production override |
|---|---|---|
| `ENVIRONMENT` | `development` | `production` (refuses weak settings at startup) |
| `JWT_SECRET_KEY`, database password | built-in defaults | required: Compose refuses to start without them |
| Published ports | frontend 8080, API 8000, database 5433 | frontend only |
| Logs | text | JSON lines |
| Memory limits | none | API 2 GB, frontend 256 MB |

Put a TLS-terminating reverse proxy in front of the frontend port and keep the API's
`FORWARDED_ALLOW_IPS` narrow (see "Behind a proxy" in the README).

The production database user is `sentinel`. A data volume first created by the
development stack has only the `postgres` user; start production with a fresh volume
(`docker volume rm sentinel_pgdata`, which deletes its data) or create the user yourself.

## Kubernetes

Manifests are in `deploy/kubernetes` (kustomize, built into `kubectl`):

- `base/`: namespace (restricted Pod Security Standard), API and frontend Deployments and
  Services, ConfigMap, Ingress for the frontend only, and NetworkPolicies. Containers run
  as non-root with read-only root filesystems, no capabilities, probes and resource
  limits. The API has one replica and the `Recreate` strategy, for the reason above.
- `overlays/dev/`: adds an in-cluster PostgreSQL and development secrets, to try Sentinel
  on a local cluster. Not for production.

### Production

1. Push the images to your registry and point an overlay's `images:` at them.
2. Provide PostgreSQL (a managed database is simplest).
3. Create the API's secret; it is never committed:

   ```bash
   kubectl create namespace sentinel
   kubectl -n sentinel create secret generic sentinel-api \
     --from-literal=DATABASE_URL='postgresql+psycopg2://USER:PASSWORD@HOST:5432/sentinel' \
     --from-literal=JWT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
   ```

   Add `METRICS_TOKEN` or `SCAN_REMOTE_TOKEN` to the same secret if you use them.
4. In an overlay, set the Ingress host and TLS secret, then `kubectl apply -k <overlay>`.
5. Create the first admin:
   `kubectl -n sentinel exec deploy/sentinel-api -- python -m backend.scripts.manage_users create admin@example.com --role admin`

Kubernetes deployments scan remote repositories by URL (`SCAN_ALLOWED_BASE_DIRS` is
empty). Clones go to an `emptyDir` at `/tmp` limited to 4 GB.

Prometheus can scrape the API Service at `:8000/metrics` (pod annotations are set). The
NetworkPolicy admits scrapers from namespaces labelled `sentinel.io/metrics-scraper=true`.

### Trying it locally

```bash
docker compose build
kind create cluster --name sentinel
kind load docker-image sentinel-backend:local sentinel-frontend:local --name sentinel
kubectl apply -k deploy/kubernetes/overlays/dev
kubectl -n sentinel rollout status deploy/sentinel-api
kubectl -n sentinel port-forward svc/sentinel-frontend 8080:80
```

Then create an admin as in step 5 and open <http://localhost:8080>.
