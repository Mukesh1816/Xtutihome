import base64
import csv
import hashlib
import hmac
import io
import json
import mimetypes
import os
import re
import smtplib
import threading
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
PRODUCTS_IMG_DIR = os.path.join(STATIC_DIR, "images", "products")
DATA_DIR = os.environ.get("DATA_DIR", os.path.join(BASE_DIR, "data"))
UPLOADED_IMG_DIR = os.path.join(DATA_DIR, "uploaded_images")
PRODUCTS_FILE = os.path.join(DATA_DIR, "products.json")
ORDERS_FILE = os.path.join(DATA_DIR, "orders.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
CATEGORIES_FILE = os.path.join(DATA_DIR, "categories.json")
COUPONS_FILE = os.path.join(DATA_DIR, "coupons.json")
IG_VIDEOS_FILE = os.path.join(DATA_DIR, "instagram_videos.json")
ADMINS_FILE = os.path.join(DATA_DIR, "admins.json")

DEFAULT_SETTINGS = {
    "upi_id": "9810069119@upi",
    "upi_payee_name": "Xtuti by Poonam Barman",
    "facebook_url": "https://www.facebook.com/xtutipoonam/",
    "instagram_url": "https://www.instagram.com/xtutihome",
    "ig_access_token": os.environ.get("IG_ACCESS_TOKEN", ""),
    "cod_enabled": False,
    "store_address": "237 lower, Ground floor, C Block, Kailash Hills, East of Kailash, New Delhi, Delhi 110065",
    "store_email": "xtutithestore_@hotmail.com",
    "notify_email": os.environ.get("NOTIFY_EMAIL", "xtutithestore_@hotmail.com"),
    "about_p1": "Xtuti has been India’s brand leader in the artefacts segment. Ever pioneering and ever leading in bringing out the latest design elements for utility in every home. It is our prime objective to deliver the best quality product and services with upgraded R&D measures.",
    "about_p2": "Xtuti is undergoing a metamorphosis with growing consumers aspirations generating an overdrive of competition across the market. In such a scenario it’s the vision armed with high end upgraded technology and innovative niche designs which rules the roost. Realising this we have set our objectives clear and pragmatic and that is to keep our consumers at the center of our endeavour. Our quest for better corporate performance and greater customer satisfaction would very soon begin to show even better results.",
}

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "Xtutistoreadmin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Xtuti@Store@Admin")
STANDARD_USERNAME = os.environ.get("STANDARD_USERNAME", "Xtutihome")
STANDARD_PASSWORD = os.environ.get("STANDARD_PASSWORD", "Xtuti@Home@Admin")
ORDERS_USERNAME = os.environ.get("ORDERS_USERNAME", "Xtutihome")
ORDERS_PASSWORD = os.environ.get("ORDERS_PASSWORD", "Xtuti@Poonam")
ADMIN_SECRET = os.environ.get("ADMIN_SECRET", f"{ADMIN_USERNAME}:{ADMIN_PASSWORD}:xtuti")


def hash_password(pw):
    return hashlib.sha256(str(pw).encode("utf-8")).hexdigest()


ALL_PERMS = ("products", "categories", "bulk", "orders", "coupons", "settings")
DEFAULT_ROLE_PERMS = {
    "admin": list(ALL_PERMS) + ["users"],
    "standard": ["products", "categories", "orders", "coupons"],
    "orders_coupons": ["orders", "coupons"],
}


def get_user_permissions(user_obj):
    role = user_obj.get("role", "admin")
    if role == "admin":
        return list(DEFAULT_ROLE_PERMS["admin"])
    custom = user_obj.get("permissions")
    if isinstance(custom, list):
        return [p for p in custom if p in ALL_PERMS]
    return list(DEFAULT_ROLE_PERMS.get(role, ["orders", "coupons"]))


def load_admins():
    admins = []
    if os.path.exists(ADMINS_FILE):
        try:
            with open(ADMINS_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                if isinstance(saved, list):
                    admins = [
                        {
                            "username": a["username"],
                            "password_hash": a["password_hash"],
                            "role": a.get("role", "admin"),
                            **({"permissions": a["permissions"]} if isinstance(a.get("permissions"), list) else {}),
                        }
                        for a in saved
                        if a.get("username") and a.get("password_hash")
                    ]
        except (json.JSONDecodeError, OSError):
            pass
    if not admins:
        admins = [
            {"username": ADMIN_USERNAME, "password_hash": hash_password(ADMIN_PASSWORD), "role": "admin"},
            {"username": STANDARD_USERNAME, "password_hash": hash_password(STANDARD_PASSWORD), "role": "standard"},
            {"username": ORDERS_USERNAME, "password_hash": hash_password(ORDERS_PASSWORD), "role": "orders_coupons"},
        ]
    elif not any(a.get("role") == "orders_coupons" for a in admins):
        admins.append({"username": ORDERS_USERNAME, "password_hash": hash_password(ORDERS_PASSWORD), "role": "orders_coupons"})
    return admins


def save_admins(admins):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(ADMINS_FILE, "w", encoding="utf-8") as f:
        json.dump(admins, f, indent=2, ensure_ascii=False)


def make_token(username, role="admin"):
    payload = f"{username}|{role}"
    sig = hmac.new(ADMIN_SECRET.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}:{sig}"


def verify_token(token):
    if not token or ":" not in token:
        return None
    payload, sig = token.split(":", 1)
    username, role = (payload.split("|", 1) if "|" in payload else (payload, None))
    expected = make_token(username, role) if role else make_token(username)
    if not hmac.compare_digest(token, expected):
        return None
    if role:
        return next((a for a in load_admins() if a["username"] == username and a.get("role", "admin") == role), None)
    return next((a for a in load_admins() if a["username"] == username), None)


def load_settings():
    settings = dict(DEFAULT_SETTINGS)
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                if isinstance(saved, dict):
                    for k, v in saved.items():
                        if k == "notify_email" and v is not None:
                            settings[k] = str(v).strip()
                        elif v is not None and v != "":
                            settings[k] = v
        except (json.JSONDecodeError, OSError):
            pass
    return settings


def save_settings(settings):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2, ensure_ascii=False)


def load_categories():
    cats = []
    if os.path.exists(CATEGORIES_FILE):
        try:
            with open(CATEGORIES_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                if isinstance(saved, list):
                    cats = [str(c).strip() for c in saved if str(c).strip()]
        except (json.JSONDecodeError, OSError):
            pass
    if not cats:
        seen = set()
        for p in load_products():
            c = str(p.get("category", "")).strip()
            if c and c not in seen:
                seen.add(c)
                cats.append(c)
    return cats


def save_categories(categories):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(CATEGORIES_FILE, "w", encoding="utf-8") as f:
        json.dump(categories, f, indent=2, ensure_ascii=False)


def load_coupons():
    if os.path.exists(COUPONS_FILE):
        try:
            with open(COUPONS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data
        except (json.JSONDecodeError, OSError):
            pass
    return []


def save_coupons(coupons):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(COUPONS_FILE, "w", encoding="utf-8") as f:
        json.dump(coupons, f, indent=2, ensure_ascii=False)


def evaluate_coupon(code, subtotal):
    clean = str(code or "").strip().upper()
    if not clean:
        return None, 0, "Please enter a coupon code."
    coupon = next((c for c in load_coupons() if str(c.get("code", "")).strip().upper() == clean), None)
    if not coupon or not coupon.get("active", True):
        return None, 0, "Coupon code is invalid or expired."
    min_order = max(0, int(float(coupon.get("min_order", 0) or 0)))
    if subtotal < min_order:
        return None, 0, f"Minimum order of ₹{min_order} required for {clean}."
    ctype = str(coupon.get("type", "percent")).lower()
    val = max(0, int(float(coupon.get("value", 0) or 0)))
    if ctype == "flat":
        discount = min(subtotal, val)
    else:
        val = min(val, 100)
        discount = min(subtotal, round(subtotal * val / 100))
    return coupon, discount, ""


def load_ig_videos():
    if os.path.exists(IG_VIDEOS_FILE):
        try:
            with open(IG_VIDEOS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data[:10]
        except (json.JSONDecodeError, OSError):
            pass
    return []


def save_ig_videos(videos):
    os.makedirs(DATA_DIR, exist_ok=True)
    trimmed = list(videos)[:10]
    with open(IG_VIDEOS_FILE, "w", encoding="utf-8") as f:
        json.dump(trimmed, f, indent=2, ensure_ascii=False)
    return trimmed


def sync_instagram_videos(token):
    token = str(token or "").strip()
    if not token:
        return None, "Instagram Graph API Access Token is not configured."
    import urllib.request
    import urllib.parse
    url = (
        "https://graph.instagram.com/me/media?"
        + urllib.parse.urlencode({
            "fields": "id,caption,media_type,media_url,thumbnail_url,permalink,timestamp",
            "limit": "30",
            "access_token": token,
        })
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        return None, f"Instagram sync failed: {e}"

    items = payload.get("data") or []
    videos = [
        {
            "id": str(it.get("id", "")),
            "caption": str(it.get("caption", "") or "").strip()[:180],
            "media_url": str(it.get("media_url", "")),
            "thumbnail_url": str(it.get("thumbnail_url", "")),
            "permalink": str(it.get("permalink", "")),
            "timestamp": str(it.get("timestamp", "")),
        }
        for it in items
        if str(it.get("media_type", "")).upper() == "VIDEO"
    ]
    videos.sort(key=lambda v: v.get("timestamp", ""), reverse=True)
    saved = save_ig_videos(videos[:10])
    return saved, ""


def _ig_auto_sync_loop():
    import time
    while True:
        try:
            tok = load_settings().get("ig_access_token", "")
            if tok:
                sync_instagram_videos(tok)
        except Exception:
            pass
        time.sleep(6 * 3600)


SEED_PRODUCTS_FILE = os.path.join(BASE_DIR, "seed", "products.json")


def load_products():
    if not os.path.exists(PRODUCTS_FILE) and os.path.exists(SEED_PRODUCTS_FILE):
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(SEED_PRODUCTS_FILE, "r", encoding="utf-8") as src, open(PRODUCTS_FILE, "w", encoding="utf-8") as dst:
            dst.write(src.read())
    with open(PRODUCTS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_products(products):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(PRODUCTS_FILE, "w", encoding="utf-8") as f:
        json.dump(products, f, indent=2, ensure_ascii=False)


def load_orders():
    if not os.path.exists(ORDERS_FILE):
        return []
    try:
        with open(ORDERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return []


def save_order(order_data):
    orders = load_orders()
    orders.append(order_data)
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(ORDERS_FILE, "w", encoding="utf-8") as f:
        json.dump(orders, f, indent=2, ensure_ascii=False)


def send_order_email_async(order_record):
    smtp_user = os.environ.get("SMTP_USER", "").strip()
    smtp_pass = os.environ.get("SMTP_PASS", "").strip()
    if not smtp_user or not smtp_pass:
        return

    smtp_host = os.environ.get("SMTP_HOST", "smtp.gmail.com").strip()
    smtp_port = int(os.environ.get("SMTP_PORT", "587"))
    settings = load_settings()
    to_email = str(settings.get("notify_email", "")).strip()

    def _send():
        try:
            cust = order_record.get("customer") or {}
            recipients = []
            if to_email and "@" in to_email:
                recipients.append(to_email)
            if cust.get("email") and "@" in cust["email"] and cust["email"] not in recipients:
                recipients.append(cust["email"])
            if not recipients:
                return
            items_lines = "\n".join(
                f"  - {i['name']} ({i['sku']}) x{i['qty']} = Rs. {i['line_total']}"
                for i in order_record.get("items", [])
            )
            body = (
                f"New Order Received on Xtuti Home!\n\n"
                f"Order ID: {order_record['order_id']}\n"
                f"Status: {order_record.get('status', 'Pending')}\n"
                f"Payment: {order_record.get('payment_method', 'UPI')}\n"
                f"Shipping: {order_record.get('shipping_method', '')}\n\n"
                f"Customer Details:\n"
                f"  Name: {cust.get('name', '')}\n"
                f"  Phone: {cust.get('phone', '')}\n"
                f"  Email: {cust.get('email', '')}\n"
                f"  Address: {cust.get('address', '')}\n\n"
                f"Items:\n{items_lines}\n\n"
                f"Total: Rs. {order_record.get('total', 0)}\n"
            )
            msg = EmailMessage()
            msg["Subject"] = f"Xtuti New Order: {order_record['order_id']} (Rs. {order_record.get('total', 0)})"
            msg["From"] = smtp_user
            msg["To"] = ", ".join(recipients)
            msg.set_content(body)

            with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                server.starttls()
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        except Exception as exc:
            print(f"Email notification failed: {exc}", flush=True)

    threading.Thread(target=_send, daemon=True).start()


def slugify(text):
    text = text.lower().replace("&", " ")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def save_base64_image(data_url, filename_hint):
    os.makedirs(UPLOADED_IMG_DIR, exist_ok=True)
    if "," in data_url:
        header, b64_data = data_url.split(",", 1)
    else:
        header, b64_data = "", data_url

    ext = ".jpg"
    if "image/png" in header:
        ext = ".png"
    elif "image/webp" in header:
        ext = ".webp"
    elif filename_hint and "." in filename_hint:
        cand = os.path.splitext(filename_hint)[1].lower()
        if cand in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
            ext = cand

    safe_base = slugify(os.path.splitext(filename_hint or "product")[0]) or "product"
    filename = f"{safe_base}-{uuid.uuid4().hex[:6]}{ext}"
    out_path = os.path.join(UPLOADED_IMG_DIR, filename)
    with open(out_path, "wb") as f:
        f.write(base64.b64decode(b64_data))
    return f"/media/{filename}"


class StoreHandler(BaseHTTPRequestHandler):
    def _send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def _require_role(self, *roles):
        token = self.headers.get("X-Admin-Token", "")
        user = verify_token(token)
        if not user:
            self._send_json(401, {"error": "Unauthorized. Please login again."})
            return False
        if user.get("role", "admin") not in roles:
            self._send_json(403, {"error": "Permission denied for standard user."})
            return False
        return True

    def _require_admin(self):
        return self._require_role("admin")

    def _require_staff(self):
        return self._require_role("admin", "standard")

    def _require_orders_coupons(self):
        return self._require_role("admin", "standard", "orders_coupons")

    def _require_perm(self, perm):
        token = self.headers.get("X-Admin-Token", "")
        user = verify_token(token)
        if not user:
            self._send_json(401, {"error": "Unauthorized. Please login again."})
            return False
        if perm not in get_user_permissions(user):
            self._send_json(403, {"error": f"Permission '{perm}' denied for this user."})
            return False
        return True

    def _serve_file(self, file_path):
        if not os.path.isfile(file_path):
            self.send_error(404, "File not found")
            return
        mime_type, _ = mimetypes.guess_type(file_path)
        if not mime_type:
            mime_type = "application/octet-stream"
        if mime_type.startswith("text/") or mime_type == "application/javascript":
            mime_type += "; charset=utf-8"

        with open(file_path, "rb") as f:
            content = f.read()

        self.send_response(200)
        self.send_header("Content-Type", mime_type)
        self.send_header("Content-Length", str(len(content)))
        if "/images/" in file_path.replace("\\", "/"):
            self.send_header("Cache-Control", "public, max-age=86400")
        else:
            self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/health":
            return self._send_json(200, {"status": "ok"})

        if path == "/api/products":
            return self._send_json(200, load_products())

        if path == "/api/settings":
            return self._send_json(200, load_settings())

        if path == "/api/categories":
            return self._send_json(200, load_categories())

        if path == "/api/instagram-videos":
            return self._send_json(200, load_ig_videos())

        if path == "/api/admin/coupons":
            if not self._require_perm("coupons"):
                return
            return self._send_json(200, load_coupons())

        if path == "/api/admin/orders":
            if not self._require_perm("orders"):
                return
            return self._send_json(200, list(reversed(load_orders())))

        if path == "/api/admin/users":
            if not self._require_admin():
                return
            return self._send_json(
                200,
                [
                    {
                        "username": a["username"],
                        "role": a.get("role", "admin"),
                        "permissions": get_user_permissions(a),
                    }
                    for a in load_admins()
                ],
            )

        if path == "/api/admin/products/export-zip":
            if not self._require_perm("products"):
                return
            products = load_products()
            csv_buf = io.StringIO()
            csv_buf.write("\ufeff")
            writer = csv.writer(csv_buf)
            writer.writerow([
                "SKU", "Name", "Regular price", "Stock",
                "Categories", "Short description", "Description", "Is featured?",
            ])
            zip_buf = io.BytesIO()
            with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for p in products:
                    sku = str(p.get("sku", "")).strip()
                    writer.writerow([
                        sku,
                        p.get("name", ""),
                        p.get("price", 0),
                        p.get("stock", 0),
                        p.get("category", ""),
                        p.get("short_description", ""),
                        p.get("description", ""),
                        1 if p.get("featured") else 0,
                    ])
                    img_url = str(p.get("image", "")).strip()
                    src_file = ""
                    if img_url.startswith("/media/"):
                        src_file = os.path.join(UPLOADED_IMG_DIR, os.path.basename(img_url))
                    elif img_url.startswith("/static/"):
                        src_file = os.path.join(BASE_DIR, img_url.lstrip("/").replace("/", os.sep))
                    if sku and src_file and os.path.isfile(src_file) and "xtuti-logo-square" not in src_file:
                        ext = os.path.splitext(src_file)[1].lower() or ".jpg"
                        zf.write(src_file, arcname=f"photos/{sku}{ext}")
                zf.writestr("xtuti-products.csv", csv_buf.getvalue().encode("utf-8"))
            body = zip_buf.getvalue()
            fname = f"xtuti-products-backup-{datetime.now(timezone.utc).strftime('%Y%m%d')}.zip"
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/api/admin/orders/export":
            if not self._require_perm("orders"):
                return
            buf = io.StringIO()
            buf.write("\ufeff")
            writer = csv.writer(buf)
            writer.writerow([
                "Order ID",
                "Date & Time",
                "Status",
                "Payment Method",
                "Shipping",
                "Customer Name",
                "Phone",
                "Email",
                "Address",
                "Items",
                "Total (INR)",
            ])
            for o in reversed(load_orders()):
                cust = o.get("customer") or {}
                items_str = "; ".join(
                    f"{i.get('name', '')} ({i.get('sku', '')}) x{i.get('qty', 1)}"
                    for i in (o.get("items") or [])
                )
                writer.writerow([
                    o.get("order_id", ""),
                    o.get("created_at", ""),
                    o.get("status", "Pending"),
                    o.get("payment_method", "COD"),
                    o.get("shipping_method", ""),
                    cust.get("name", ""),
                    cust.get("phone", ""),
                    cust.get("email", ""),
                    cust.get("address", ""),
                    items_str,
                    o.get("total", 0),
                ])
            body = buf.getvalue().encode("utf-8")
            fname = f"xtuti-orders-{datetime.now(timezone.utc).strftime('%Y%m%d')}.csv"
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/" or path == "/index.html":
            return self._serve_file(os.path.join(STATIC_DIR, "index.html"))

        if path == "/admin" or path == "/admin/":
            return self._serve_file(os.path.join(STATIC_DIR, "admin.html"))

        if path.startswith("/media/"):
            rel_path = path[len("/media/"):].lstrip("/")
            safe_path = os.path.normpath(os.path.join(UPLOADED_IMG_DIR, rel_path))
            if not safe_path.startswith(os.path.normpath(UPLOADED_IMG_DIR)):
                self.send_error(403, "Forbidden")
                return
            return self._serve_file(safe_path)

        if path.startswith("/static/"):
            rel_path = path[len("/static/"):].lstrip("/")
            safe_path = os.path.normpath(os.path.join(STATIC_DIR, rel_path))
            if not safe_path.startswith(os.path.normpath(STATIC_DIR)):
                self.send_error(403, "Forbidden")
                return
            return self._serve_file(safe_path)

        self.send_error(404, "Not found")

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/order":
            return self._handle_create_order()

        if path == "/api/admin/login":
            try:
                data = self._read_json()
            except (ValueError, json.JSONDecodeError):
                return self._send_json(400, {"error": "Invalid JSON"})
            user = str(data.get("username", "")).strip()
            pw = str(data.get("password", ""))
            pw_hash = hash_password(pw)
            matched = next(
                (a for a in load_admins() if hmac.compare_digest(a["username"], user) and hmac.compare_digest(a["password_hash"], pw_hash)),
                None,
            )
            if matched:
                return self._send_json(
                    200,
                    {
                        "ok": True,
                        "token": make_token(matched["username"], matched.get("role", "admin")),
                        "username": matched["username"],
                        "role": matched.get("role", "admin"),
                        "permissions": get_user_permissions(matched),
                    },
                )
            return self._send_json(401, {"error": "Wrong username or password"})

        if path == "/api/admin/users":
            if not self._require_admin():
                return
            try:
                data = self._read_json()
            except (ValueError, json.JSONDecodeError):
                return self._send_json(400, {"error": "Invalid JSON"})
            user = str(data.get("username", "")).strip()
            pw = str(data.get("password", ""))
            role = str(data.get("role", "admin")).strip().lower()
            if role not in ("admin", "standard", "orders_coupons"):
                role = "admin"
            if not user or len(pw) < 4:
                return self._send_json(400, {"error": "Username and at least a 4-character password are required."})
            admins = load_admins()
            if any(a["username"].lower() == user.lower() for a in admins):
                return self._send_json(409, {"error": f"User '{user}' already exists."})
            admins.append({"username": user, "password_hash": hash_password(pw), "role": role})
            save_admins(admins)
            return self._send_json(
                201,
                {"users": [{"username": a["username"], "role": a.get("role", "admin")} for a in admins]},
            )

        if path == "/api/admin/products":
            if not self._require_perm("products"):
                return
            return self._handle_add_product()

        if path == "/api/admin/bulk-csv":
            if not self._require_perm("bulk"):
                return
            return self._handle_bulk_csv()

        if path == "/api/admin/bulk-images":
            if not self._require_perm("bulk"):
                return
            return self._handle_bulk_images()

        if path == "/api/admin/categories":
            if not self._require_perm("categories"):
                return
            try:
                data = self._read_json()
            except (ValueError, json.JSONDecodeError):
                return self._send_json(400, {"error": "Invalid JSON"})
            name = str(data.get("name", "")).strip()
            if not name:
                return self._send_json(400, {"error": "Category name is required."})
            cats = load_categories()
            if any(c.lower() == name.lower() for c in cats):
                return self._send_json(409, {"error": f"Category '{name}' already exists."})
            cats.append(name)
            save_categories(cats)
            return self._send_json(201, {"categories": cats})

        if path == "/api/coupons/validate":
            try:
                data = self._read_json()
            except (ValueError, json.JSONDecodeError):
                return self._send_json(400, {"error": "Invalid JSON"})
            code = str(data.get("code", "")).strip().upper()
            subtotal = max(0, int(float(data.get("subtotal", 0) or 0)))
            coupon, discount, err = evaluate_coupon(code, subtotal)
            if err:
                return self._send_json(400, {"error": err})
            return self._send_json(200, {
                "valid": True,
                "code": coupon["code"],
                "type": coupon["type"],
                "value": coupon["value"],
                "min_order": coupon.get("min_order", 0),
                "discount": discount,
                "final_total": max(0, subtotal - discount),
            })

        if path == "/api/admin/coupons":
            if not self._require_perm("coupons"):
                return
            try:
                data = self._read_json()
            except (ValueError, json.JSONDecodeError):
                return self._send_json(400, {"error": "Invalid JSON"})
            code = re.sub(r"[^A-Z0-9_-]", "", str(data.get("code", "")).strip().upper())
            ctype = str(data.get("type", "percent")).strip().lower()
            if ctype not in ("percent", "flat"):
                ctype = "percent"
            value = max(0, int(float(data.get("value", 0) or 0)))
            if value == 0 and code:
                m = re.search(r"(\d{1,3})", code)
                if m and 1 <= int(m.group(1)) <= 100:
                    ctype = "percent"
                    value = int(m.group(1))
            min_order = max(0, int(float(data.get("min_order", 0) or 0)))
            if not code or value <= 0:
                return self._send_json(400, {"error": "Coupon code and positive discount value are required."})
            if ctype == "percent" and value > 100:
                return self._send_json(400, {"error": "Percentage discount cannot exceed 100%."})
            coupons = load_coupons()
            if any(str(c.get("code", "")).upper() == code for c in coupons):
                return self._send_json(409, {"error": f"Coupon '{code}' already exists."})
            ist = timezone(timedelta(hours=5, minutes=30))
            coupons.append({
                "code": code,
                "type": ctype,
                "value": value,
                "min_order": min_order,
                "active": True,
                "created_at": datetime.now(ist).isoformat(),
            })
            save_coupons(coupons)
            return self._send_json(201, {"coupons": coupons})

        if path == "/api/admin/instagram-videos/sync":
            if not self._require_perm("settings"):
                return
            try:
                data = self._read_json()
            except (ValueError, json.JSONDecodeError):
                data = {}
            tok = str(data.get("ig_access_token", "")).strip() or load_settings().get("ig_access_token", "")
            if tok and data.get("ig_access_token"):
                s = load_settings()
                s["ig_access_token"] = tok
                save_settings(s)
            videos, err = sync_instagram_videos(tok)
            if err:
                return self._send_json(400, {"error": err})
            return self._send_json(200, {"videos": videos, "count": len(videos)})

        if path == "/api/admin/instagram-videos":
            if not self._require_perm("settings"):
                return
            try:
                data = self._read_json()
            except (ValueError, json.JSONDecodeError):
                return self._send_json(400, {"error": "Invalid JSON"})
            permalink = str(data.get("permalink", "")).strip()
            caption = str(data.get("caption", "")).strip()[:180]
            if not permalink or "instagram.com" not in permalink:
                return self._send_json(400, {"error": "Valid Instagram Reel/Post URL is required."})
            ist = timezone(timedelta(hours=5, minutes=30))
            videos = load_ig_videos()
            videos.insert(0, {
                "id": f"manual-{uuid.uuid4().hex[:8]}",
                "caption": caption,
                "media_url": "",
                "thumbnail_url": "",
                "permalink": permalink,
                "timestamp": datetime.now(ist).isoformat(),
            })
            saved = save_ig_videos(videos)
            return self._send_json(201, {"videos": saved})

        self.send_error(404, "Not found")

    def do_PUT(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/admin/users":
            if not self._require_admin():
                return
            try:
                data = self._read_json()
            except (ValueError, json.JSONDecodeError):
                return self._send_json(400, {"error": "Invalid JSON"})
            user = str(data.get("username", "")).strip()
            pw = str(data.get("password", ""))
            role = str(data.get("role", "")).strip().lower()
            has_pw = bool(pw)
            has_perms = "permissions" in data and isinstance(data["permissions"], list)
            if not user or (not has_pw and not has_perms):
                return self._send_json(400, {"error": "Username and password or permissions are required."})
            if has_pw and len(pw) < 4:
                return self._send_json(400, {"error": "Password must be at least 4 characters."})
            admins = load_admins()
            target = next(
                (a for a in admins if a["username"] == user and (not role or a.get("role", "admin") == role)),
                None,
            )
            if not target:
                return self._send_json(404, {"error": f"User '{user}' not found."})
            if has_pw:
                target["password_hash"] = hash_password(pw)
            if has_perms and target.get("role", "admin") != "admin":
                target["permissions"] = [p for p in data["permissions"] if p in ALL_PERMS]
            save_admins(admins)
            return self._send_json(200, {"ok": True, "username": user, "permissions": get_user_permissions(target)})

        if parsed.path == "/api/admin/settings":
            if not self._require_perm("settings"):
                return
            try:
                data = self._read_json()
            except (ValueError, json.JSONDecodeError):
                return self._send_json(400, {"error": "Invalid JSON"})
            upi_id = str(data.get("upi_id", "")).strip()
            payee = str(data.get("upi_payee_name", "")).strip() or DEFAULT_SETTINGS["upi_payee_name"]
            fb_url = str(data.get("facebook_url", "")).strip() or DEFAULT_SETTINGS["facebook_url"]
            ig_url = str(data.get("instagram_url", "")).strip() or DEFAULT_SETTINGS["instagram_url"]
            if not upi_id or "@" not in upi_id:
                return self._send_json(400, {"error": "Valid UPI ID (with @) is required."})
            updated = {
                "upi_id": upi_id,
                "upi_payee_name": payee,
                "facebook_url": fb_url,
                "instagram_url": ig_url,
                "cod_enabled": bool(data.get("cod_enabled", False)),
                "store_address": str(data.get("store_address", "")).strip() or DEFAULT_SETTINGS["store_address"],
                "store_email": str(data.get("store_email", "")).strip() or DEFAULT_SETTINGS["store_email"],
                "notify_email": str(data.get("notify_email", "")).strip(),
                "about_p1": str(data.get("about_p1", "")).strip() or DEFAULT_SETTINGS["about_p1"],
                "about_p2": str(data.get("about_p2", "")).strip() or DEFAULT_SETTINGS["about_p2"],
            }
            save_settings(updated)
            return self._send_json(200, updated)

        if parsed.path == "/api/admin/categories":
            if not self._require_perm("categories"):
                return
            try:
                data = self._read_json()
            except (ValueError, json.JSONDecodeError):
                return self._send_json(400, {"error": "Invalid JSON"})
            old_name = str(data.get("old_name", "")).strip()
            new_name = str(data.get("new_name", "")).strip()
            if not old_name or not new_name:
                return self._send_json(400, {"error": "Both old_name and new_name are required."})
            cats = load_categories()
            cats = [new_name if c == old_name else c for c in cats]
            if new_name not in cats:
                cats.append(new_name)
            save_categories(cats)
            products = load_products()
            for p in products:
                if p.get("category") == old_name:
                    p["category"] = new_name
            save_products(products)
            return self._send_json(200, {"categories": cats})

        if parsed.path.startswith("/api/admin/coupons/"):
            if not self._require_perm("coupons"):
                return
            code = unquote(parsed.path[len("/api/admin/coupons/"):]).strip().upper()
            try:
                data = self._read_json()
            except (ValueError, json.JSONDecodeError):
                return self._send_json(400, {"error": "Invalid JSON"})
            coupons = load_coupons()
            target = next((c for c in coupons if str(c.get("code", "")).upper() == code), None)
            if not target:
                return self._send_json(404, {"error": f"Coupon {code} not found"})
            if "active" in data:
                target["active"] = bool(data["active"])
            save_coupons(coupons)
            return self._send_json(200, {"coupons": coupons})

        if parsed.path.startswith("/api/admin/orders/"):
            if not self._require_perm("orders"):
                return
            order_id = unquote(parsed.path[len("/api/admin/orders/"):]).strip()
            try:
                data = self._read_json()
            except (ValueError, json.JSONDecodeError):
                return self._send_json(400, {"error": "Invalid JSON"})
            new_status = str(data.get("status", "")).strip()
            if not new_status:
                return self._send_json(400, {"error": "Status is required."})
            orders = load_orders()
            target = next((o for o in orders if o.get("order_id") == order_id), None)
            if not target:
                return self._send_json(404, {"error": f"Order {order_id} not found"})
            target["status"] = new_status
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(ORDERS_FILE, "w", encoding="utf-8") as f:
                json.dump(orders, f, indent=2, ensure_ascii=False)
            return self._send_json(200, target)

        if parsed.path.startswith("/api/admin/orders/"):
            if not self._require_perm("orders"):
                return
            order_id = unquote(parsed.path[len("/api/admin/orders/"):]).strip()
            orders = load_orders()
            remaining = [o for o in orders if o.get("order_id") != order_id]
            if len(remaining) == len(orders):
                return self._send_json(404, {"error": f"Order {order_id} not found"})
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(ORDERS_FILE, "w", encoding="utf-8") as f:
                json.dump(remaining, f, indent=2, ensure_ascii=False)
            return self._send_json(200, {"deleted": order_id})

        if not parsed.path.startswith("/api/admin/products/"):
            self.send_error(404, "Not found")
            return
        if not self._require_perm("products"):
            return
        caller = verify_token(self.headers.get("X-Admin-Token", ""))
        is_standard = caller and caller.get("role") == "standard"

        sku = unquote(parsed.path[len("/api/admin/products/"):]).strip()
        try:
            data = self._read_json()
        except (ValueError, json.JSONDecodeError):
            return self._send_json(400, {"error": "Invalid JSON"})

        products = load_products()
        target = next((p for p in products if p["sku"].lower() == sku.lower()), None)
        if not target:
            return self._send_json(404, {"error": f"Product {sku} not found"})

        if is_standard:
            for field in ("name", "short_description", "description"):
                if field in data and str(data[field]).strip():
                    target[field] = str(data[field]).strip()
            if "price" in data:
                target["price"] = max(0, int(float(data["price"])))
            if "stock" in data:
                target["stock"] = max(0, int(data["stock"]))
                target["in_stock"] = target["stock"] > 0
            if "featured" in data:
                target["featured"] = bool(data["featured"])
        else:
            for field in ("name", "category", "short_description", "description"):
                if field in data and str(data[field]).strip():
                    target[field] = str(data[field]).strip()
            if "price" in data:
                target["price"] = max(0, int(float(data["price"])))
            if "stock" in data:
                target["stock"] = max(0, int(data["stock"]))
                target["in_stock"] = target["stock"] > 0
            if "featured" in data:
                target["featured"] = bool(data["featured"])
            if data.get("image_data"):
                target["image"] = save_base64_image(data["image_data"], data.get("image_name", target["sku"]))

        if "show_variants" in data:
            target["show_variants"] = bool(data["show_variants"])
        if "variants" in data and isinstance(data["variants"], list):
            clean_vars = []
            for v in data["variants"]:
                lbl = str(v.get("label", "")).strip() if isinstance(v, dict) else ""
                if lbl:
                    vprice = max(0, int(float(v.get("price", 0) or 0)))
                    clean_vars.append({"label": lbl, "price": vprice})
            if clean_vars:
                target["variants"] = clean_vars
                if target.get("show_variants", True):
                    target["price"] = clean_vars[0]["price"]
            else:
                target.pop("variants", None)

        save_products(products)
        return self._send_json(200, target)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/admin/users/"):
            if not self._require_admin():
                return
            user = unquote(parsed.path[len("/api/admin/users/"):]).strip()
            admins = load_admins()
            if len(admins) <= 1:
                return self._send_json(400, {"error": "Cannot delete the last admin user."})
            remaining = [a for a in admins if a["username"] != user]
            if len(remaining) == len(admins):
                return self._send_json(404, {"error": f"User '{user}' not found."})
            save_admins(remaining)
            return self._send_json(200, {"users": [{"username": a["username"]} for a in remaining]})

        if parsed.path.startswith("/api/admin/categories/"):
            if not self._require_perm("categories"):
                return
            name = unquote(parsed.path[len("/api/admin/categories/"):]).strip()
            cats = load_categories()
            remaining = [c for c in cats if c != name]
            if len(remaining) == len(cats):
                return self._send_json(404, {"error": f"Category '{name}' not found"})
            save_categories(remaining)
            return self._send_json(200, {"categories": remaining})

        if parsed.path.startswith("/api/admin/coupons/"):
            if not self._require_perm("coupons"):
                return
            code = unquote(parsed.path[len("/api/admin/coupons/"):]).strip().upper()
            coupons = load_coupons()
            remaining = [c for c in coupons if str(c.get("code", "")).upper() != code]
            if len(remaining) == len(coupons):
                return self._send_json(404, {"error": f"Coupon {code} not found"})
            save_coupons(remaining)
            return self._send_json(200, {"coupons": remaining})

        if parsed.path.startswith("/api/admin/instagram-videos/"):
            if not self._require_perm("settings"):
                return
            vid_id = unquote(parsed.path[len("/api/admin/instagram-videos/"):]).strip()
            videos = load_ig_videos()
            remaining = [v for v in videos if str(v.get("id", "")) != vid_id]
            save_ig_videos(remaining)
            return self._send_json(200, {"videos": remaining})

        if parsed.path.startswith("/api/admin/orders/"):
            if not self._require_perm("orders"):
                return
            order_id = unquote(parsed.path[len("/api/admin/orders/"):]).strip()
            orders = load_orders()
            remaining = [o for o in orders if o.get("order_id") != order_id]
            if len(remaining) == len(orders):
                return self._send_json(404, {"error": f"Order {order_id} not found"})
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(ORDERS_FILE, "w", encoding="utf-8") as f:
                json.dump(remaining, f, indent=2, ensure_ascii=False)
            return self._send_json(200, {"deleted": order_id})

        if not parsed.path.startswith("/api/admin/products/"):
            self.send_error(404, "Not found")
            return
        if not self._require_perm("products"):
            return

        sku = unquote(parsed.path[len("/api/admin/products/"):]).strip()
        products = load_products()
        removed = [p for p in products if p["sku"].lower() == sku.lower()]
        if not removed:
            return self._send_json(404, {"error": f"Product {sku} not found"})

        remaining = [p for p in products if p["sku"].lower() != sku.lower()]
        save_products(remaining)

        used_images = {p.get("image") for p in remaining}
        for p in removed:
            img_url = p.get("image", "")
            if img_url in used_images:
                continue
            img_file = None
            if img_url.startswith("/media/"):
                img_file = os.path.join(UPLOADED_IMG_DIR, os.path.basename(img_url))
            elif img_url.startswith("/static/images/products/"):
                img_file = os.path.join(PRODUCTS_IMG_DIR, os.path.basename(img_url))
            if img_file and os.path.isfile(img_file):
                try:
                    os.remove(img_file)
                except OSError:
                    pass

        return self._send_json(200, {"deleted": sku, "remaining": len(remaining)})

    def _handle_add_product(self):
        try:
            data = self._read_json()
        except (ValueError, json.JSONDecodeError):
            return self._send_json(400, {"error": "Invalid JSON"})

        sku = str(data.get("sku", "")).strip()
        name = str(data.get("name", "")).strip()
        category = str(data.get("category", "")).strip() or "Home Decor & Vases"
        if not sku or not name:
            return self._send_json(400, {"error": "SKU and Product Name are required."})

        products = load_products()
        if any(p["sku"].lower() == sku.lower() for p in products):
            return self._send_json(409, {"error": f"SKU '{sku}' already exists."})

        image_path = str(data.get("image_url", "")).strip()
        if data.get("image_data"):
            image_path = save_base64_image(data["image_data"], data.get("image_name", sku))
        if not image_path:
            image_path = "/static/images/logo/xtuti-logo-square.png"

        stock = max(0, int(data.get("stock", 25) or 0))
        price = max(0, int(float(data.get("price", 0) or 0)))

        new_product = {
            "sku": sku,
            "name": name,
            "featured": bool(data.get("featured", False)),
            "short_description": str(data.get("short_description", "")).strip() or name,
            "description": str(data.get("description", "")).strip() or name,
            "in_stock": stock > 0,
            "stock": stock,
            "price": price,
            "category": category,
            "image": image_path,
        }
        if "show_variants" in data:
            new_product["show_variants"] = bool(data["show_variants"])
        if isinstance(data.get("variants"), list):
            clean_vars = [
                {"label": str(v.get("label", "")).strip(), "price": max(0, int(float(v.get("price", 0) or 0)))}
                for v in data["variants"]
                if isinstance(v, dict) and str(v.get("label", "")).strip()
            ]
            if clean_vars:
                new_product["variants"] = clean_vars
                if new_product.get("show_variants", True):
                    new_product["price"] = clean_vars[0]["price"]
        products.insert(0, new_product)
        save_products(products)
        return self._send_json(201, new_product)

    def _handle_bulk_csv(self):
        try:
            data = self._read_json()
        except (ValueError, json.JSONDecodeError):
            return self._send_json(400, {"error": "Invalid JSON"})

        csv_text = str(data.get("csv_text", "")).strip()
        if not csv_text:
            return self._send_json(400, {"error": "CSV content is empty."})

        existing_images = os.listdir(PRODUCTS_IMG_DIR) if os.path.isdir(PRODUCTS_IMG_DIR) else []
        products = load_products()
        by_sku = {p["sku"].lower(): p for p in products}

        added = 0
        updated = 0
        reader = csv.DictReader(io.StringIO(csv_text))
        for row in reader:
            sku = (row.get("SKU") or row.get("sku") or "").strip()
            name = (row.get("Name") or row.get("name") or "").strip()
            if not sku or not name:
                continue

            raw_price = row.get("Regular price") or row.get("price") or "0"
            raw_stock = row.get("Stock") or row.get("stock") or "25"
            price = max(0, int(float(raw_price or 0)))
            stock = max(0, int(float(raw_stock or 0)))
            category = (row.get("Categories") or row.get("category") or "Home Decor & Vases").strip()
            short_desc = (row.get("Short description") or row.get("short_description") or name).strip()
            desc = (row.get("Description") or row.get("description") or short_desc).strip()
            featured = str(row.get("Is featured?") or row.get("featured") or "0").strip() in ("1", "true", "True")

            slug = slugify(name)
            sku_slug = slugify(sku)
            img = "/static/images/logo/xtuti-logo-square.png"
            for ext in (".jpg", ".jpeg", ".png", ".webp"):
                if f"{sku_slug}{ext}" in existing_images:
                    img = f"/static/images/products/{sku_slug}{ext}"
                    break
                if f"{slug}{ext}" in existing_images:
                    img = f"/static/images/products/{slug}{ext}"
                    break

            if sku.lower() in by_sku:
                target = by_sku[sku.lower()]
                target.update({
                    "name": name,
                    "featured": featured,
                    "short_description": short_desc,
                    "description": desc,
                    "in_stock": stock > 0,
                    "stock": stock,
                    "price": price,
                    "category": category,
                })
                updated += 1
            else:
                item = {
                    "sku": sku,
                    "name": name,
                    "featured": featured,
                    "short_description": short_desc,
                    "description": desc,
                    "in_stock": stock > 0,
                    "stock": stock,
                    "price": price,
                    "category": category,
                    "image": img,
                }
                products.append(item)
                by_sku[sku.lower()] = item
                added += 1

        save_products(products)
        # Sync any new categories from CSV into categories.json
        cats = load_categories()
        seen_cats = {c.lower() for c in cats}
        cats_changed = False
        for p in products:
            c = str(p.get("category", "")).strip()
            if c and c.lower() not in seen_cats:
                cats.append(c)
                seen_cats.add(c.lower())
                cats_changed = True
        if cats_changed:
            save_categories(cats)
        return self._send_json(200, {"added": added, "updated": updated, "total": len(products)})

    def _handle_bulk_images(self):
        try:
            data = self._read_json()
        except (ValueError, json.JSONDecodeError):
            return self._send_json(400, {"error": "Invalid JSON"})

        images = data.get("images") or []
        if not images:
            return self._send_json(400, {"error": "No images provided."})

        os.makedirs(UPLOADED_IMG_DIR, exist_ok=True)
        products = load_products()
        by_sku = {slugify(p["sku"]): p for p in products}
        by_name = {slugify(p["name"]): p for p in products}

        uploaded = 0
        linked = 0
        for item in images:
            raw_name = str(item.get("name", "")).strip()
            data_url = str(item.get("data", "")).strip()
            if not raw_name or not data_url:
                continue

            base, ext = os.path.splitext(raw_name)
            ext = ext.lower() if ext.lower() in {".jpg", ".jpeg", ".png", ".webp", ".gif"} else ".jpg"
            clean_base = slugify(base) or f"img-{uuid.uuid4().hex[:6]}"
            filename = f"{clean_base}{ext}"

            b64_data = data_url.split(",", 1)[1] if "," in data_url else data_url
            out_path = os.path.join(UPLOADED_IMG_DIR, filename)
            with open(out_path, "wb") as f:
                f.write(base64.b64decode(b64_data))
            uploaded += 1

            img_url = f"/media/{filename}"
            target = by_sku.get(clean_base) or by_name.get(clean_base)
            if target:
                target["image"] = img_url
                linked += 1

        if linked:
            save_products(products)
        return self._send_json(200, {"uploaded": uploaded, "linked": linked})

    def _handle_create_order(self):
        try:
            data = self._read_json()
        except (ValueError, json.JSONDecodeError):
            return self._send_json(400, {"error": "Invalid JSON payload"})

        customer = data.get("customer") or {}
        items = data.get("items") or []
        shipping_method = str(data.get("shipping_method", "")).strip()
        if not shipping_method:
            return self._send_json(400, {"error": "Shipping method is required."})

        is_pickup = "pickup from store" in shipping_method.lower()
        if not str(customer.get("name", "")).strip() or not str(customer.get("phone", "")).strip() or (not is_pickup and not str(customer.get("address", "")).strip()) or not items:
            return self._send_json(
                400, {"error": "Name, phone number, delivery address, and at least one item are required."}
            )

        products_by_sku = {p["sku"]: p for p in load_products()}
        verified_items = []
        total = 0
        for item in items:
            sku = item.get("sku")
            qty = max(1, int(item.get("qty", 1)))
            variant_label = str(item.get("variant", "")).strip()
            product = products_by_sku.get(sku)
            if not product:
                continue
            unit_price = product["price"]
            item_name = product["name"]
            if variant_label and isinstance(product.get("variants"), list):
                matched_var = next(
                    (v for v in product["variants"] if str(v.get("label", "")).strip().lower() == variant_label.lower()),
                    None,
                )
                if matched_var:
                    unit_price = int(matched_var["price"])
                    variant_label = matched_var["label"]
                    item_name = f"{product['name']} ({variant_label})"
            line_total = unit_price * qty
            total += line_total
            verified_items.append({
                "sku": sku,
                "name": item_name,
                "variant": variant_label,
                "price": unit_price,
                "qty": qty,
                "line_total": line_total,
            })

        if not verified_items:
            return self._send_json(400, {"error": "No valid products in order."})

        subtotal = total
        coupon_code = str(data.get("coupon_code", "")).strip().upper()
        discount = 0
        if coupon_code:
            _, discount, cerr = evaluate_coupon(coupon_code, subtotal)
            if cerr:
                return self._send_json(400, {"error": cerr})
            total = max(0, subtotal - discount)

        sku_part = "_".join(i["sku"] for i in verified_items[:3])
        if len(verified_items) > 3:
            sku_part += f"_{len(verified_items) - 3}MORE"
        ist = timezone(timedelta(hours=5, minutes=30))
        stamp = datetime.now(ist).strftime("%Y%m%d-%H%M%S")
        order_id = f"{sku_part}-{stamp}-{uuid.uuid4().hex[:4].upper()}"
        payment_method = str(data.get("payment_method", "UPI")).strip() or "UPI"
        if payment_method.upper() == "COD" and not load_settings().get("cod_enabled", False):
            return self._send_json(400, {"error": "Cash on Delivery is currently disabled."})
        order_record = {
            "order_id": order_id,
            "created_at": datetime.now(ist).isoformat(),
            "status": "Pending",
            "payment_method": payment_method,
            "shipping_method": shipping_method,
            "customer": {
                "name": str(customer.get("name", "")).strip(),
                "phone": str(customer.get("phone", "")).strip(),
                "email": str(customer.get("email", "")).strip(),
                "address": str(customer.get("address", "")).strip(),
                "notes": str(customer.get("notes", "")).strip(),
            },
            "items": verified_items,
            "subtotal": subtotal,
            "coupon_code": coupon_code,
            "discount": discount,
            "total": total,
        }
        save_order(order_record)
        send_order_email_async(order_record)
        return self._send_json(
            201,
            {
                "order_id": order_id,
                "subtotal": subtotal,
                "coupon_code": coupon_code,
                "discount": discount,
                "total": total,
                "payment_method": payment_method,
                "shipping_method": shipping_method,
                "status": "received",
            },
        )


def main():
    threading.Thread(target=_ig_auto_sync_loop, daemon=True).start()
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), StoreHandler)
    print(f"Xtuti store running on http://0.0.0.0:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
