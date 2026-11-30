# Sentinel Frontend

Web interface for Sentinel, built with React, TypeScript (strict mode), Vite and Tailwind CSS.

## Requirements

- Node.js 22.12 or newer
- npm (bundled with Node.js)
- A running Sentinel backend for live data (see the root `README.md`)

## Setup

```bash
cd frontend
npm install
cp .env.example .env.local   # then adjust values if needed
npm run dev
```

The dev server prints its URL (by default http://localhost:5173).

## Environment variables

| Variable            | Description                                | Default                 |
| ------------------- | ------------------------------------------ | ----------------------- |
| `VITE_API_BASE_URL` | Base URL of the backend API, no trailing / | `http://localhost:8000` |

Variables are read at build time. Only variables prefixed with `VITE_` are exposed to the
browser, so never put secrets in them.

## Scripts

| Command                | What it does                                  |
| ---------------------- | --------------------------------------------- |
| `npm run dev`          | Start the dev server with hot reload          |
| `npm run build`        | Type-check and build for production (`dist/`) |
| `npm run preview`      | Serve the production build locally            |
| `npm run lint`         | Run ESLint                                    |
| `npm run lint:fix`     | Run ESLint and fix what it can                |
| `npm run format`       | Format all files with Prettier                |
| `npm run format:check` | Check formatting without writing              |
| `npm run typecheck`    | Run the TypeScript compiler without emitting  |
| `npm run test`         | Run the test suite once                       |
| `npm run test:watch`   | Run tests in watch mode                       |

## Tooling

- **Styling:** Tailwind CSS v4 via `@tailwindcss/vite`; class order is kept consistent by
  `prettier-plugin-tailwindcss`.
- **Linting:** ESLint flat config (`eslint.config.js`) with `typescript-eslint` strict
  type-checked rules, React Hooks and React Refresh rules. Formatting rules are left to
  Prettier.
- **Testing:** Vitest with jsdom and React Testing Library. Test files live next to the code
  as `*.test.ts(x)`; shared setup is in `src/test/setup.ts`.
- **TypeScript** is pinned to 6.0.x because `typescript-eslint` does not support 7.x yet.

## Continuous integration

`.github/workflows/frontend-ci.yml` runs install, lint, format check, type-check, tests and
build on pull requests and pushes to `main` that change `frontend/**`.
