# Chrome Persistent Profile Setup

## Why a Dedicated Profile?

Threads.net uses aggressive bot detection. A shared Chrome profile (with existing Google/Twitter/Facebook sessions) can trigger cross-site tracking blocks. A **clean, dedicated profile** for this skill:

- Keeps login state isolated and persistent across runs
- Avoids carrying over conflicting cookies from other sites
- Makes it easy to nuke and restart if Threads flags the session

## Profile Directory Paths

| OS      | Path |
|---------|------|
| Windows | `%USERPROFILE%\AppData\Local\Google\Chrome\User Data\qclaw_threads_profile` |
| macOS   | `~/Library/Application Support/Google/Chrome/qclaw_threads_profile` |
| Linux   | `~/.config/google-chrome/qclaw_threads_profile` |

On Windows, the full expanded path looks like:
```
C:\Users\<YourUsername>\AppData\Local\Google\Chrome\User Data\qclaw_threads_profile
```

## First Run: Creating the Profile Directory

### Windows (PowerShell)
```powershell
$profileDir = "$env:USERPROFILE\AppData\Local\Google\Chrome\User Data\qclaw_threads_profile"
New-Item -ItemType Directory -Path $profileDir -Force
```

### macOS / Linux (Terminal)
```bash
mkdir -p ~/Library/Application\ Support/Google/Chrome/qclaw_threads_profile
# or Linux:
mkdir -p ~/.config/google-chrome/qclaw_threads_profile
```

The directory can be **empty**. Chrome initializes the profile structure on first launch.

## How xbrowser Uses This Profile

xbrowser launches Chrome with the `--user-data-dir` flag pointing to this directory:

```bash
xb run --browser chrome open https://www.threads.net
```

xbrowser does **not** manage the profile directory itself — it relies on Chrome's native session persistence. All cookies, localStorage, and login tokens survive between runs automatically.

## Launching Chrome Manually with This Profile (for testing)

```bash
# Windows
chrome.exe --user-data-dir="%USERPROFILE%\AppData\Local\Google\Chrome\User Data\qclaw_threads_profile"

# macOS
open -a "Google Chrome" --args --user-data-dir="$HOME/Library/Application Support/Google/Chrome/qclaw_threads_profile"

# Linux
google-chrome --user-data-dir="$HOME/.config/google-chrome/qclaw_threads_profile"
```

## What Gets Stored in the Profile

| Data | Persists? | Notes |
|------|-----------|-------|
| Login cookies (threads.net) | Yes | Survives restarts — no re-login needed |
| Login cookies (linked Meta accounts) | Yes | Threads uses Meta SSO |
| LocalStorage / sessionStorage | Yes | |
| Browsing history | Yes | Not used by the skill |
| Extensions | No | Profile is extension-free by default |

## Resetting the Profile

If Threads detects or blocks the session:

1. **Delete the profile directory** (all contents).
2. Create it again (empty).
3. Relaunch — Chrome will initialize a fresh profile.
4. Run the skill — it will pause for manual login again.

```powershell
# Windows: delete and recreate
Remove-Item -Recurse -Force "$env:USERPROFILE\AppData\Local\Google\Chrome\User Data\qclaw_threads_profile"
New-Item -ItemType Directory -Path "$env:USERPROFILE\AppData\Local\Google\Chrome\User Data\qclaw_threads_profile"
```

## Important Notes

- **Never run two Chrome instances with the same `--user-data-dir`** simultaneously — Chrome will lock the database and corrupt the profile.
- The profile directory must **not** be the same as Chrome's default profile (`Default`). Always use a **named subdirectory**.
- If Chrome is already running with the default profile, xbrowser may fail to launch with the custom profile. Close all Chrome windows before running the skill.
- On Windows, make sure the Chrome process is fully exited (`taskkill /F /IM chrome.exe`) before launching with the custom profile.
