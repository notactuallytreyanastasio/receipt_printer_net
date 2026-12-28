# Paperpal

Paperpal prints text and images on an Epson TM-T88V over USB. It runs locally and opens in a browser. A private relay lets two computers exchange receipts without being online at the same time.

[Ubuntu setup guide](https://bobbby.online/paperpal/setup) · [Relay configuration](RELAY.md) · [Agent guide](#agent-guide)

## Ubuntu installation

Use Ubuntu Desktop 22.04 or later with Python 3.10 or later. The printer’s USB ID is `04b8:0202`. You can preview receipts without a printer.

1. Connect the printer to power and USB. Load thermal paper, close the cover and turn on the printer.
2. [Download and extract the ZIP](https://github.com/notactuallytreyanastasio/receipt_printer_net/archive/refs/heads/main.zip) or clone the repository. Keep the folder in a permanent location.
3. Open a terminal in the folder containing `setup.sh`. Run the installer as your regular user.

   ```bash
   bash setup.sh
   ```

4. Enter your Ubuntu password when prompted. The installer uses sudo to install packages and configure USB access. It also creates a Python virtual environment and an Applications shortcut.
5. Choose **Only when opened** or **Start at boot**. Reconnect the USB cable after installation.
6. In Paperpal, confirm that the status reads **TM-T88V connected**. Select **Load test receipt**, then **Print here**. Check the text, image and paper cut.

Reopen Paperpal from Applications. If you move the project folder, run setup again.

## Printing

In **Compose**, enter a message or select **Choose file** to attach a PNG, JPEG or WebP image. Use **Dithered** for photographs and **Black and white** for line drawings. Check the preview, then select **Print here** or **Save PNG**. Local printing works offline.

## Pairing

The default relay is invitation-only. To operate an independent pair, follow the [relay instructions](RELAY.md).

1. On the owner’s computer, select **Settings → Create pairing code**. Read the six words to the recipient privately.
2. On the receiving computer, open **Settings** and enter the words in order. Separate them with spaces or hyphens. Leave **Advanced setup** closed for the default relay.
3. Select **Pair printers**. Confirm the recipient’s name on the send button if the relay provides one.

Each code works once and expires after 15 minutes or eight incorrect attempts. Creating a new code cancels an unused code. Redeeming it replaces the previous guest’s access. **Revoke paired access** disconnects the guest and cancels any pending code.

The relay holds undelivered receipts for seven days. While running, Paperpal checks for messages about every eight seconds. Open **Inbox** to view or reprint a receipt. **Sent to USB** confirms data transfer. Check the paper before retrying.

## Queue receipts before setup

On the owner computer, select **Hold until next pairing** in Compose. Write a message or select an image, then choose **Add to queue**. Open **Setup queue** to review or remove receipts. Clear the checkbox to resume normal sending.

The relay holds up to 12 receipts until the next successful six-word pairing. Existing receivers cannot retrieve them. A code that expires unused leaves the queue intact. After pairing, Inbox opens and downloads the receipts in order. Select **Print incoming receipts automatically** before pairing if you want them to print as they arrive.

## Startup and automatic printing

| Setting | Behavior |
| --- | --- |
| Only when opened (default) | The listener starts when you open Paperpal. Closing the browser tab leaves it running for the login session. |
| Start at boot | A system service runs under your account before sign-in. The project and home directory must be available at boot. |
| Print incoming receipts automatically | A separate option in Settings, off by default. Failed prints remain in Inbox for manual printing. |

Run `./startup.sh on` or `./startup.sh off` from the installation folder to change boot behavior. Reconnect the USB cable after enabling it. To stop the on-demand listener for this session, run `systemctl --user stop paperpal.service`.

The [local interface](http://127.0.0.1:8765/) is accessible to other users of the computer. Enable boot mode only on a trusted system. Keep the interface off the public internet.

## macOS

With Homebrew and Python 3.12 installed, run `PYTHON=python3.12 bash setup.sh` once. Use `./run.sh` for subsequent sessions. Keep Terminal open to receive messages. Press Control-C to stop the app. Boot configuration is specific to Ubuntu.

## Make your own receipt

From the project folder run `source .venv/bin/activate`, then `python`. This example saves a preview without printing.

```python
from paperpal import Printer

printer = Printer()
printer.preview("Print test", image="paperpal/static/moon.png").save("practice.png")
```

To print, run `printer.text("Print test", size=42)`. Each call to `print`, `image` or `text` prints and cuts one receipt. Text sizes are 24, 30 and 42 pixels. Use `align="left"` for left alignment or `dither=False` for a fixed black-and-white threshold.

| Command | Result |
| --- | --- |
| `python -m examples.landscape` | Saves a PNG in the current directory |
| `python -m examples.hello` | Prints a sample image and text |
| `python -m examples.fortune` | Prints a random message |
| `python -m examples.send` | Sends a receipt through the running paired app |

## Troubleshooting

- **USB offline.** Check power and USB. On Ubuntu, `lsusb` should list `04b8:0202`. Connect one matching printer and close other printer utilities. Run Paperpal as your regular user.
- **Missing receipt.** Check the connection in Settings. Request a fresh pairing code if necessary. Check Inbox before resending.
- **App unavailable.** Open Paperpal from Applications. For on-demand logs, run `journalctl --user -u paperpal.service -n 30`. For boot mode, run `journalctl -u "paperpal-$(id -u).service" -n 30`.
- **Image cut off.** Check the paper width. The default is 512 dots. The available widths are 360, 384, 420, 512 and 576.

Paperpal stores keys and receipts in `~/.paperpal/paperpal.sqlite` on Linux. New Mac installations use `~/Library/Application Support/Paperpal/`. Disconnecting removes the pairing and keeps downloaded receipts. Inbox displays the latest 50. The relay operator can read queued images.

## Agent guide

Run these checks from the repository root with Python 3.10 or later and the venv module. They use temporary loopback relays, synthetic keys and mocked USB writes. They do not install services, access a production mailbox or print.

```bash
python3 -m venv .venv-test
.venv-test/bin/python -m pip install -r requirements.txt
.venv-test/bin/python -m unittest discover -s tests -v
for file in setup.sh startup.sh open.sh run.sh; do bash -n "$file" || exit 1; done
bash tests/startup.sh
```

Expect exit status zero and `OK` from unittest. For an isolated interface check, start the following process and open [the test window](http://127.0.0.1:8875/). Select **Load test receipt** and verify the preview shows three lines of text and a mountain image. Stop with Control-C.

```bash
PAPERPAL_HOME="$(mktemp -d)" PAPERPAL_PORT=8875 PAPERPAL_HEADLESS=1 PAPERPAL_SENDER_ONLY=1 .venv-test/bin/python -m paperpal
```

| Path | Responsibility |
| --- | --- |
| `paperpal/printout.py` | Pillow rendering, USB discovery and ESC/POS commands |
| `paperpal/app.py` | Local HTTP API, configuration, SQLite inbox and polling |
| `paperpal/static/` | HTML, CSS and JavaScript, served without a build step |
| `paperpal/relay.py` | Optional two-mailbox relay behind an HTTPS reverse proxy |
| `setup.sh`, `startup.sh`, `open.sh` | Ubuntu installation, startup selection and desktop launch |
| `tests/` | Rendering, authentication, pairing, delivery and startup checks |

The desktop process reads `PAPERPAL_HOME` (state directory), `PAPERPAL_PORT` (8765), `PAPERPAL_WIDTH` (512), `PAPERPAL_LABEL` (optional display label), `PAPERPAL_HEADLESS=1` (skip browser launch) and `PAPERPAL_SENDER_ONLY=1` (disable USB writes from the web app). Exclude real keys, pairing codes, databases, personal images and local settings from commits, screenshots and logs.
