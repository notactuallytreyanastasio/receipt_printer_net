# Paperpal · receipt_printer_net

Turn an Epson TM-T88V into a tiny mailbox. Type a note, add a picture and see the black-and-white preview before printing. Send the same postcard to a second printer over the internet. The two computers can be online at different times.

![Sample mountain postcard drawn by the included Python example](paperpal/static/moon.png)

[First print](#first-print-on-ubuntu) · [Pair by phone](#pair-by-phone) · [Startup options](#startup-options) · [Python examples](#make-your-own-receipt) · [Agent guide](#agent-guide)

## First print on Ubuntu

You need Ubuntu Desktop 22.04 or newer, a USB cable, power and a roll of thermal paper. The supported USB ID is `04b8:0202`. You can try the preview with no printer attached.

1. Place the project somewhere you plan to keep it. If you downloaded the ZIP, unzip it and open a terminal in the extracted folder. Otherwise run these two commands with Git installed.

   ```bash
   git clone https://github.com/notactuallytreyanastasio/receipt_printer_net.git
   cd receipt_printer_net
   ```

2. Run the installer as your ordinary desktop user.

   ```bash
   bash setup.sh
   ```

   It asks for sudo to install Ubuntu packages and an Epson USB rule. It also creates a Python environment, an Applications shortcut and a local background service. Choose **Only when opened** or opt into **Start at boot**.
3. Reconnect the USB cable once setup finishes. Paperpal opens in your browser. If you closed it, open **Paperpal** from Applications.
4. When you see **TM-T88V connected**, click **Print here**. The first postcard should show a message above the mountains, then the printer should cut the paper.

Click the mountain thumbnail to choose your own PNG, JPEG or WebP. Click × for text alone. Try **Dithered** for a photo or **Solid ink** for a drawing. The download button saves a PNG without using paper. Local printing works offline.

## Pair by phone

**Got six words?** Open **Settings**, type them in order and click **Pair printers**. Uppercase, lowercase, spaces and hyphens work. Leave Advanced setup closed when using the default relay. Your send button will show the other person's name if configured.

**Giving someone a code?** On the owner computer, open **Settings → Create pairing code**. Read the six words privately. Each code works once for 15 minutes. Generating another cancels the unused code. Pairing a new guest replaces the previous guest's access. **Revoke paired access** cancels both a pending code and an active guest credential.

**Starting a new pair?** The default relay at `https://bobbby.online/paperpal` is invitation-only. You can [host your own relay](RELAY.md) for two computers. Use Advanced setup for a custom relay URL.

Send a short note. The other computer checks the relay about every eight seconds while running. A note waits on the relay for up to seven days. After download it's in the local **Inbox**. Select a note to preview or print it. Sending confirms mailbox delivery. **Sent to USB** means the print data transferred. Check the paper before retrying.

## Startup options

| Choice | What happens |
| --- | --- |
| **Only when opened** (default) | Launch Paperpal from Applications. Closing the tab leaves the listener running for this login session. |
| **Start at boot** | A system service runs as your user before sign-in. The project folder and home directory must be available at boot. |
| **Print incoming receipts automatically** | Separate checkbox in Settings, off by default. With this on, each new note goes to the connected printer. Failed attempts stay in Inbox for manual printing. |

To change your startup choice later, open a terminal in the project folder and run `./startup.sh on` or `./startup.sh off`. Reconnect the cable after enabling. To stop the on-demand listener for this session run `systemctl --user stop paperpal.service`. Rerun setup if you move the folder.

The app listens on [127.0.0.1:8765](http://127.0.0.1:8765/) and trusts users on that computer. Use boot mode only on a trusted machine. Keep the local interface off the public internet. Pairing is saved on the computer. Nothing needs to be entered on the printer itself.

### macOS

Install Homebrew and Python 3.12. Run `PYTHON=python3.12 bash setup.sh` once, then `./run.sh` for later sessions. Leave the Terminal window open to receive messages. Control-C stops the app. Boot setup is specific to Ubuntu.

## Make your own receipt

After setup, run `source .venv/bin/activate` and start `python` from the project folder.

```python
from paperpal import Printer

printer = Printer()
printer.preview("Postcard #1", image="paperpal/static/moon.png").save("practice.png")
```

Open practice.png. When you're ready to use paper, try `printer.text("Hello from Python!", size=42)`. Each call to `print`, `image` or `text` prints and cuts one receipt. Text sizes are 24, 30 and 42. Try `align="left"` or `dither=False`.

| Example command | Effect |
| --- | --- |
| `python -m examples.landscape` | Draws a PNG in the current folder. Edit the coordinates to move the sun. |
| `python -m examples.hello` | Prints one picture postcard |
| `python -m examples.fortune` | Prints one random prediction |
| `python -m examples.send` | Sends a real note through the running paired app |

## Troubleshooting

- **USB offline** — Check power, paper and USB. On Ubuntu, `lsusb` should show `04b8:0202`. Connect just one matching printer and close other printer utilities. Don't run the app as root.
- **No mail** — Check Settings on each computer. If a code expired or had eight incorrect attempts, request a new one. Check Inbox before resending.
- **App unavailable** — Open Paperpal from Applications. For on-demand logs use `journalctl --user -u paperpal.service -n 30`. For boot mode use `journalctl -u "paperpal-$(id -u).service" -n 30`.
- **Cut-off image** — The default width is 512 dots. The available widths are 360, 384, 420, 512 and 576. Check the printer's paper configuration before changing it.
- **Privacy** — Keys and downloaded notes live in `~/.paperpal/paperpal.sqlite` on Linux. New Mac installs use `~/Library/Application Support/Paperpal/`. Disconnecting forgets the pairing and keeps existing notes. The inbox displays the most recent 50. The relay operator can read queued images.

## Agent guide

Run commands from the repository root. Python 3.10+ and a working venv module are required. For a clean development check, use a separate environment. This path does not install desktop services, contact a production mailbox or print.

```bash
python3 -m venv .venv-test
.venv-test/bin/python -m pip install -r requirements.txt
.venv-test/bin/python -m unittest discover -s tests -v
for file in setup.sh startup.sh open.sh run.sh; do bash -n "$file" || exit 1; done
```

Expect an exit status of zero and `OK`. Tests start temporary loopback relays, use synthetic keys and mock hardware writes. For an isolated GUI check, run the following and open [the test window](http://127.0.0.1:8875/). Expect a mountain preview and a pairing button. Stop with Control-C.

```bash
PAPERPAL_HOME="$(mktemp -d)" PAPERPAL_PORT=8875 PAPERPAL_HEADLESS=1 PAPERPAL_SENDER_ONLY=1 .venv-test/bin/python -m paperpal
```

| Path | Responsibility |
| --- | --- |
| `paperpal/printout.py` | Pillow rendering, USB discovery and ESC/POS commands |
| `paperpal/app.py` | Local HTTP API, private config, SQLite inbox and polling |
| `paperpal/static/` | HTML, CSS and plain JavaScript. No build step |
| `paperpal/relay.py` | Optional two-mailbox HTTPS backend behind a reverse proxy |
| `setup.sh`, `startup.sh`, `open.sh` | Ubuntu install, startup selection and desktop launch |
| `tests/` | Rendering, authentication, pairing, delivery and retry tests |

The desktop process reads `PAPERPAL_HOME` (state directory), `PAPERPAL_PORT` (8765), `PAPERPAL_WIDTH` (512), `PAPERPAL_LABEL` (optional display label), `PAPERPAL_HEADLESS=1` (skip browser launch) and `PAPERPAL_SENDER_ONLY=1` (disable USB writes from the web app). Keep real keys, pairing words, databases, private images and machine-specific settings out of commits, screenshots and logs.
