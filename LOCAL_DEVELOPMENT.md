# Run ASHA on your computer

Use branch `codex/local-development`. This starts the website and backend locally; it does not deploy to Render or change `main`.

## First time

Install Python 3.10 or newer (3.12 recommended), Node.js 24 LTS (includes npm), and Git. Reopen your terminal after installing them.

For a fresh checkout:

```sh
git clone --branch codex/local-development https://github.com/shivanshi-tyagi30/ASHA.git
cd ASHA
python scripts/dev.py --setup
```

On macOS/Linux, use `python3` if `python` is not available. On Windows, `py scripts/dev.py --setup` also works. On Windows, install Python with the PATH option enabled or use `py`.

If you already have the repository, commit or stash your own changes before switching branches. Then:

```sh
git fetch origin
git switch codex/local-development
git pull --ff-only
python scripts/dev.py --setup
```

Open **http://localhost:5173** on the same computer. Keep the terminal open. **Ctrl+C** stops both services. These URLs refer to your computer after running the command, not the Codex cloud workspace.

The launcher creates a project `.venv`, installs backend requirements and locked frontend dependencies, waits for the API health check, then starts Vite. It does not require API keys for the deterministic demo. Initial setup needs Internet access.

## Next time

From the `ASHA` folder:

```sh
python scripts/dev.py
```

Vite refreshes frontend changes automatically. Restart the launcher after backend changes. Rerun `--setup` after dependency changes.

The launcher uses `.local/asha.db` for fictional demo data. New databases seed automatically. Data stays on your computer between launches; nothing is sent to Render. Existing `DATABASE_URL` settings are respected. Reset/clear buttons operate on the database that the backend is currently configured to use.

## If ports are busy

The launcher refuses to take over an existing process. Either stop the older ASHA instance, or choose different ports:

```sh
python scripts/dev.py --port 5174 --api-port 8765
```

Then open http://localhost:5174. The frontend proxy follows the chosen backend port automatically. An existing `VITE_API_BASE_URL` setting takes precedence; unset it to use the local backend.

## Checks

With dependencies installed:

```sh
# Windows
.venv\Scripts\python.exe -m pytest backend/tests/ -q --disable-warnings

# macOS/Linux
.venv/bin/python -m pytest backend/tests/ -q --disable-warnings

# In the frontend folder
npm run build
```

The automated backend tests use their own temporary database. Typing and fictional order/payment workflows work without AI credentials. Wispr Flow must be installed separately to dictate through its shortcut/keyboard. Browser microphone support depends on the browser; Chrome or Edge is a useful first test. Optional GPT extraction and Google Cloud TTS can be configured in the root `.env`; see VOICE_GUIDE.md. Without keys, the guided local demo and browser speech are available.

Windows/macOS launch instructions are provided, but the launcher was executed and validated in Linux here. No page dimensions or layout were changed for local setup.
