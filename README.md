# gluetun-qbittorrent-port-manager

Syncs qBittorrent’s listen port to whatever port your VPN container (Gluetun) forwards. It watches a file written by Gluetun (e.g. `/tmp/gluetun/forwarded_port`) and updates qBittorrent via its WebUI API, verifying the change and retrying until confirmed. Graceful shutdown is supported (SIGINT/SIGTERM).

## Features

* Reads forwarded port from a file and detects changes.
* Authenticates to qBittorrent WebUI and sets `listen_port`.
* Verifies the new port and retries with backoff on failure.
* One-shot mode to set once and exit.

## Environment variables

| Name                      | Required |                       Default | Notes                                                            |
| ------------------------- | -------- | ----------------------------: | ---------------------------------------------------------------- |
| `PORT_FILE`               | no       | `/tmp/gluetun/forwarded_port` | Path to file containing the forwarded port (integer).            |
| `QBITTORRENT_SERVER`      | no       |                   `localhost` | Hostname/IP of qBittorrent WebUI.                                |
| `QBITTORRENT_PORT`        | no       |                        `8080` | WebUI port.                                                      |
| `QBITTORRENT_USER`        | **yes**  |                             — | qBittorrent username.                                            |
| `QBITTORRENT_PASS`        | **yes**  |                             — | qBittorrent password.                                            |
| `QBITTORRENT_HTTP_SCHEME` | no       |                        `http` | `http` or `https`.                                               |
| `QBITTORRENT_VERIFY_TLS`  | no       |                        `true` | Verify TLS certificates when using HTTPS. (`true/false/1/0/...`) |
| `REQUEST_TIMEOUT`         | no       |                         `5.0` | Seconds for HTTP requests.                                       |
| `READY_INTERVAL`          | no       |                         `1.0` | Poll interval (s) while waiting for WebUI readiness.             |
| `VERIFY_RETRIES`          | no       |                           `5` | Times to check the port after setting it.                        |
| `VERIFY_INTERVAL`         | no       |                         `1.0` | Seconds between verification checks.                             |
| `SYNC_RETRY_DELAY`        | no       |                        `10.0` | Seconds to wait before re-trying a failed sync.                  |
| `FILE_CHECK_DELAY`        | no       |                         `5.0` | Poll interval (s) for the port file.                             |
| `ONESHOT`                 | no       |                       `false` | If `true`, set once, verify, then exit.                          |

Boolean parsing accepts: `0/1`, `false/true`, `no/yes`, `off/on`.

## How it works

1. Waits until qBittorrent WebUI is reachable and authenticated.
2. Watches `PORT_FILE` for changes (mtime + content).
3. On change, POSTs `/api/v2/app/setPreferences` with the new `listen_port`.
4. GETs `/api/v2/app/preferences` until it observes the new port, or retries with delays.

## Quick start (Docker Compose)

Use the provided example (trimmed for clarity):

```yaml
services:
  gluetun:
    image: qmcgaw/gluetun:latest
    # ... your VPN config ...
    environment:
      - VPN_PORT_FORWARDING=on
      - VPN_PORT_FORWARDING_PROVIDER=protonvpn
      - VPN_PORT_FORWARDING_STATUS_FILE=/tmp/gluetun/forwarded_port
    volumes:
      - gluetun-data:/tmp/gluetun

  qbittorrent:
    image: lscr.io/linuxserver/qbittorrent:latest
    network_mode: "service:gluetun"
    depends_on:
      gluetun:
        condition: service_started
        restart: true
    environment:
      - WEBUI_PORT=8080
    volumes:
      - gluetun-data:/tmp/gluetun
      - /storage/qbittorrent/config:/config
      - /var/lib/qbittorrent:/downloads

  gluetun-qbittorrent-port-manager:
    image: jopiermeier/gluetun-qbittorrent-port-manager:latest
    network_mode: "service:gluetun"
    depends_on:
      gluetun:
        condition: service_started
        restart: true
      qbittorrent:
        condition: service_started
        restart: true
    environment:
      - QBITTORRENT_USER=youruser
      - QBITTORRENT_PASS=yourpass (place in .env)
    volumes:
      - gluetun-data:/tmp/gluetun

volumes:
  gluetun-data:
    driver: local
    driver_opts:
      type: tmpfs
      device: tmpfs
      o: "size=64m,uid=1000,gid=1000,mode=1777"
```

## License

This project is licensed under the [MIT License](LICENSE).
