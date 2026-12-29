# Deploying Sentinel

Three supported paths: Docker Compose on one host, Kubernetes, or [Render and Neon](#render-and-neon),
which is free and meant for showing Sentinel, not for heavy use. The first two run the same
two images, built with `docker compose build`:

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

## Render and Neon

The website and the API in one container on [Render](https://render.com), and the database on
[Neon](https://neon.com). Both have a free plan. `render.yaml` describes the service, and
`deploy/render/Dockerfile` its image, in which the API also serves the website (`WEB_DIR`).

What the free plans mean for Sentinel:

- After 15 minutes without visitors Render stops the service. The next visit starts it, which
  takes a minute or more. A scan that is running when it stops is marked as failed, so keep
  its page open until it is done.
- There is 512 MB of memory and little processor time. `render.yaml` allows one scan at a time,
  of repositories up to 100 MB.
- Only repositories with a URL can be scanned, not directories.
- Neon keeps up to 1 GB per project.

### Setting it up

1. **Neon**: create a project in AWS Asia Pacific (Singapore), next to the service. Under
   *Connect*, turn *Connection pooling* off and copy the connection string. It starts with
   `postgresql://` and its host has no `-pooler`. Treat it like a password.
2. **Render**: choose *New > Blueprint* and pick this repository. Render reads `render.yaml`
   and asks for `DATABASE_URL`: paste the connection string. It generates the other secrets.
   The first start creates the tables.
3. **The first admin**: the free plan has no shell, and accounts made by signing up cannot use the
   server's own access, so create the first one from your own computer. Put the connection string in a file named `.env.neon`, which Git
   ignores:

   ```
   DATABASE_URL="postgresql://..."
   ```

   Then run this, which asks for a password:

   ```bash
   uv run --env-file .env.neon python -m backend.scripts.manage_users create you@example.com --role admin
   ```

   Do not put the connection string in `.env`: everything you run on your computer reads that
   file, and would then work on the live database.

4. Open the service's `onrender.com` address and log in.

Anyone can sign up on this service. Every account and every team has its own data and sees nothing
of the others (see *Accounts and teams* in the README). To stop new sign-ups, set
`SELF_REGISTRATION_ENABLED` to `"false"` in `render.yaml`; invitations to a team still work, and
accounts that already exist stay.

Every merge into `main` is deployed. To use a different region, change `region` in
`render.yaml` before the first deployment; it cannot be changed afterwards.

### Neon's command line

Optional. `neon.ts` describes the Neon project, and `package.json` in the root is only there for
it. After `npm install` and `neon link`, `neon env pull` writes `.env.neon` for you, and
`neon branches create` makes a copy of the database to try something on.

### Your own domain

The free plan includes two domains, with certificates that Render creates and renews. In the
service, open *Settings > Custom Domains* and add the domain. Then, where the domain is
registered:

- for a subdomain such as `sentinel.example.com`, add a `CNAME` record that points to the
  service's `onrender.com` address
- for the domain itself, add an `ALIAS` or `ANAME` record that points to the same address, or
  the `A` record Render shows
- remove any `AAAA` records for that name

Afterwards the `onrender.com` address can be turned off on the same page. Set `PUBLIC_URL` to the
new address if commit statuses should link to it.

### Visitors' addresses

Sign-in throttling counts failures per address, and `FORWARDED_ALLOW_IPS` in `render.yaml` makes the
API believe the address Render's proxy reports. Check it once after the first deployment: sign in
six times with a made-up email address, then look in the service's log for `Login throttled`. The
line should end with your own public address. If it ends with another one, visitors share one
limit; the limit per account still holds.
