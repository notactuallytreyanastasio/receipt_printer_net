import json
import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from flask import Flask, Response, abort, jsonify, request

from . import printout as paper


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def contact(config, path, method="GET", data=None):
    url, key, _ = config
    parsed = urlsplit(url)
    if (
        not parsed.hostname
        or parsed.username
        or parsed.query
        or parsed.fragment
        or not (
            parsed.scheme == "https"
            or (parsed.scheme == "http" and parsed.hostname == "127.0.0.1")
        )
    ):
        raise ValueError("Enter an HTTPS mailbox URL.")
    if path != "/join" and (
        len(key) < 32
        or not key.isascii()
        or not all(c.isalnum() or c in "-_=" for c in key)
    ):
        raise ValueError("Check the mailbox key.")
    req = Request(
        url + path,
        data=data,
        method=method,
        headers={
            "User-Agent": "Paperpal/1.0",
            **({"Authorization": "Bearer " + key} if path != "/join" else {}),
            "Content-Type": "image/png",
        },
    )
    try:
        with build_opener(NoRedirect).open(req, timeout=8) as resp:
            return resp.read(256001), resp.headers.get("X-Receipt")
    except HTTPError as e:
        if path == "/join" and e.code in (400, 403):
            raise ValueError("Check the six words or ask for a fresh code.") from e
        raise ValueError(
            {
                401: "Mailbox disconnected. Check Settings.",
                409: "Setup queue full (12 receipts).",
                429: "Mailbox busy. Try again later.",
            }.get(e.code, "Mailbox error. Check the relay URL.")
        ) from e
    except (URLError, OSError) as e:
        raise ValueError("Cannot reach the mailbox. Check your connection.") from e


def create(folder, port=8765, *, sender_only=False, label=""):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024
    folder = Path(folder)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    dbfile = folder / "paperpal.sqlite"
    guard = threading.Lock()
    wake = threading.Event()
    state = {"error": ""}

    def sql(query, args=()):
        with closing(sqlite3.connect(dbfile)) as db, db:
            return db.execute(query, args).fetchall()

    sql("CREATE TABLE IF NOT EXISTS config(url TEXT,key TEXT,auto INTEGER)")
    sql("""CREATE TABLE IF NOT EXISTS inbox(
        id INTEGER PRIMARY KEY, source TEXT UNIQUE, received REAL, body BLOB,status TEXT)""")

    def config():
        return (sql("SELECT * FROM config") or [("", "", 0)])[0]

    @app.before_request
    def protect():
        if request.host != f"127.0.0.1:{port}":
            abort(403)
        if request.method != "GET" and request.headers.get("X-Paperpal") != "1":
            abort(403)

    @app.after_request
    def headers(response):
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Frame-Options": "DENY",
                "Content-Security-Policy": "default-src 'self'; img-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'",
            }
        )
        return response

    @app.errorhandler(413)
    def too_big(e):
        return jsonify(error="Choose an image smaller than 12 MB."), 413

    @app.errorhandler(ValueError)
    def invalid(e):
        return jsonify(error=str(e)), 400

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/status")
    def status():
        try:
            if sender_only:
                raise ValueError("Sender only")
            with paper.LOCK:
                paper.device()
            connected = True
        except Exception:
            connected = False
        url, _, auto = config()
        return jsonify(
            usb=connected,
            senderOnly=sender_only,
            label=label,
            url=url,
            auto=bool(auto),
            error=state["error"],
            inbox=sql("SELECT id,received,status FROM inbox ORDER BY id DESC LIMIT 50"),
        )

    @app.get("/owner")
    def owner():
        info, _ = contact(config(), "/check")
        details = json.loads(info)
        return jsonify(owner=details.get("owner", False), peer=details.get("peer", ""))

    @app.get("/held-list")
    def held():
        data, _ = contact(config(), "/held")
        return jsonify(ids=json.loads(data)["ids"])

    @app.route("/held/<int:number>", methods=["GET", "POST"])
    def held_item(number):
        method = "DELETE" if request.method == "POST" else "GET"
        data, _ = contact(config(), f"/held/{number}", method)
        if method == "DELETE":
            return jsonify(ok=True)
        return Response(paper.png(paper.decode(data)), mimetype="image/png")

    @app.post("/invite")
    def invite():
        data, _ = contact(config(), "/invite", "POST")
        return jsonify(words=json.loads(data)["words"])

    @app.post("/revoke")
    def revoke():
        contact(config(), "/invite", "DELETE")
        return jsonify(ok=True)

    @app.post("/settings")
    def settings():
        url = request.form["url"].strip().rstrip("/")
        old, secret, _ = config()
        key = request.form["key"].strip() or (secret if url == old else "")
        words = request.form.get("words", "").strip()
        released = 0
        if words:
            if old:
                raise ValueError("Disconnect before joining a new printer.")
            if len(words.replace("-", " ").split()) != 6:
                raise ValueError("Enter all six words in order.")
            url = url or "https://bobbby.online/paperpal"
            data, _ = contact((url, "", False), "/join", "POST", words.encode())
            result = json.loads(data)
            key = result["token"]
            released = result.get("released", 0)
        new = (url, key, int("auto" in request.form))
        if url and not words:
            data, _ = contact(new, "/check")
            if json.loads(data).get("paperpal") != 1:
                raise ValueError("Check your relay URL.")
        with guard, closing(sqlite3.connect(dbfile)) as db, db:
            db.execute("DELETE FROM config")
            if url:
                db.execute("INSERT INTO config VALUES(?,?,?)", new)
            state["error"] = ""
        wake.set()
        return jsonify(ok=True, released=released)

    @app.post("/preview")
    def preview():
        f = request.form
        photo = request.files.get("image") or None
        if f.get("sample") == "yes":
            photo = Path(app.static_folder) / "moon.png"
        try:
            page = paper.render(
                f.get("text", ""),
                photo,
                int(f.get("size", "30")),
                f.get("align", "center"),
                f.get("mode") != "ink",
            )
        except (OSError, paper.Image.DecompressionBombError, SyntaxError):
            raise ValueError("Use a valid PNG, JPEG or WebP image.")
        return Response(paper.png(page), mimetype="image/png")

    def write(page):
        if sender_only:
            raise ValueError("Printing is disabled in this sender window.")
        try:
            paper.print_image(page)
        except Exception as e:
            raise ValueError(
                "USB print failed. Check power, connection, permissions and paper before retrying."
            ) from e

    @app.post("/<any(print,send,held):action>")
    def submit(action):
        try:
            page = paper.decode(request.get_data())
        except Exception:
            raise ValueError("Invalid preview. Edit your receipt and try again.")
        if action == "print":
            write(page)
        else:
            contact(
                config(),
                "/held" if action == "held" else "/mail",
                "POST",
                paper.png(page),
            )
        return jsonify(ok=True)

    @app.get("/inbox/<int:number>")
    def read(number):
        rows = sql("SELECT body FROM inbox WHERE id=?", (number,))
        if not rows:
            abort(404)
        return Response(rows[0][0], mimetype="image/png")

    def print_mail(number):
        rows = sql("SELECT body FROM inbox WHERE id=?", (number,))
        if not rows:
            abort(404)
        sql("UPDATE inbox SET status='Check printer' WHERE id=?", (number,))
        write(paper.decode(rows[0][0]))
        sql("UPDATE inbox SET status='Sent to USB' WHERE id=?", (number,))

    @app.post("/inbox/<int:number>")
    def reprint(number):
        with guard:
            print_mail(number)
        return jsonify(ok=True)

    def receive_one():
        import hashlib

        current = config()
        url, key, auto = current
        if not url:
            return
        data, number = contact(current, "/mail")
        if data:
            body = paper.png(paper.decode(data))
            source = (
                hashlib.sha256((url + key).encode()).hexdigest()
                + ":"
                + str(int(number))
            )
            with guard:
                if current != config():
                    return
                rows = sql(
                    """INSERT OR IGNORE INTO inbox(source,received,body,status)
                            VALUES(?,?,?,'New') RETURNING id""",
                    (source, time.time(), body),
                )
                if rows and auto and not sender_only:
                    print_mail(rows[0][0])
            contact(current, "/mail/" + str(int(number)), "DELETE")
        state["error"] = ""
        return bool(data)

    def poll():
        # Drain bursts without an eight-second pause between receipts.
        for _ in range(12):
            if not receive_one():
                break

    def listener():
        while True:
            try:
                poll()
            except Exception as e:
                state["error"] = (
                    str(e)
                    if isinstance(e, ValueError)
                    else "Mailbox unavailable. Retrying soon."
                )
            wake.wait(8)
            wake.clear()

    app.poll = poll
    app.listener = listener
    return app
