"""The only door to the internet. Every request goes to a short list of official hosts; tokens go
in headers, never in addresses, logs or error messages."""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

EXACT = {"www.googleapis.com", "youtube.googleapis.com", "youtubeanalytics.googleapis.com",
         "youtubereporting.googleapis.com", "oauth2.googleapis.com",
         "graph.instagram.com", "graph.facebook.com", "rupload.facebook.com"}
IMAGE_SUFFIX = (".ytimg.com", ".ggpht.com", ".googleusercontent.com", ".cdninstagram.com", ".fbcdn.net")

TRANSPORT = None      # tests swap in a fake: (method, url, headers, body) -> (status, headers, bytes)


class ApiError(Exception):
    """kind: expired | quota | scope | disabled | network | gone | bad | blocked"""

    def __init__(self, kind, message, status=0, code=None, reason=None):
        super().__init__(message)
        self.kind, self.message, self.status, self.code, self.reason = kind, message, status, code, reason


def host_allowed(url, images=False):
    u = urllib.parse.urlsplit(url)
    h = (u.hostname or "").lower()
    if u.scheme != "https" or u.username or u.port not in (None, 443):
        return False
    return h in EXACT or (images and h.endswith(IMAGE_SUFFIX))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def redact(text):
    text = re.sub(r"(ya29\.[\w.-]+|1//[\w-]+|IGA[\w-]{20,}|EA[A-Za-z0-9]{30,}|GOCSPX-[\w-]+)", "[hidden]", str(text))
    return re.sub(r"((?:access|refresh)_token|client_secret|code|input_token)=[^&\s\"']+", r"\1=[hidden]", text)


def raw(method, url, headers=None, body=None, timeout=60, images=False):
    if not host_allowed(url, images):
        raise ApiError("blocked", "This app only talks to YouTube, Google and Meta, so that address was refused.")
    headers = dict(headers or {})
    headers.setdefault("User-Agent", "control-room/1.0")
    if TRANSPORT:
        return TRANSPORT(method, url, headers, body)
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with _opener.open(req, timeout=timeout) as r:
            return r.status, dict(r.headers.items()), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers.items()), e.read()
    except (urllib.error.URLError, OSError) as e:
        raise ApiError("network", "Couldn't reach %s. Check your internet connection." %
                       urllib.parse.urlsplit(url).hostname) from e


def classify(status, payload, host):
    err = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(err, str):                                   # Google's token endpoint
        kind = "expired" if err in ("invalid_grant", "invalid_client", "unauthorized_client") else "bad"
        return ApiError(kind, redact(payload.get("error_description") or err), status, reason=err)
    err = err or {}
    msg, code = redact(err.get("message") or "HTTP %s" % status)[:300], err.get("code")
    msg = re.sub(r"<[^>]+>", "", msg)
    if "googleapis" in host:
        reasons = {e.get("reason") for e in err.get("errors", []) if isinstance(e, dict)}
        reasons |= {d.get("reason") for d in err.get("details", []) if isinstance(d, dict)}
        if status == 401:
            return ApiError("expired", msg, status, code, "unauthorized")
        if reasons & {"accessNotConfigured", "SERVICE_DISABLED"}:
            return ApiError("disabled", msg, status, code, "accessNotConfigured")
        if reasons & {"insufficientPermissions", "ACCESS_TOKEN_SCOPE_INSUFFICIENT"}:
            return ApiError("scope", msg, status, code, "insufficientPermissions")
        if status == 429 or reasons & {"quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded",
                                       "userRateLimitExceeded", "uploadLimitExceeded", "RATE_LIMIT_EXCEEDED"}:
            return ApiError("quota", msg, status, code, "quotaExceeded")
    else:
        if code in (190, 102):
            return ApiError("expired", msg, status, code)
        if code in (4, 17, 32, 613, 9, 80002) or status == 429:
            return ApiError("quota", msg, status, code)
        if code in (10, 200, 3) or (isinstance(code, int) and 200 <= code < 300):
            return ApiError("scope", msg, status, code)
    return ApiError("gone" if status in (404, 410) else "bad", msg, status, code)


def call(method, url, params=None, token=None, form=None, data=None, headers=None, timeout=60, scheme="Bearer"):
    """One JSON request. Reads are retried on hiccups; writes never are."""
    headers = dict(headers or {})
    headers.setdefault("Accept", "application/json")
    if token:
        headers["Authorization"] = scheme + " " + token
    params = {k: v for k, v in (params or {}).items() if v is not None}
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params, doseq=True)
    body = None
    if form is not None:
        body = urllib.parse.urlencode({k: v for k, v in form.items() if v is not None}).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    elif data is not None:
        body = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=UTF-8"
    host = urllib.parse.urlsplit(url).hostname or ""
    tries = 3 if method == "GET" else 1
    for attempt in range(tries):
        try:
            status, hdrs, blob = raw(method, url, headers, body, timeout)
        except ApiError as e:
            if e.kind == "network" and attempt < tries - 1:
                time.sleep(0.0 if TRANSPORT else 1.5 * (attempt + 1))
                continue
            raise
        if status >= 500 and attempt < tries - 1:
            time.sleep(0.0 if TRANSPORT else 1.5 * (attempt + 1))
            continue
        try:
            payload = json.loads(blob.decode("utf-8")) if blob else {}
        except ValueError:
            payload = {}
        if 200 <= status < 300:
            return payload
        raise classify(status, payload, host)
