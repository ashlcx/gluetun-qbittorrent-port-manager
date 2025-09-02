import os
import signal
import threading
from pathlib import Path

import requests


# --- Environment -------------------------------------------------------------

def getenv(var_name: str, default: str | None = None) -> str:
    if default is None and var_name not in os.environ:
        raise SystemExit(f"missing required environment variable: {var_name}")
    return os.environ.get(var_name, default)

def to_bool(value: str) -> bool:
    value = value.strip().lower()
    if value not in {"0", "false", "no", "off", "1", "true", "yes", "on"}:
        raise SystemExit(f"invalid boolean value: {value}")
    return value in {"1", "true", "yes", "on"}

def to_int(value: str) -> int:
    try:
        return int(value)
    except ValueError:
        raise SystemExit(f"invalid integer value: {value}")
    
def to_float(value: str) -> float:
    try:
        return float(value)
    except ValueError:
        raise SystemExit(f"invalid float value: {value}")

def choice(value: str, options: list[str]) -> str:
    value = value.strip().lower()
    if value in options:
        return value
    raise SystemExit(f"invalid choice: {value}, expected one of: {options}")

PORT_FILE = getenv("PORT_FILE", "/tmp/gluetun/forwarded_port")

QBT_SERVER = getenv("QBITTORRENT_SERVER", "localhost")
QBT_PORT = to_int(getenv("QBITTORRENT_PORT", "8080"))
QBT_USER = getenv("QBITTORRENT_USER")
QBT_PASSWORD = getenv("QBITTORRENT_PASS")
HTTP_S = choice(getenv("QBITTORRENT_HTTP_SCHEME", "http"), ["http", "https"])
QBT_VERIFY_TLS = to_bool(getenv("QBITTORRENT_VERIFY_TLS", "true"))

REQUEST_TIMEOUT = to_float(getenv("REQUEST_TIMEOUT", "5.0"))
READY_INTERVAL = to_float(getenv("READY_INTERVAL", "1.0"))
VERIFY_RETRIES = to_int(getenv("VERIFY_RETRIES", "5"))
VERIFY_INTERVAL = to_float(getenv("VERIFY_INTERVAL", "1.0"))
SYNC_RETRY_DELAY = to_float(getenv("SYNC_RETRY_DELAY", "10.0"))
FILE_CHECK_DELAY = to_float(getenv("FILE_CHECK_DELAY", "5.0"))

ONESHOT = to_bool(getenv("ONESHOT", "false"))

BASE_URL = f"{HTTP_S}://{QBT_SERVER}:{QBT_PORT}"


# --- Graceful shutdown -------------------------------------------------------

stop_event = threading.Event()
def _handle_stop(sig, frame):
    print(f"Received signal {sig}, shutting down...", flush=True)
    stop_event.set()

for sig in ("SIGTERM", "SIGINT"):
    signal.signal(getattr(signal, sig), _handle_stop)


# --- Helpers -----------------------------------------------------------------

def read_port_from_file(path: str) -> int | None:
    try:
        return int(Path(path).read_text().strip())
    except FileNotFoundError:
        print(f"port file missing: {path}")
    except ValueError:
        print(f"port file did not contain an integer: {path}")
    return None

def read_changed_port(path: str,
                      last_mtime: float | None,
                      last_port: int | None) -> tuple[float | None, int | None]:
    try:
        stat = os.stat(path)
        mtime = stat.st_mtime
    except FileNotFoundError:
        print(f"couldn't find file {path}, trying again...")
        return last_mtime, None

    if last_mtime != mtime or last_port is None:
        new_port = read_port_from_file(path)
        return mtime, new_port
    return last_mtime, None

def wait_cancelable(seconds: float, cancel: threading.Event) -> bool:
    return cancel.wait(seconds)


# --- qBittorrent client ------------------------------------------------------

class QbtClient:
    def __init__(self, base_url: str, user: str, password: str,
                 verify_tls: bool = True, timeout: float = 5.0):
        self.base_url = base_url.rstrip("/")
        self.user = user
        self.password = password
        self.verify = verify_tls
        self.timeout = timeout
        self.sess = requests.Session()
        self.sess.headers.update({
            "Accept": "application/json, text/plain, */*",
            "User-Agent": "qb-port-sync/1.1"
        })

    # --- readiness -----------------------------------------------------------

    def wait_until_ready(self, interval: float = 1.0, cancel: threading.Event | None = None) -> None:
        while True:
            if cancel and cancel.wait(0):
                raise SystemExit(0)
            r = self._authed_request("get", "/api/v2/app/preferences")
            if r and r.status_code == 200:
                print("qBittorrent WebUI is ready (authenticated).")
                return
            print("waiting for qBittorrent WebUI...")
            if cancel and cancel.wait(interval):
                raise SystemExit(0)

    # --- auth & requests -----------------------------------------------------

    def _login(self) -> bool:
        url = f"{self.base_url}/api/v2/auth/login"
        data = {"username": self.user, "password": self.password}
        try:
            r = self.sess.post(url, data=data,
                               timeout=self.timeout, verify=self.verify)
        except requests.RequestException as e:
            print(f"login error: {e}")
            return False
        if r.status_code == 200 and r.text.strip().lower().startswith("ok"):
            return True
        print(f"login failed: HTTP {r.status_code} – {r.text.strip()[:200]}")
        return False

    def _authed_request(self, method: str, path: str,
                        *, data=None, **kwargs) -> requests.Response | None:
        url = f"{self.base_url}{path}"
        req = getattr(self.sess, method.lower())
        try:
            r = req(url, data=data,
                    timeout=self.timeout, verify=self.verify, **kwargs)
        except requests.RequestException as e:
            return None

        if r.status_code in (401, 403):
            if self._login():
                try:
                    r = req(url, data=data,
                            timeout=self.timeout, verify=self.verify, **kwargs)
                except requests.RequestException as e:
                    return None
        return r

    # --- API surface ---------------------------------------------------------

    def set_listen_port(self, port: int) -> bool:
        r = self._authed_request("post", "/api/v2/app/setPreferences",
                                 data={"json": f'{{"listen_port": {int(port)}}}'})
        if r and r.status_code == 200:
            return True
        print(f"setPreferences failed: HTTP {r.status_code} – {r.text.strip()[:200]}")
        return False

    def get_listen_port(self) -> int | None:
        r = self._authed_request("get", "/api/v2/app/preferences")
        if r and r.status_code != 200:
            print(f"preferences fetch failed: HTTP {r.status_code} – {r.text.strip()[:200]}")
            return None
        try:
            prefs = r.json()
            port = prefs.get("listen_port")
            if isinstance(port, int):
                return port
        except Exception as e:
            print(f"error decoding preferences JSON: {e}")
        return None


# --- Sync logic --------------------------------------------------------------

def sync_port(client: QbtClient, new_port: int, cancel: threading.Event) -> bool:
    print(f"syncing port {new_port} to qBittorrent...")
    if not client.set_listen_port(new_port):
        print(f"set failed. retrying in {SYNC_RETRY_DELAY} seconds...")
        if wait_cancelable(SYNC_RETRY_DELAY, cancel):
            raise SystemExit(0)
        return False

    for _ in range(VERIFY_RETRIES):
        reported = client.get_listen_port()
        if reported == new_port:
            print(f"successfully updated qBittorrent to port {new_port} (confirmed)")
            return True
        if wait_cancelable(VERIFY_INTERVAL, cancel):
            raise SystemExit(0)

    print(f"set appeared to succeed, but verification failed. retrying in {SYNC_RETRY_DELAY} seconds...")
    if wait_cancelable(SYNC_RETRY_DELAY, cancel):
        raise SystemExit(0)
    return False


# --- Main --------------------------------------------------------------------

def main():
    client = QbtClient(
        base_url=BASE_URL,
        user=QBT_USER,
        password=QBT_PASSWORD,
        verify_tls=QBT_VERIFY_TLS,
        timeout=REQUEST_TIMEOUT,
    )

    client.wait_until_ready(interval=READY_INTERVAL, cancel=stop_event)

    last_port: int | None = None
    last_mtime: float | None = None

    while not stop_event.is_set():
        last_mtime, candidate = read_changed_port(PORT_FILE, last_mtime, last_port)

        if candidate is not None and candidate != last_port:
            print(f"gluetun provided forwarded port: {candidate}")
            while not stop_event.is_set():
                if sync_port(client, candidate, stop_event):
                    last_port = candidate
                    break

            if ONESHOT:
                print(f"One-Shot done.")
                raise SystemExit(0)

        if wait_cancelable(FILE_CHECK_DELAY, stop_event):
            raise SystemExit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        if e.code == 0:
            print("Exiting cleanly...")
        else:
            print(f"Exiting with error code {e.code}: {e}")
