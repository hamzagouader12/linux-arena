# Linux Arena — Firebase Community Forum

A self-contained single-file Linux community forum powered by Firebase Modular SDK v13 (Authentication, Cloud Firestore, and Firebase Storage).

## Features

- 🔐 **Auth** — Google sign-in, email/password registration with 2-step profile setup, **phone sign-in (SMS verification code)**, password visibility toggles, friendly error messages, popup-blocked redirect fallback
- 🧵 **Threads / Replies / Nested Comments** — real-time via Firestore `onSnapshot`, offline persistence with multi-tab support
- ▲ **Upvotes** on threads and replies (persisted, one per user)
- 👁 **View counts** (once per browser session per thread)
- 🔗 **Shareable links** — hash routing (`#/t/<id>`), Copy-link button, browser back/forward support
- 🖼 **Image uploads** — client-side compression (≤ 2 MB) → **local SQLite image server** (`server.py` → `images.db`) with progress, token-verified writes, and automatic cleanup on delete
- 🎨 **Theming** — 6 themes (GitHub, OLED, Nord, Gruvbox, Dracula, Light), accent colors, density, font scale, reduce-motion
- ✍️ **Markdown-lite** — fenced code blocks with **syntax highlighting** + copy button, inline code, `**bold**`, auto-linked URLs
- 💾 **Draft autosave** for thread & reply composers, title character counter
- 🔎 **Debounced search**, category filters, Newest / Most Replies / Top sorting, live-refreshing relative timestamps
- ⚡ **PWA** — web manifest, SVG icon, service worker (offline shell + font caching), SEO/OG meta tags
- ⌨️ **Keyboard shortcuts** — `/` to search, `n` for new thread, `Esc` closes modals

## 1. Firebase Config

Only the **6 Firebase Web App config values** from **Firebase Console → Project Settings → Your apps → Web app `</>`** are needed. They are already filled in inside `FIREBASE_CONFIG` at the top of `<script type="module">` in `index.html`.

*(Firebase Web `apiKey` is safe in client code — access is enforced by Auth + security rules.)*

## 2. Enable Firebase Services

1. **Authentication** — *Build → Authentication → Sign-in method*: enable **Google**, **Email/Password**, and **Phone**. Add your hosting domain under *Settings → Authorized domains*.
2. **Cloud Firestore** — create the database and publish `firestore.rules`.

The same Firestore rules are viewable/copyable in-app: **Settings → Firebase & Storage**.

### Phone sign-in: `localhost` is rejected by Firebase

Firebase no longer accepts the `localhost` origin for phone authentication. If phone
sign-in fails with **`auth/invalid-app-credential`** (or the app says the provider is
"off" even though Phone is enabled in the console), it is almost always an
**origin/authorized-domain problem**, not a provider problem:

1. Open the site via **`http://127.0.0.1:8888`** — never `http://localhost:8888`.
2. In **Firebase Console → Authentication → Settings → Authorized domains**, add
   **`127.0.0.1`** (no port). The console may warn *"not a valid host name"* — click
   **Add** anyway.
3. For the deployed site, add its exact domain (e.g. `yousrasamet05.gitlab.io`) the same way.
4. Real SMS numbers require the Firebase **Blaze (pay-as-you-go) plan**; test phone
   numbers configured under *Sign-in method → Phone* work without billing.

The app detects this situation and shows a one-click **"Switch to http://127.0.0.1 now"**
button inside the Phone tab.

## Image Storage (server.py)

Images are **not** stored in Firebase — they live in a SQLite database (`images.db`) served by `server.py`:

```bash
python3 server.py        # listens on http://127.0.0.1:8888 (open this — not localhost)
```

- Uploads verify the poster's Firebase ID token, accept PNG/JPEG/WebP/GIF ≤ 2 MB, and store blobs in `images.db`
- Images are served publicly at `/api/images/<id>` with immutable caching; only the owner's token can delete
- **Local dev:** the app auto-targets `http://localhost:8888`
- **Live site:** the deployed app can't reach your localhost, so expose the server over HTTPS at a **permanent address** (see below) and paste the URL into **Settings → Firebase & Storage → Image Server URL** (saved in the browser — no redeploy needed)

The HTTPS requirement matters: a `https://` page cannot call an `http://` endpoint (mixed content).

### Keeping one permanent address

Quick tunnels (`cloudflared tunnel --url …`) print a **new random URL every run**. For a URL that never changes, pick one of these:

**Option A — Cloudflare named tunnel (free, recommended)**

Requires a domain in your Cloudflare account (any cheap domain works):

```bash
cloudflared tunnel login                      # opens browser, pick your domain
cloudflared tunnel create linux-arena         # permanent tunnel UUID + credentials
cloudflared tunnel route dns linux-arena images.yourdomain.com

# run and auto-restart on reboot (Linux):
sudo cloudflared service install
sudo tee /etc/cloudflared/config.yml <<'EOF'
tunnel: <TUNNEL-UUID-from-create>
credentials-file: /home/hamza/.cloudflared/<TUNNEL-UUID>.json
ingress:
  - hostname: images.yourdomain.com
    service: http://localhost:8888
  - service: http_status:404
EOF
sudo systemctl enable --now cloudflared
```

Your image server is now always at `https://images.yourdomain.com` — paste it into Settings once and forget it.

**Option B — ngrok static domain (free tier)**

```bash
ngrok config add-authtoken <YOUR_TOKEN>       # from dashboard.ngrok.com
ngrok http --domain=your-name.ngrok-free.app 8888   # same URL every time
```

Paste `https://your-name.ngrok-free.app` into Settings. (`ngrok-skip-browser-warning` headers are already sent by the app; note the free ngrok interstitial can still block plain `<img>` loads, so Option A is more reliable for image display.)

**Either way, `python3 server.py` must keep running** for uploads and image serving — consider a systemd unit:

```bash
sudo tee /etc/systemd/system/linux-arena-images.service <<'EOF'
[Unit]
Description=Linux Arena SQLite image server
After=network.target

[Service]
WorkingDirectory=/run/media/hamza/f546baa8-b310-443a-942f-a5176433c20d/linux-arena
ExecStart=/usr/bin/python3 server.py
Restart=always

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl enable --now linux-arena-images
```

## 3. Publish to Firebase Hosting

```bash
npm install -g firebase-tools
firebase login
firebase deploy          # hosting + firestore rules + storage rules
```

`firebase.json` deploys `index.html`, `sw.js`, `manifest.webmanifest`, and `icon.svg` (with `cleanUrls` and cache headers).

## Notes

- `firebase.json` deploys hosting + Firestore rules only (no Firebase Storage on this project)
- `storage.rules` is kept for reference if you ever migrate to Firebase Storage
- `server.py` + `images.db` are excluded from hosting deploys and must run on your own machine
