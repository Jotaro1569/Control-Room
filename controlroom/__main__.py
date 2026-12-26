import argparse
import http.client
import logging
import logging.handlers
import sys
import threading

from . import VERSION, net, paths

PORT = 8377


class Hide(logging.Filter):
    def filter(self, r):
        r.msg, r.args = net.redact(r.getMessage()), ()
        if r.exc_info:
            r.exc_text = net.redact(logging.Formatter().formatException(r.exc_info))
        return True


def setup_log():
    h = logging.handlers.RotatingFileHandler(paths.home() / "control-room.log", maxBytes=500_000, backupCount=1, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    h.addFilter(Hide())
    lg = logging.getLogger("controlroom")
    lg.setLevel(logging.INFO)
    lg.addHandler(h)
    return lg


def already_running(port):
    try:
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        c.request("GET", "/internal/ping")
        if c.getresponse().read() != b"control-room":
            return False
        c.request("POST", "/internal/open", headers={"X-Control-Room": "open"})
        return c.getresponse().status == 200
    except (OSError, http.client.HTTPException):
        return False


def main():
    ap = argparse.ArgumentParser(prog="controlroom")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    if sys.version_info < (3, 9):
        sys.exit("Control Room needs Python 3.9 or newer. Get it from https://www.python.org/downloads/")
    if already_running(a.port):
        print("Control Room is already running. Opened it in your browser.")
        return
    lg = setup_log()
    from . import server, sync
    srv = None
    for port in range(a.port, a.port + 10):
        try:
            srv, app = server.make(port)
            break
        except OSError:
            continue
    if not srv:
        sys.exit("Couldn't find a free port. Close other local servers and try again.")
    threading.Thread(target=sync.loop, args=(app.dbs["mine"],), daemon=True).start()
    lg.info("started %s on port %d", VERSION, app.port)
    app.phones.resume()
    print("\n  Control Room is running, and only this PC can open it, plus any phone you pair.\n\n  Keep this window open while you use it. "
          "Close it to stop.\n")
    link = app.start_link()
    if a.no_browser:
        print("  Open: " + link + "\n", flush=True)
    else:
        print("  If your browser didn't open, paste this in it once:\n  " + link + "\n", flush=True)
        threading.Timer(0.3, app.open_browser).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
