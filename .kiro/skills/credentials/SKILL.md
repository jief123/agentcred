---
name: credentials
description: Retrieve passwords, secrets, or tokens by role name and feed them to commands that need them (sudo, mysql, psql, ssh, docker login, git, etc.). Use whenever a command, login, deploy, or API call requires a password or secret — instead of asking the user to paste it in chat.
compatibility: Requires the `cred` CLI on PATH and Python 3 with the `keyring` package installed.
metadata:
  version: 1.0.0
---

# Credential retrieval

Never ask the user to paste a password or secret into the chat, and never put a
secret on the command line. When a step needs a credential for a named role,
obtain it through the local `cred` CLI. The real secret lives in the OS keychain
(macOS Keychain / Windows Credential Locker / Linux Secret Service) and is
injected directly into the target process — it never appears in the transcript,
argv, or shell history.

## Commands

- **`cred run <role> --env VAR -- <command>`**
  Resolve the role's secret and inject it as environment variable `VAR`, then run
  `<command>`. Use for tools that read a password from an env var.
  Example: `cred run db-prod --env PGPASSWORD -- psql -h db.example.com -U app`

- **`cred pipe <role> -- <command>`**
  Resolve the role's secret and write it to `<command>`'s **stdin**, then run it.
  Use for tools that read a password from stdin (e.g. `sudo -S`, `mysql -p`).
  Example: `cred pipe sudo-pw -- sudo -S -p '' systemctl restart nginx`

- **`cred list`** — list available role names (names only, never values).
- **`cred set <role>`** / **`cred del <role>`** — store / remove a secret. These
  are for the **user** to run interactively; do not run `set` on the user's behalf.

## Rules

1. Pick the role name matching the task (e.g. `db-prod`, `sudo-pw`, `registry`).
   Run `cred list` first if unsure which roles exist.
2. Prefer `cred run` (env injection) when the tool accepts an env var; fall back
   to `cred pipe` (stdin) for tools that only read stdin.
3. If the role does not exist, tell the user to run `cred set <role>` themselves.
   Do NOT ask for the plaintext password and do NOT store it yourself.
4. Never echo, log, or repeat a secret value back to the user.

## Examples

- Restart a service needing sudo:
  `cred pipe sudo-pw -- sudo -S -p '' systemctl restart nginx`
- Connect to a Postgres database:
  `cred run db-prod --env PGPASSWORD -- psql -h db.example.com -U app -d prod`
- MySQL via stdin password prompt:
  `cred pipe mysql-root -- mysql -u root -p -e 'SHOW DATABASES;'`
