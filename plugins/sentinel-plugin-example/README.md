# sentinel-plugin-example

An example [Sentinel](../../README.md) plugin, and a template for your own:

- **`dotenv`** (scanner): reports `NAME=value` lines in `.env` files whose name looks like a
  secret (`PASSWORD`, `TOKEN`, `API_KEY`...), skipping placeholders and `.env.example`.
- **`log-summary`** (notifier): logs one line per finished scan.

```bash
pip install ./plugins/sentinel-plugin-example     # into Sentinel's environment
export PLUGINS=dotenv,log-summary                 # nothing loads unless listed
```

Then start scans with `"scanners": ["git", "dotenv"]`, and check `GET /api/v1/plugins`
or the Settings page to see what loaded. See [docs/plugins.md](../../docs/plugins.md) for the
plugin contract.
