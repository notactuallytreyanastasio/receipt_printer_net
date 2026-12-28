import io
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from werkzeug.serving import make_server

from paperpal import relay
from paperpal.app import contact, create
from paperpal.printout import commands, decode, png, render

BASE = "http://127.0.0.1:8765"
KEYS = ["A" * 43, "B" * 43]


def post(client, path, data):
    return client.post(path, base_url=BASE, headers={"X-Paperpal": "1"}, data=data)


class Printing(unittest.TestCase):
    def test_black_bits_and_cut(self):
        page = Image.new("1", (9, 132), 1)
        page.putpixel((0, 0), 0)
        page.putpixel((8, 0), 0)
        init, first, last, cut = list(commands(page))
        self.assertEqual(first[8:12], b"\x80\x80\x00\x00")
        self.assertEqual(last[6:8], b"\x04\x00")
        self.assertTrue(cut.endswith(b"\x1dVB\x00"))

    def test_rendering(self):
        with self.assertRaises(ValueError):
            render("")
        with self.assertRaises(ValueError):
            render("hello\n" * 100)
        page = render("Hello there", "paperpal/static/moon.png")
        self.assertEqual(decode(png(page)).tobytes(), page.tobytes())
        self.assertGreater(render("x" * 70).height, render("x").height)

    def test_browser_line_endings(self):
        text = "PRINTER TEST\nEpson TM-T88V\n0123456789"
        self.assertEqual(png(render(text.replace("\n", "\r\n"))), png(render(text)))

    def test_access(self):
        with tempfile.TemporaryDirectory() as folder:
            c = create(folder).test_client()
            self.assertEqual(c.get("/", base_url="http://evil.test").status_code, 403)
            self.assertEqual(c.post("/print", base_url=BASE).status_code, 403)
            self.assertEqual(post(c, "/print", b"raw").status_code, 400)
            self.assertEqual(
                post(
                    c,
                    "/preview",
                    {"text": "ok", "image": (io.BytesIO(b"oops"), "bad.jpg")},
                ).status_code,
                400,
            )
            self.assertEqual(
                post(
                    c, "/preview", {"text": "ok", "image": (io.BytesIO(b""), "")}
                ).status_code,
                200,
            )


class Pair(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.service = relay.create(root / "relay.sqlite", KEYS)
        server = make_server("127.0.0.1", 0, self.service)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{server.server_port}"
        self.a = create(root / "a")
        self.b = create(root / "b")
        self.clients = [self.a.test_client(), self.b.test_client()]
        for client, key in zip(self.clients, KEYS):
            self.assertEqual(
                post(client, "/settings", dict(url=self.url, key=key)).status_code, 200
            )

    def test_round_trip(self):
        for i, receiver in enumerate([self.b, self.a]):
            c = self.clients[i]
            preview = post(c, "/preview", {"text": "Hello", "sample": "yes"}).data
            self.assertEqual(post(c, "/send", preview).status_code, 200)
            self.assertEqual(contact((self.url, KEYS[i], 0), "/mail")[0], b"")
            receiver.poll()
            receiver.poll()
            inbox = self.clients[1 - i]
            self.assertEqual(inbox.get("/inbox/1", base_url=BASE).data, preview)
            self.assertEqual(inbox.get("/inbox/2", base_url=BASE).status_code, 404)

    def test_failed_ack_does_not_reprint(self):
        post(self.clients[1], "/settings", dict(url=self.url, key="", auto="on"))
        post(self.clients[0], "/send", png(render("One copy")))

        def fail_ack(config, path, *args):
            if args and args[0] == "DELETE":
                raise ValueError("offline")
            return contact(config, path, *args)

        with patch("paperpal.printout.print_image") as output:
            with patch("paperpal.app.contact", side_effect=fail_ack):
                with self.assertRaises(ValueError):
                    self.b.poll()
            self.b.poll()
            output.assert_called_once()

    def test_offline_printer(self):
        post(self.clients[1], "/settings", dict(url=self.url, key="", auto="on"))
        post(self.clients[0], "/send", png(render("Keep me")))
        with patch("paperpal.printout.print_image", side_effect=IOError):
            with self.assertRaises(ValueError):
                self.b.poll()
        self.b.poll()
        with patch("paperpal.printout.print_image") as output:
            self.assertEqual(post(self.clients[1], "/inbox/1", {}).status_code, 200)
            output.assert_called_once()

    def test_auth_and_limits(self):
        c = self.service.test_client()
        self.assertEqual(c.get("/mail").status_code, 401)
        headers = {"Authorization": "Bearer " + KEYS[0]}
        self.assertEqual(c.post("/mail", data=b"bad", headers=headers).status_code, 400)
        for i in range(7):
            result = c.post("/mail", data=png(render("hi")), headers=headers)
            self.assertEqual(result.status_code, 201 if i < 6 else 429)

    def test_spoken_pairing_and_revoke(self):
        owner, guest = self.clients
        post(guest, "/settings", dict(url="", key=""))
        words = post(owner, "/invite", {}).json["words"]
        self.assertEqual(len(words.split()), 6)
        form = dict(url=self.url, key="", words=words.upper().replace(" ", "-"))
        self.assertEqual(post(guest, "/settings", form).status_code, 200)
        self.assertEqual(post(guest, "/invite", {}).status_code, 400)
        self.assertEqual(post(guest, "/send", png(render("Hello"))).status_code, 200)
        with self.assertRaises(ValueError):
            contact((self.url, "", 0), "/join", "POST", words.encode())
        self.assertEqual(post(owner, "/revoke", {}).status_code, 200)
        self.assertEqual(post(guest, "/send", png(render("Hello"))).status_code, 400)

    def test_sender_mode_and_labels(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch("paperpal.printout.print_image") as output,
        ):
            c = create(folder, sender_only=True).test_client()
            self.assertEqual(
                post(c, "/print", png(render("Preview only"))).status_code, 400
            )
            self.assertTrue(c.get("/status", base_url=BASE).json["senderOnly"])
            output.assert_not_called()
        with patch.dict(
            "os.environ", {"PAPERPAL_NAME_A": "North", "PAPERPAL_NAME_B": "South"}
        ):
            for client, name in zip(self.clients, ["South", "North"]):
                self.assertEqual(client.get("/owner", base_url=BASE).json["peer"], name)

    def test_hold_until_next_pairing(self):
        owner, old = self.clients
        notes = [png(render(f"Page {i}")) for i in range(3)]
        for note in notes:
            self.assertEqual(post(owner, "/held", note).status_code, 200)
        self.assertEqual(owner.get("/held-list", base_url=BASE).json["ids"], [1, 2, 3])
        self.assertEqual(owner.get("/held/2", base_url=BASE).data, notes[1])
        self.b.poll()
        self.assertEqual(old.get("/inbox/1", base_url=BASE).status_code, 404)
        words = post(owner, "/invite", {}).json["words"]
        with tempfile.TemporaryDirectory() as folder:
            new = create(folder)
            c = new.test_client()
            result = post(
                c, "/settings", dict(url=self.url, key="", words=words, auto="on")
            )
            self.assertEqual(result.json["released"], 3)
            with patch("paperpal.printout.print_image") as output:
                new.poll()
                self.assertEqual(
                    [png(call.args[0]) for call in output.call_args_list], notes
                )
                new.poll()
                self.assertEqual(output.call_count, 3)
            self.assertEqual(owner.get("/held-list", base_url=BASE).json["ids"], [])
