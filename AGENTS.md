# AGENTS.md

## Cursor Cloud specific instructions

This is the "Treasure-room" repository. As of initial setup, the repo contains only a `README.md` — no application code, dependencies, or services exist yet.

- **No build/lint/test commands** are available; they will need to be added when code is introduced.
- **No package manager lockfiles** exist. When dependencies are added, match the lockfile format (`package-lock.json` → npm, `yarn.lock` → yarn, `pnpm-lock.yaml` → pnpm, etc.).
- **No services** need to be started for development.
- The update script is a no-op (`echo "No dependencies to install"`). Update it once the project gains real dependencies.
