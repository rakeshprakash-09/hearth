# Hearth

A private, self-hosted chat and file-sharing hub for your home network.

Hearth runs on one always-on machine on your LAN, for example a Raspberry Pi, an old laptop, or a home server. Each phone, laptop, or tablet on your Wi-Fi opens Hearth in a browser. Devices send 1:1 messages and files to each other. No data goes to the internet or to a third-party server. Hearth has no accounts, no cloud, no ads, and no telemetry.

<p align="center">
  <img src="docs/screenshot.png" width="76%" alt="Hearth on a laptop: a device list with online status on the left, and a conversation with a shared file on the right">
  <img src="docs/screenshot-mobile.png" width="21.7%" alt="Hearth on a phone: the same conversation in the mobile layout, with a back button in the header">
</p>

## Contents

- [Features](#features)
- [How it works](#how-it-works)
- [Requirements](#requirements)
- [Quick start](#quick-start)
- [Add devices](#add-devices)
- [Configuration](#configuration)
- [Deploy to a home server](#deploy-to-a-home-server)
- [HTTPS (optional)](#https-optional)
- [API reference](#api-reference)
- [Project layout](#project-layout)
- [Development and tests](#development-and-tests)
- [Security model](#security-model)
- [Limitations](#limitations)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [License](#license)

## Features

- **1:1 messaging.** Messages arrive in real time over a WebSocket. When the recipient is offline, the server keeps the messages, and the recipient gets them on the next connection.
- **File sharing.** Send files of any type in a conversation. The server enforces a per-file size limit and a household-wide storage limit.
- **Presence.** The device list shows which devices are online now, and when the other devices were last seen.
- **Device pairing, no accounts.** Hearth has no usernames and no passwords. A device registers once with a pairing code and gets its own access token.
- **Automatic retention.** A nightly job deletes messages older than a set number of days. Then it deletes the files that no message refers to.
- **Storage warning.** The web UI shows a banner when file storage is more than 80% full.
- **Browser notifications.** The browser shows a notification when a message arrives while the Hearth tab is hidden.
- **Mobile-friendly.** The layout works on phones. You can add Hearth to the home screen.
- **HTTP by default, HTTPS if you want it.** Plain HTTP needs no setup on client devices. HTTPS is one setting in `.env`.
- **No build step.** The frontend is plain HTML, CSS, and JavaScript. The backend serves it directly, so the server needs no Node.js.

## How it works

1. The server administrator creates a pairing code on the server.
2. A user opens Hearth in a browser and enters a device name and the pairing code.
3. The server registers the device and returns a random bearer token. The browser keeps the token in `localStorage`.
4. The browser sends the token with each API call and when it connects to the WebSocket. The token is the identity of the device.
5. Each device sees all other registered devices and can open a conversation with any of them.

```
 ┌──────────────┐        HTTP(S) / WS        ┌─────────────────────────────┐
 │  Any device  │ ─────────────────────────▶ │  Your home server           │
 │  (browser)   │ ◀───────────────────────── │  FastAPI + Uvicorn          │
 └──────────────┘                            │   ├─ REST API               │
                                             │   ├─ WebSocket (presence,   │
                                             │   │   live messages)        │
                                             │   ├─ SQLite (devices,       │
                                             │   │   messages, file data)  │
                                             │   └─ data/files (uploads)   │
                                             │  systemd timer → nightly    │
                                             │   retention job             │
                                             └─────────────────────────────┘
```

| Layer     | Choice                           | Reason                                             |
| --------- | -------------------------------- | -------------------------------------------------- |
| Backend   | Python, FastAPI, Uvicorn         | Native WebSocket support and a small footprint     |
| Database  | SQLite                           | No administration, sufficient for a household      |
| Frontend  | Plain HTML, CSS, and JavaScript  | No build step and no Node.js on the server         |
| Serving   | Uvicorn (HTTP or HTTPS)          | No reverse proxy is necessary. Caddy is optional.  |
| Retention | Standalone script, systemd timer | Runs outside the web process and is easy to test   |

## Requirements

- Python 3.12 or later. Hearth is tested on Python 3.13 and 3.14.
- A machine that stays on, on the same network as your devices.
- Linux with systemd for the production setup. For development, any OS with Python is sufficient.

## Quick start

```bash
git clone https://github.com/rakeshprakash-09/hearth.git
cd hearth/backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m app.run
```

On Windows, use `.venv\Scripts\pip` and `.venv\Scripts\python`.

The server listens on `http://0.0.0.0:8000`. Open `http://localhost:8000` in a browser. Other devices on the LAN use `http://<server-ip>:8000`.

With no configuration, the database (`hearth.db`) and the uploaded files (`data/files/`) go in the `backend/` folder.

## Add devices

Each device needs a pairing code. Choose one of these two methods.

**Single-use codes (default).** Run this command on the server once for each device:

```bash
cd backend
.venv/bin/python -m app.pairing
```

The command prints an 8-character code. The code works one time only.

**One reusable household code.** Set `HEARTH_PAIRING_CODE` in `.env`, then restart Hearth. All devices can use this code. Make the code long and random, because anyone on the LAN can try to guess it.

On the device, open Hearth, enter a device name and the code, and select **Join Hearth**.

To remove a device, open Hearth on that device and select **Remove this device** two times. The server deletes the device, its messages, and the files that it uploaded.

## Configuration

Hearth reads its settings from environment variables. Put them in a `.env` file in the repository root. Copy the example file to start:

```bash
cp .env.example .env
```

The systemd units load `.env` automatically. When you start Hearth by hand, load the file into your shell first (bash):

```bash
set -a; . ../.env; set +a      # run from backend/
.venv/bin/python -m app.run
```

Note: `.env.example` sets the database and file paths to `/opt/hearth/data`. For local use, change these paths or remove the two lines.

| Variable               | Default      | Description                                                            |
| ---------------------- | ------------ | ---------------------------------------------------------------------- |
| `RETENTION_DAYS`       | `30`         | The number of days the server keeps messages                           |
| `MAX_FILE_SIZE_MB`     | `200`        | The maximum size of one uploaded file                                  |
| `MAX_TOTAL_STORAGE_MB` | `5000`       | The maximum total size of all uploaded files. The UI warns at 80%.     |
| `HEARTH_PAIRING_CODE`  | *(not set)*  | One reusable pairing code. When not set, use single-use codes.         |
| `HEARTH_DB_PATH`       | `hearth.db`  | The path of the SQLite database file                                   |
| `HEARTH_FILES_DIR`     | `data/files` | The folder for uploaded files                                          |
| `HEARTH_SERVE`         | `http`       | `http` or `https`                                                      |
| `HEARTH_BIND`          | `0.0.0.0`    | The network interface. `0.0.0.0` lets other LAN devices connect.       |
| `HEARTH_PORT`          | `8000`       | The port                                                               |
| `HEARTH_TLS_CERT`      | *(not set)*  | The path of the TLS certificate. Necessary when `HEARTH_SERVE=https`.  |
| `HEARTH_TLS_KEY`       | *(not set)*  | The path of the TLS private key. Necessary when `HEARTH_SERVE=https`.  |

Relative paths are relative to the folder where you start Hearth.

## Deploy to a home server

For a permanent setup, install Hearth in `/opt/hearth` and run it with systemd:

1. Clone the repository and create the virtual environment.
2. Copy `.env.example` to `.env` and edit it.
3. Install the units from `deploy/`. `hearth.service` runs the app. `hearth-retention.timer` runs the retention job every night at 03:30.
4. Enable the units, so that Hearth starts after a reboot.

The full procedure is in **[deploy/README.md](deploy/README.md)**.

## HTTPS (optional)

Plain HTTP is sufficient for most households. You need HTTPS in these cases:

- You do not trust every device on your network.
- You want browser notifications on devices other than the server. Browsers allow notifications only on HTTPS pages or on `localhost`.

**[deploy/HTTPS.md](deploy/HTTPS.md)** describes three options:

- **Option A:** a local certificate authority (mkcert). You install the CA certificate on each device by hand.
- **Option B:** mkcert with Caddy. Each device scans a QR code and installs the CA certificate itself.
- **Option C:** a publicly trusted certificate from Let's Encrypt. This option needs a domain.

## API reference

All endpoints except `/health` and `POST /devices` need the header `Authorization: Bearer <token>`.

| Method   | Path                    | Description                                                                              |
| -------- | ----------------------- | ---------------------------------------------------------------------------------------- |
| `GET`    | `/health`               | Health check. Returns `{"status": "ok", ...}`.                                           |
| `POST`   | `/devices`              | Register a device. Body: `{"name", "pairing_code"}`. Returns `{"id", "name", "token"}`.  |
| `GET`    | `/devices/me`           | Get the current device.                                                                  |
| `GET`    | `/devices`              | List all other registered devices, with `last_seen_at`.                                  |
| `DELETE` | `/devices/{id}`         | Delete the current device and its data. A device can delete only itself.                 |
| `POST`   | `/messages`             | Send a text message. Body: `{"recipient_device_id", "body"}`.                            |
| `GET`    | `/messages/{device_id}` | Get the conversation with a device. Query: `limit` (default 200, maximum 1000).          |
| `POST`   | `/files`                | Upload a file. Multipart form fields: `recipient_device_id`, `file`.                     |
| `GET`    | `/files/{id}`           | Download a file. Only the sender and the recipient can download it.                      |
| `GET`    | `/storage`              | Get the storage use: `used_bytes`, `limit_bytes`, `used_ratio`, `warn`.                  |
| `WS`     | `/ws`                   | Live messages and presence. See below.                                                   |

**WebSocket protocol:**

1. Connect to `/ws`.
2. Send `{"type": "auth", "token": "<token>"}` as the first message.
3. If the token is not valid, the server closes the connection with code `4401`.
4. If the token is valid, the server sends `{"type": "presence", "online_device_ids": [...]}`. The server sends this message again each time a device connects or disconnects.
5. When a device sends you a message, you get `{"type": "message", ...}` with the same fields as the REST API response.

FastAPI also generates interactive API docs at `/docs` while the server runs.

## Project layout

```
hearth/
├── .env.example                  # example configuration
├── backend/
│   ├── requirements.txt
│   └── app/
│       ├── main.py               # FastAPI app: routers, /health, /storage, frontend
│       ├── run.py                # entry point: starts Uvicorn in HTTP or HTTPS mode
│       ├── config.py             # settings from environment variables
│       ├── db.py                 # SQLite schema and connections
│       ├── auth.py               # bearer tokens
│       ├── pairing.py            # pairing codes (also a CLI)
│       ├── retention.py          # nightly cleanup job (also a CLI)
│       ├── ws.py                 # WebSocket: live messages and presence
│       ├── routes/               # REST endpoints: devices, messages, files
│       └── test_*.py             # self-check scripts
├── frontend/                     # HTML, CSS, JavaScript, icons, web manifest
├── docs/                         # screenshots for this README
└── deploy/
    ├── README.md                 # deployment procedure
    ├── HTTPS.md                  # optional HTTPS setup
    ├── hearth.service            # systemd unit for the app
    ├── hearth-retention.service  # systemd unit for the retention job
    ├── hearth-retention.timer    # nightly schedule for the retention job
    ├── Caddyfile                 # optional reverse proxy (HTTPS option B)
    ├── generate_ca_qr.py         # QR code for the certificate page
    └── ca-public/index.html      # page that helps devices install the CA certificate
```

## Development and tests

Hearth has no test framework. Each test is a plain Python script with assertions. Run all tests from `backend/`:

```bash
for m in auth db test_pairing test_retention test_files test_ws; do
  .venv/bin/python -m app.$m || break
done
```

| Test             | What it checks                                                       |
| ---------------- | -------------------------------------------------------------------- |
| `auth`           | Token generation and hashing                                         |
| `db`             | Schema creation                                                      |
| `test_pairing`   | Single-use codes, reused and wrong codes, a race, the reusable code  |
| `test_retention` | Deletion of old messages and of files that no message refers to      |
| `test_files`     | The total storage limit                                              |
| `test_ws`        | WebSocket authentication and delivery to two tabs of one device      |

The tests use temporary databases. They do not touch your data. `test_ws` starts a real server on port 8765.

To run the retention job by hand:

```bash
.venv/bin/python -m app.retention
```

## Security model

- **No passwords.** Each device has a random 32-byte bearer token. The server keeps only the SHA-256 hash of the token.
- **Authenticated API.** All message, file, device, and storage endpoints and the WebSocket need the token. Only `/health`, the static frontend, and registration are open. A pairing code protects registration.
- **File authorization.** The server gives a file only to the sender or the recipient of the message that contains the file.
- **Server-side limits.** The server enforces the file size limit, the total storage limit, and a free-disk-space check. The server also limits the length of device names and messages.
- **Plain HTTP by default.** On HTTP, tokens and messages cross the LAN without encryption. Any device that can read your network traffic can read them. Use HTTPS if you do not trust all devices on your network.
- **No rate limit on registration.** A single-use code has 8 characters from a 32-character alphabet. A reusable `HEARTH_PAIRING_CODE` must be long and random.
- **For a LAN only.** Do not expose Hearth to the internet. If you must, use HTTPS.

## Limitations

- **No end-to-end encryption.** The server stores messages as plain text in SQLite. Anyone with access to the server can read them.
- **1:1 conversations only.** Hearth has no group chats.
- **No background notifications.** Hearth has no service worker. Notifications appear only while a Hearth tab is open.
- **One server process.** Presence data is in memory. Run one Uvicorn worker only.
- **The token is in `localStorage`.** If you clear the browser data, you must register the device again.
- **No message editing or deletion.** The retention job deletes messages after `RETENTION_DAYS`.

## Troubleshooting

| Problem                                      | Solution                                                                                                    |
| -------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Other devices cannot connect                 | Make sure that `HEARTH_BIND=0.0.0.0`. Make sure that the server firewall allows the port.                   |
| My `.env` changes have no effect             | Load the file with `set -a; . ../.env; set +a`, or restart the systemd service.                            |
| "invalid or already-used pairing code"       | Single-use codes work one time. Create a new code with `python -m app.pairing`.                             |
| A device shows the registration screen again | The server does not know the device token (for example, after a database reset). Register the device again. |
| Uploads fail with error 507                  | The storage limit or the disk is full. Delete old data, or increase `MAX_TOTAL_STORAGE_MB`.                 |
| Notifications do not appear                  | Allow notifications in the browser. On devices other than the server, use HTTPS.                            |
| `HEARTH_SERVE=https` fails at startup        | Set `HEARTH_TLS_CERT` and `HEARTH_TLS_KEY` to files that exist.                                             |

## Contributing

Issues and pull requests are welcome. Before you send a pull request:

1. Keep the change small and focused.
2. Run all the self-checks. Make sure that they pass.
3. For a new feature, add a self-check script or extend an existing one.
4. Do not add a frontend build step or a new dependency without a strong reason.

## License

Hearth is released under the [MIT License](LICENSE).
