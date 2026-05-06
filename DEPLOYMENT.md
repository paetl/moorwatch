# Deploying MoorWatch to Streamlit Community Cloud

This guide takes you from a local working copy of MoorWatch to a publicly-reachable
URL on Streamlit Community Cloud. Total time: about 30 minutes, of which roughly
20 are unattended (waiting for the first build to complete).

The public deployment hides the live Earth Engine custom-window-render feature
to protect your GEE quota from anonymous abuse. The pre-rendered per-year maps
remain fully interactive — visitors can browse all five AOIs across all five
water years and use the Historical envelope tab without any backend cost to you.

---

## Prerequisites checklist

Before starting, confirm:

1. **GitHub account** — sign up at https://github.com if you don't have one (2 min).
2. **Git installed** — `git --version` should print a version. If not on macOS, run
   `xcode-select --install`.
3. **Local project up to date** — your `~/moorwatch/` folder contains the latest
   code (including `streamlit_app.py` at the root, `.streamlit/config.toml`, and
   `.gitignore`) and the full `data/` directory from your multi-year batch runs.

---

## Step 1 — Create the GitHub repository

1. Go to https://github.com/new
2. Repository name: **moorwatch** (if taken, fall back to `moorwatch-app` or
   `moorwatch-demo` — the name will become part of your public URL).
3. Description: "Automated satellite-based peatland hydration monitoring (DTU 38302)"
4. Public visibility (required for the free Streamlit Cloud tier).
5. **Do not** initialise with a README, .gitignore, or licence — your local
   folder already has them and the empty repo makes the first push cleaner.
6. Click "Create repository".

GitHub will show you a page with several setup options. Keep this tab open;
you'll copy a URL from it in step 2.

---

## Step 2 — Push your local project to GitHub

In a terminal, in your `~/moorwatch/` folder:

```bash
cd ~/moorwatch

# One-time identity setup if this is your first git commit on this Mac
git config --global user.name "Your Name"
git config --global user.email "your.email@example.com"

# Initialise the repo and make the first commit
git init
git add .
git commit -m "Initial MoorWatch deployment"

# Connect to your GitHub repo (replace YOUR_USERNAME with your GitHub username)
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/moorwatch.git
git push -u origin main
```

Expected output: a list of files being uploaded, followed by a confirmation that
the branch is tracking `origin/main`. The push will transfer roughly 30–80 MB
(your code plus the data folder); on a typical home internet connection this
takes 2–5 minutes.

If GitHub asks for credentials, use a **Personal Access Token** (not your
password). Generate one at https://github.com/settings/tokens/new with the
"repo" scope; paste it when prompted as the password.

After the push completes, refresh your GitHub repository page in the browser.
You should now see your project files listed.

---

## Step 3 — Connect Streamlit Community Cloud

1. Go to https://share.streamlit.io
2. Click "Sign in with GitHub" and authorise the application.
3. On your dashboard, click "Create app" → "Deploy a public app from GitHub".
4. Configure:
   - **Repository**: `YOUR_USERNAME/moorwatch`
   - **Branch**: `main`
   - **Main file path**: `streamlit_app.py`
   - **App URL** (advanced settings): `moorwatch` (or your fallback name);
     this becomes `https://moorwatch.streamlit.app`.
5. Open "Advanced settings" → "Secrets" and paste this single line:

```toml
MOORWATCH_DEMO_MODE = "1"
```

   This is the environment variable the dashboard checks to decide whether
   to hide the custom-window expander.

6. Click "Deploy".

The first build takes 2–5 minutes — Streamlit Cloud is provisioning a Python
environment, installing dependencies from your `requirements.txt`, and starting
the app. You'll see a build log streaming on the page.

When the build completes, the page refreshes to show your live dashboard.
Bookmark the URL.

---

## Step 4 — Test the deployment

Things to verify on the public site:

- **Sidebar selectors work** — you can switch between the five AOIs and the
  five water years.
- **Overview tab renders** — each (AOI, year) shows the headline metrics row
  populated with real numbers and the multi-panel hydration figure below.
- **Historical envelope tab renders** — the Altair chart with the green
  percentile band, median line, and status-coloured points is visible.
- **Spatial tab renders the per-year maps** — both the late-winter static map
  and the summer-to-late-winter change map appear.
- **Custom-window expander is replaced** by an info box explaining that the
  feature is disabled in the public demo. *This is the demo-mode protection
  working as intended; if you see the expander, the `MOORWATCH_DEMO_MODE`
  secret was not set correctly — go back to step 3 and check it.*
- **Cross-site tab renders** — the five AOIs appear side-by-side with the
  comparison table at the top.

If anything looks broken, the Streamlit Cloud "Manage app" button (bottom right
of the deployed page) opens the build/runtime log where the actual error will
be visible.

---

## Step 5 — Updating the deployment

After the initial deploy, every push to your GitHub `main` branch
auto-rebuilds the public site. The workflow is:

```bash
cd ~/moorwatch
# Make local changes to code, content, or data
git add .
git commit -m "Description of change"
git push
```

The site rebuilds in 30–60 seconds and the new version goes live automatically.

---

## Optional — Custom domain

The default URL is `https://moorwatch.streamlit.app`. To use a custom domain
like `moorwatch.app`:

1. Buy the domain at any registrar (Namecheap, Cloudflare Registrar, etc.) for
   ~€10–15 per year.
2. In Streamlit Cloud, open your app's settings → "Custom domain" → add the
   domain.
3. Streamlit Cloud will give you DNS records (typically a CNAME) to add at
   your registrar. Add them. DNS propagation takes 1–24 hours.
4. The custom domain works for a week of trial without payment; after that
   Streamlit Community Cloud requires the paid Teams plan for custom domains.
   For an MVP demo, the default `*.streamlit.app` URL is usually fine.

---

## Troubleshooting

**The build fails with "ModuleNotFoundError: No module named 'X'".**
The package isn't in `requirements.txt`. Add it, commit, push, the build
re-runs automatically.

**The build succeeds but the app shows a blank page.**
Open "Manage app" → the build log; runtime errors that didn't crash the
Python process are listed there. Common cause: a missing data file. Check
that the path the dashboard expects (`data/<aoi>_<dates>_polygon_*.csv`)
matches what's actually committed.

**The custom-window expander still appears in the public demo.**
The `MOORWATCH_DEMO_MODE` secret wasn't set. In Streamlit Cloud, open
"Manage app" → "Secrets" → confirm the line `MOORWATCH_DEMO_MODE = "1"` is
present. After saving secrets, click "Reboot app".

**The dashboard loads but the metrics row shows dashes everywhere.**
The `data/` folder didn't get pushed to GitHub. Check by browsing your repo
on GitHub — the `data/` directory should be visible. If it's missing, the
`.gitignore` may have excluded it; remove the offending line, commit, push.

---

## Cost summary

| Item | Cost |
|---|---|
| Streamlit Community Cloud hosting | Free |
| GitHub public repo | Free |
| Default subdomain (`moorwatch.streamlit.app`) | Free |
| Custom domain (optional) | €10–15 per year + Streamlit Teams plan if used long-term |

The public demo runs on Streamlit's infrastructure with no Earth Engine quota
consumption (because the live-render path is disabled). Hosting cost is zero
in steady state.
