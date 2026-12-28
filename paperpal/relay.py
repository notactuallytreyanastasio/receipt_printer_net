"""Two private mailboxes. Only decoded monochrome receipts go into the queue."""

import hmac
import io
import os
import secrets
import sqlite3
import time

from flask import Flask, Response, abort, g, jsonify, request
from PIL import Image

MAX_HEIGHT = 2400

# Short, concrete words for reading over the phone. Sample independently.
WORDS = """
apple apron arrow atlas autumn avocado
bamboo banana basket beach beetle bell berry bird blanket boat bottle bread bridge bubble button
cabin cactus camera candle carrot castle cherry chicken circle cloud coffee compass cookie coral cotton cricket crown
dance desert dinosaur dolphin dragon drum duck
eagle elbow engine
feather fish flower forest fox frog frozen
garden ginger giraffe globe gold grape guitar
hammer happy hat honey horse house
island jacket jelly jungle kite kiwi kitten
ladder lake lamp lemon letter lion lizard lobster lunch
magic mango maple marble meadow melon monkey moon mountain mouse muffin
ocean olive onion orange otter
panda paper peach pencil pepper piano pickle pillow pizza planet pocket pumpkin puppy
rabbit rainbow river robot rocket rose
salad sandwich silver snow soccer spider spoon star stone sugar summer sunset
table tiger tomato turtle
umbrella violin wagon whale window winter zebra
""".split()
assert len(set(WORDS)) >= 128


def png(page):
    data = io.BytesIO()
    page.save(data, "PNG")
    return data.getvalue()


def decode(data):
    with Image.open(io.BytesIO(data), formats=["PNG"]) as page:
        if page.mode != "1" or page.width > 576 or page.height > MAX_HEIGHT:
            raise ValueError("Invalid receipt")
        page.load()
        page.info.clear()
        return page.copy()


def create(database, keys):
    if len(set(keys)) != 2 or len(keys) != 2 or min(map(len, keys)) < 32:
        raise ValueError("Set two different long Paperpal keys.")
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 256000
    with sqlite3.connect(database) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS mail(
            id INTEGER PRIMARY KEY AUTOINCREMENT, recipient INTEGER,
            created INTEGER, body BLOB)""")

        db.execute("""CREATE TABLE IF NOT EXISTS held(
            id INTEGER PRIMARY KEY AUTOINCREMENT, body BLOB NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS pairing(
            id INTEGER PRIMARY KEY CHECK(id=1), phrase BLOB, expires INTEGER,
            attempts INTEGER, guest BLOB)""")
        db.execute("INSERT OR IGNORE INTO pairing(id) VALUES(1)")

    def digest(value):
        return hmac.digest(keys[1].encode(), value.encode(), "sha256")

    @app.before_request
    def authenticate():
        if request.endpoint in ("health", "join"):
            return
        header = request.headers.get("Authorization", "").encode()
        for i, key in enumerate(keys):
            if secrets.compare_digest(header, ("Bearer " + key).encode()):
                g.me = i
                g.db = sqlite3.connect(database)
                return
        if header.startswith(b"Bearer ") and len(header) == 50:
            g.db = sqlite3.connect(database)
            # Keep guest authorization and mailbox reads in one snapshot.
            # A replaced client cannot race the release of the setup queue.
            if request.endpoint in ("receive", "acknowledge"):
                g.db.execute("BEGIN" if request.method == "GET" else "BEGIN IMMEDIATE")
            guest = g.db.execute("SELECT guest FROM pairing").fetchone()[0]
            if guest and secrets.compare_digest(
                guest, digest(header[7:].decode("latin1"))
            ):
                g.me = 1
                return
        abort(401)

    @app.teardown_request
    def close(exc):
        if "db" in g:
            g.db.close()

    @app.after_request
    def private(response):
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/healthz")
    def health():
        with sqlite3.connect(database, timeout=2) as db:
            db.execute("SELECT id FROM mail LIMIT 1")
        return jsonify(ok=True)

    @app.get("/check")
    def check():
        env_name = "PAPERPAL_NAME_B" if g.me == 0 else "PAPERPAL_NAME_A"
        return jsonify(paperpal=1, owner=g.me == 0, peer=os.getenv(env_name, "")[:36])

    @app.post("/invite")
    def invite():
        if g.me != 0:
            abort(403)
        phrase = " ".join(secrets.choice(WORDS) for _ in range(6))
        with g.db as db:
            db.execute(
                "UPDATE pairing SET phrase=?, expires=?, attempts=0",
                (digest(phrase), int(time.time()) + 900),
            )
        return jsonify(words=phrase)

    @app.delete("/invite")
    def revoke():
        if g.me != 0:
            abort(403)
        with g.db as db:
            db.execute("UPDATE pairing SET phrase=NULL, guest=NULL")
        return "", 204

    @app.post("/join")
    def join():
        if (request.content_length or 0) > 256:
            abort(400)
        words = request.get_data(as_text=True).lower().replace("-", " ").split()
        if len(words) != 6:
            abort(400)
        g.db = sqlite3.connect(database)
        with g.db as db:
            db.execute("BEGIN IMMEDIATE")
            phrase, expires, attempts = db.execute(
                "SELECT phrase, expires, attempts FROM pairing"
            ).fetchone()
            if not phrase or time.time() >= expires or attempts >= 8:
                abort(403)
            if secrets.compare_digest(phrase, digest(" ".join(words))):
                token = secrets.token_urlsafe(32)
                db.execute("UPDATE pairing SET phrase=NULL, guest=?", (digest(token),))
                # Start the delivery window at pairing, even after a long shipment.
                db.execute(
                    """INSERT INTO mail(recipient,created,body)
                              SELECT 1,?,body FROM held ORDER BY id""",
                    (int(time.time()),),
                )
                released = db.execute("SELECT changes()").fetchone()[0]
                db.execute("DELETE FROM held")
                return jsonify(token=token, released=released)
            db.execute("UPDATE pairing SET attempts=attempts+1")
        abort(403)

    @app.route("/held", methods=["GET", "POST"])
    def setup_queue():
        if g.me != 0:
            abort(403)
        if request.method in ("GET", "HEAD"):
            return jsonify(
                ids=[r[0] for r in g.db.execute("SELECT id FROM held ORDER BY id")]
            )
        try:
            body = png(decode(request.get_data()))
        except Exception:
            abort(400)
        with g.db as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM held").fetchone()[0] >= 12:
                abort(409)
            row = db.execute("INSERT INTO held(body) VALUES(?)", (body,))
        return jsonify(id=row.lastrowid), 201

    @app.route("/held/<int:number>", methods=["GET", "DELETE"])
    def held_item(number):
        if g.me != 0:
            abort(403)
        with g.db as db:
            if request.method == "DELETE":
                if not db.execute("DELETE FROM held WHERE id=?", (number,)).rowcount:
                    abort(404)
                return "", 204
            item = db.execute("SELECT body FROM held WHERE id=?", (number,)).fetchone()
            if not item:
                abort(404)
            return Response(item[0], mimetype="image/png")

    @app.post("/mail")
    def send():
        try:
            body = png(decode(request.get_data()))
        except Exception:
            abort(400)
        now = int(time.time())
        with g.db as db:
            db.execute("DELETE FROM mail WHERE created < ?", (now - 7 * 86400,))
            total, recent = db.execute(
                "SELECT count(body),sum(created>?) FROM mail WHERE recipient=?",
                (now - 60, 1 - g.me),
            ).fetchone()
            if total >= 100 or (recent or 0) >= 6:
                abort(429)
            db.execute(
                "INSERT INTO mail(recipient,created,body) VALUES(?,?,?)",
                (1 - g.me, now, body),
            )
        return "", 201

    @app.get("/mail")
    def receive():
        row = g.db.execute(
            """SELECT id,body FROM mail WHERE recipient=?
                           AND body IS NOT NULL AND created>? ORDER BY id LIMIT 1""",
            (g.me, int(time.time()) - 7 * 86400),
        ).fetchone()
        if not row:
            return "", 204
        return Response(
            row[1], mimetype="image/png", headers={"X-Receipt": str(row[0])}
        )

    @app.delete("/mail/<int:number>")
    def acknowledge(number):
        with g.db as db:
            db.execute(
                "UPDATE mail SET body=NULL WHERE recipient=? AND id=?", (g.me, number)
            )
        return "", 204

    return app


if __name__ == "__main__":
    from waitress import serve

    os.umask(0o077)
    serve(
        create(
            os.getenv("PAPERPAL_DB", "relay.sqlite"),
            [os.environ["PAPERPAL_A"], os.environ["PAPERPAL_B"]],
        ),
        host=os.getenv("PAPERPAL_BIND", "127.0.0.1"),
        port=8770,
        max_request_body_size=256000,
    )
