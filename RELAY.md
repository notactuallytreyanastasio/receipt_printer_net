# Hosting a pair of printers

Use one relay for two installations. It has no public compose page and does not read or change the blog's receipt queue. Both homes make outbound HTTPS requests. Keep the desktop interface on each computer private.

## 1. Make two keys on the server

In a private directory outside the repository run the following once. Keep the generated file out of Git. Use A on the owner computer. Keep B on the server when using word pairing. Both keys are permanent and each permits full access to its own mailbox.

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

**With Docker Compose** place the Paperpal checkout in a sibling folder named receipt_printer_net. Add the following service and volume to the existing sections, adjusting the paths and joining the same network as Caddy. Keep the internal port unpublished.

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

**With a host process** run from the checkout without the Ubuntu desktop installer.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
set -a
. /absolute/private/path/paperpal.env
set +a
.venv/bin/python -m paperpal.relay
```

This binds to 127.0.0.1:8770 and writes relay.sqlite in the working directory. Use a process supervisor to keep it running. Keep the database across restarts and updates.

## 3. Route only the private mailbox API

Inside the HTTPS site in Caddy place this before the blog's general request handlers. The prefix is stripped before proxying. For Caddy running on the host with the host process, replace paperpal:8770 with 127.0.0.1:8770.

```caddy
handle_path /paperpal/* {
    reverse_proxy paperpal:8770
}
```

Validate and reload your Caddy configuration. Verify that an unauthenticated GET to `https://your-domain.example/paperpal/check` returns 401. Avoid logging Authorization headers. Check that GET /healthz under the same prefix returns 200. On the owner computer, open Settings → Advanced setup, enter `https://your-domain.example/paperpal` and key A, then save. Reopen Settings and select Create pairing code. On the second computer, enter the six words and your custom URL under Advanced setup. Leave the key blank. Try one note each way before enabling automatic printing.

Optional server variables `PAPERPAL_NAME_A` and `PAPERPAL_NAME_B` label the send buttons and inboxes. Use a private environment file. Only authenticated clients receive the other side's display name. Reload the app after changing labels.

POST /invite requires owner access. POST /join exchanges a single-use phrase for a guest credential. DELETE /invite revokes guest access and outstanding codes. Key B remains valid for administration. Rotating B also invalidates guest credentials and pending codes.

## Delivery and privacy

The relay accepts monochrome PNGs only, up to 576 × 2400 dots and 256,000 bytes. Each key sends only to its counterpart and reads only its own mailbox. Limits are six messages per minute per destination and 100 waiting receipts. Messages expire after seven days. The next successful send cleans up old rows. The relay operator can read messages in transit through the service and in storage. There is no end-to-end encryption.

Each listener checks every eight seconds. It saves the note locally before acknowledging it. The relay clears the image on acknowledgment. The local receipt ID prevents repeat automatic printing after a lost acknowledgment. A manual resend creates a new receipt. A USB failure leaves a copy in Inbox for manual retry. Delivery to the mailbox does not confirm a physical print.

Rotate a key by replacing its value in the private file, recreating the service and updating that computer's Settings. Do not reuse your blog token. Keep a single client per key. If you reset the relay database, generate fresh keys to avoid reusing receipt IDs.
