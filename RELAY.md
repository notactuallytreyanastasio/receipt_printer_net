# Relay configuration

Each relay serves two computers. Both clients use outbound HTTPS. Expose only the relay through the reverse proxy. Keep the desktop apps on localhost.

## 1. Generate server keys

Run this command once in a private directory outside the repository. Use key A on the owner computer. Keep key B on the server when using six-word pairing. Each key permits full access to its mailbox.

```sh
umask 077
python3 - <<'PY'
import secrets
with open("paperpal.env", "x") as f:
    for side in "AB":
        print(f"PAPERPAL_{side}={secrets.token_urlsafe(32)}", file=f)
PY
```

## 2. Start the relay

### Docker Compose

This example assumes the checkout is in a sibling directory named `receipt_printer_net`. Adjust the paths as needed. Add the service to the same network as Caddy and leave port 8770 unpublished.

```yaml
services:
  paperpal:
    build: ../receipt_printer_net
    restart: unless-stopped
    env_file: /absolute/private/path/paperpal.env
    volumes:
      - paperpal-data:/data

volumes:
  paperpal-data:
```

Run `docker compose up -d --build paperpal`. The named volume must be writable by UID 10001.

### Standalone process

Run from the project directory. The desktop installer is unnecessary on the server.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
set -a
. /absolute/private/path/paperpal.env
set +a
.venv/bin/python -m paperpal.relay
```

This binds to 127.0.0.1:8770 and writes relay.sqlite in the working directory. Use a process supervisor to keep it running. Keep the database across restarts and updates.

## 3. Configure Caddy

Place this block before the site’s general request handlers. Caddy removes the prefix before forwarding requests. If both processes run directly on the host, use `127.0.0.1:8770` instead of `paperpal:8770`.

```caddy
handle_path /paperpal/* {
    reverse_proxy paperpal:8770
}
```

Validate and reload Caddy. Exclude Authorization headers and request bodies from logs. Confirm that an anonymous request to `/paperpal/healthz` returns HTTP 200 and `/paperpal/check` returns HTTP 401.

## 4. Pair the clients

1. On the owner computer, open **Settings → Advanced setup**. Enter `https://your-domain.example/paperpal` and key A. Save the settings.
2. Reopen Settings and select **Create pairing code**.
3. On the second computer, enter the code in **Pairing code** and the custom URL in **Advanced setup**. Leave the key blank. Select **Pair printers**.
4. Send a test receipt in each direction before enabling automatic printing.

Optional server variables `PAPERPAL_NAME_A` and `PAPERPAL_NAME_B` label the send buttons and inboxes. Use a private environment file. Only authenticated clients receive the other side's display name. Reload the app after changing labels.

POST /invite requires owner access. POST /join exchanges a single-use phrase for a guest credential. DELETE /invite revokes guest access and outstanding codes. Key B remains valid for administration. Rotating B also invalidates guest credentials and pending codes.

## Setup queue

Only key A can list or add receipts at `/held` or read and remove one at `/held/{id}`. The relay stores up to 12 images in SQLite until removed or released. A successful `POST /join` rotates the guest credential and moves the queue into mailbox B in a single transaction. The seven-day delivery period begins at that point. Revoking a code leaves the queue in place. Review it before pairing a replacement device.

## Delivery and privacy

The relay accepts monochrome PNGs only, up to 576 × 2400 dots and 256,000 bytes. Each key sends only to its counterpart and reads only its own mailbox. Limits are six messages per minute per destination and 100 waiting receipts. Messages expire after seven days. The next successful send cleans up old rows. The relay operator can read messages in transit through the service and in storage. There is no end-to-end encryption.

Each listener checks every eight seconds. It saves the note locally before acknowledging it. The relay clears the image on acknowledgment. The client records the relay ID to avoid printing the same receipt twice after a lost acknowledgment. A manual resend creates a new receipt. A USB failure leaves a copy in Inbox for manual retry. Delivery to the mailbox does not confirm a physical print.

Rotate a key by replacing its value in the private file, recreating the service and updating that computer's Settings. Keep a single client per key. If you reset the relay database, generate fresh keys to avoid reusing receipt IDs.
