# agentcred

A tiny, cross-platform **credential broker** for AI coding agents (built for
[Kiro](https://kiro.dev), works anywhere).

Agentic IDEs run shell commands in a **non-interactive subprocess with no
controlling terminal** — `/dev/tty` is unavailable, so any command that prompts
for a password interactively (`sudo`, `ssh`, `mysql -p`, `git push`, …) just
hangs or fails. The usual workaround is to paste the password into the chat,
which leaks it into the transcript and history.

`agentcred` fixes this: secrets are stored in the **OS keychain**, and the agent
only ever references a **role name**. The real secret is resolved at run time and
injected straight into the target process — via an environment variable or its
stdin — so it never appears in the transcript, in `argv`, or in shell history.

| Platform | Secret store used |
|----------|-------------------|
| macOS    | Keychain |
| Windows  | Credential Locker (Credential Manager) |
| Linux    | Secret Service (GNOME Keyring / KWallet) |

## How it works

```
agent writes:   cred run db-prod --env PGPASSWORD -- psql ...
                         │
                         ▼
                 OS keychain  ──resolve "db-prod"──>  real secret
                         │
                         ▼
        injected only into the child process (env var or stdin)
                         │
                         ▼
                 psql runs with the password; chat sees only "db-prod"
```

## Install

### 1. Prerequisites

- Python 3.8+
- The `keyring` package:

  ```bash
  pip install keyring
  ```

### 2. Put `cred` on your PATH

Clone this repo and symlink (or copy) the `cred` wrapper somewhere on your PATH:

```bash
git clone https://github.com/jief123/agentcred.git
cd agentcred
chmod +x bin/cred bin/cred.py

# option A: symlink into a directory already on PATH
ln -s "$PWD/bin/cred" /usr/local/bin/cred

# option B: add the bin dir to PATH in your shell rc
echo "export PATH=\"$PWD/bin:\$PATH\"" >> ~/.zshrc   # or ~/.bashrc
```

Verify:

```bash
cred list      # -> "(no roles yet; use 'cred set <role>')"
```

### 3. Install the Kiro skill

Copy the skill so Kiro can discover it. Use the global location to make it
available in every workspace, or the workspace location for a single project:

```bash
# global (all workspaces)
mkdir -p ~/.kiro/skills
cp -r .kiro/skills/credentials ~/.kiro/skills/

# OR workspace-only
cp -r .kiro/skills/credentials /path/to/your/project/.kiro/skills/
```

Kiro auto-discovers skills under `~/.kiro/skills/` and `<workspace>/.kiro/skills/`.
The agent will activate it automatically when a task needs a password, or you can
trigger it manually by typing `/credentials` in chat.

## Usage

### Store a secret (you do this once, interactively)

```bash
cred set db-prod        # prompts for the password, no echo, not stored in argv/history
cred set sudo-pw
cred list               # shows role names only — never the secret values
```

### Let the agent use it

The agent picks the right form based on how the target tool reads its password:

```bash
# tools that read a password from an environment variable:
cred run db-prod --env PGPASSWORD -- psql -h db.example.com -U app -d prod

# tools that read a password from stdin (sudo -S, mysql -p, ...):
cred pipe sudo-pw -- sudo -S -p '' systemctl restart nginx
```

### Commands

| Command | What it does |
|---------|--------------|
| `cred set <role>` | Store a secret interactively (no echo). For humans. |
| `cred del <role>` | Remove a secret. |
| `cred list` | List role names (never values). |
| `cred run <role> --env VAR -- <cmd>` | Inject secret as env var `VAR`, run `<cmd>`. |
| `cred pipe <role> -- <cmd>` | Write secret to `<cmd>`'s stdin, run `<cmd>`. |

## Security notes

- The secret is never passed as a command-line argument (which would be visible
  in `ps` / shell history). `set` reads it from a no-echo prompt or stdin; `run`
  injects via the child environment; `pipe` injects via the child stdin.
- Secrets live only in the OS keychain and, transiently, in the child process.
- The agent only ever sees and logs the **role name**.
- Storing a secret is a deliberate, human action (`cred set`). The agent is
  instructed never to ask for or store plaintext passwords itself.

## License

MIT
