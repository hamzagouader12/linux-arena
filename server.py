import http.server
import json
import sqlite3
import urllib.request
import urllib.error
import uuid

PORT = 8888
DB_PATH = "images.db"
FIREBASE_API_KEY = "AIzaSyCSHWp5mv51Uv-KHDgAAbLImwVbk8Th8zw"
MAX_BYTES = 2 * 1024 * 1024  # 2 MB
ALLOWED_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}
ALLOWED_ORIGINS = {"https://linuxarena123.web.app", "https://linuxarena123.firebaseapp.com"}

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS images (
                id TEXT PRIMARY KEY,
                author_uid TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                data BLOB NOT NULL,
                created_at INTEGER DEFAULT (strftime('%s', 'now'))
            )
        """)

def verify_firebase_token(auth_header):
    if not auth_header or not auth_header.startswith("Bearer "):
        return None
    token = auth_header.split(" ", 1)[1].strip()
    url = f"https://identitytoolkit.googleapis.com/v1/accounts:lookup?key={FIREBASE_API_KEY}"
    req = urllib.request.Request(
        url,
        data=json.dumps({"idToken": token}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            users = payload.get("users") or []
            return users[0].get("localId") if users else None
    except urllib.error.HTTPError:
        return None

class ImageHandler(http.server.BaseHTTPRequestHandler):
    def _send_cors(self):
        origin = self.headers.get("Origin", "")
        if origin in ALLOWED_ORIGINS or origin.startswith("http://localhost:") or origin.startswith("http://127.0.0.1:"):
            self.send_header("Access-Control-Allow-Origin", origin)
        else:
            self.send_header("Access-Control-Allow-Origin", "https://linuxarena123.web.app")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")

    def _send_json(self, code, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self._send_cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self._send_cors()
        self.end_headers()

    def do_GET(self):
        if not self.path.startswith("/api/images/"):
            return self._send_json(404, {"error": "Not found"})
        img_id = self.path.split("/api/images/", 1)[1].split("?")[0]
        with sqlite3.connect(DB_PATH) as conn:
            row = conn.execute("SELECT mime_type, data FROM images WHERE id = ?", (img_id,)).fetchone()
        if not row:
            return self._send_json(404, {"error": "Image not found"})
        mime_type, data = row
        self.send_response(200)
        self._send_cors()
        self.send_header("Content-Type", mime_type)
        self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/api/images":
            return self._send_json(404, {"error": "Not found"})
        uid = verify_firebase_token(self.headers.get("Authorization"))
        if not uid:
            return self._send_json(401, {"error": "Unauthorized"})
        content_type = (self.headers.get("Content-Type") or "").split(";")[0].strip()
        if content_type not in ALLOWED_TYPES:
            return self._send_json(400, {"error": "Unsupported image type"})
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BYTES:
            return self._send_json(400, {"error": "Image must be between 1 byte and 2 MB"})
        data = self.rfile.read(length)
        img_id = str(uuid.uuid4())
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "INSERT INTO images (id, author_uid, mime_type, data) VALUES (?, ?, ?, ?)",
                (img_id, uid, content_type, data),
            )
        self._send_json(201, {"id": img_id, "path": f"/api/images/{img_id}"})

    def do_DELETE(self):
        if not self.path.startswith("/api/images/"):
            return self._send_json(404, {"error": "Not found"})
        uid = verify_firebase_token(self.headers.get("Authorization"))
        if not uid:
            return self._send_json(401, {"error": "Unauthorized"})
        img_id = self.path.split("/api/images/", 1)[1].split("?")[0]
        with sqlite3.connect(DB_PATH) as conn:
            cur = conn.execute("DELETE FROM images WHERE id = ? AND author_uid = ?", (img_id, uid))
            if cur.rowcount == 0:
                return self._send_json(403, {"error": "Not found or not owner"})
        self._send_json(200, {"deleted": img_id})

if __name__ == "__main__":
    init_db()
    print(f"Linux Arena SQLite Image Server listening on http://0.0.0.0:{PORT}")
    print(f"IMPORTANT: open http://127.0.0.1:{PORT} in the browser (NOT http://localhost:{PORT}).")
    print("Firebase phone sign-in rejects the 'localhost' origin (auth/invalid-app-credential),")
    print("and '127.0.0.1' must be added in Firebase Console > Authentication > Settings > Authorized domains.")
    http.server.ThreadingHTTPServer(("0.0.0.0", PORT), ImageHandler).serve_forever()
