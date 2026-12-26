"""The app's own certificate, so a phone talks to this PC over an encrypted line.

No company vouches for it, which is why the phone warns once. The key is made here, on P-256, and never leaves
this PC. Only the key and one signature are worked out below. The encryption itself is Python's ssl (OpenSSL).
"""
import base64
import datetime
import hashlib
import ipaddress
import os
import secrets
import ssl

from . import paths, secretstore

P = 2 ** 256 - 2 ** 224 + 2 ** 192 + 2 ** 96 - 1
N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
     0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)


def _add(a, b):
    if a is None or b is None:
        return a or b
    if a[0] == b[0]:
        if (a[1] + b[1]) % P == 0:
            return None
        m = (3 * a[0] * a[0] - 3) * pow(2 * a[1], P - 2, P)
    else:
        m = (b[1] - a[1]) * pow(b[0] - a[0], P - 2, P)
    x = (m * m - a[0] - b[0]) % P
    return x, (m * (a[0] - x) - a[1]) % P


def _mul(k, pt=G):
    out = None
    for bit in bin(k)[2:]:
        out = _add(out, out)
        if bit == "1":
            out = _add(out, pt)
    return out


def _tlv(tag, *parts):
    body = b"".join(parts)
    n = len(body)
    size = bytes([n]) if n < 128 else bytes([0x81, n]) if n < 256 else bytes([0x82, n >> 8, n & 255])
    return bytes([tag]) + size + body


def _int(v):
    return _tlv(2, v.to_bytes(v.bit_length() // 8 + 1, "big"))


def _oid(text):
    a = [int(x) for x in text.split(".")]
    out = [a[0] * 40 + a[1]]
    for v in a[2:]:
        part = [v & 127]
        while v > 127:
            v >>= 7
            part.insert(0, v & 127 | 128)
        out += part
    return _tlv(6, bytes(out))


def _pem(kind, der):
    b = base64.b64encode(der).decode()
    return "-----BEGIN %s-----\n%s\n-----END %s-----\n" % (kind, "\n".join(b[i:i + 64] for i in range(0, len(b), 64)), kind)


def build(ips, key=None):
    """A self-signed certificate for these addresses, good for a year."""
    key = key or secrets.randbelow(N - 1) + 1
    point = b"\x04" + b"".join(v.to_bytes(32, "big") for v in _mul(key))
    alg = _tlv(0x30, _oid("1.2.840.10045.4.3.2"))
    name = _tlv(0x30, _tlv(0x31, _tlv(0x30, _oid("2.5.4.3"), _tlv(12, b"Control Room on your PC"))))
    now = datetime.datetime.now(datetime.timezone.utc)
    when = lambda d: _tlv(0x17, d.strftime("%y%m%d%H%M%SZ").encode())
    ext = lambda oid, critical, body: _tlv(0x30, _oid(oid), _tlv(1, b"\xff") if critical else b"", _tlv(4, body))
    exts = _tlv(0xA3, _tlv(0x30,
                           ext("2.5.29.19", True, _tlv(0x30)),                                          # not an authority
                           ext("2.5.29.15", True, _tlv(3, b"\x07\x80")),                                # signs handshakes only
                           ext("2.5.29.37", False, _tlv(0x30, _oid("1.3.6.1.5.5.7.3.1"))),              # web server only
                           ext("2.5.29.17", False, _tlv(0x30, *[_tlv(0x87, ipaddress.ip_address(i).packed) for i in ips]))))
    body = _tlv(0x30, _tlv(0xA0, _int(2)), _int(secrets.randbits(120) | 1), alg, name,
                _tlv(0x30, when(now - datetime.timedelta(days=1)), when(now + datetime.timedelta(days=364))), name,
                _tlv(0x30, _tlv(0x30, _oid("1.2.840.10045.2.1"), _oid("1.2.840.10045.3.1.7")), _tlv(3, b"\0" + point)), exts)
    z = int.from_bytes(hashlib.sha256(body).digest(), "big")
    while True:
        k = secrets.randbelow(N - 1) + 1
        r = _mul(k)[0] % N
        s = pow(k, N - 2, N) * (z + r * key) % N
        if r and s:
            break
    cert = _tlv(0x30, body, alg, _tlv(3, b"\0" + _tlv(0x30, _int(r), _int(s))))
    priv = _tlv(0x30, _int(1), _tlv(4, key.to_bytes(32, "big")), _tlv(0xA0, _oid("1.2.840.10045.3.1.7")), _tlv(0xA1, _tlv(3, b"\0" + point)))
    return key, _pem("CERTIFICATE", cert), _pem("EC PRIVATE KEY", priv), (now + datetime.timedelta(days=364)).timestamp()


def context(ip):
    """TLS for this address. The certificate is kept, so the phone only asks again when the address or the year changes."""
    saved = secretstore.load("phone-certificate") or {}
    if ip not in saved.get("ips", []) or saved.get("until", 0) < datetime.datetime.now().timestamp() + 7 * 86400:
        ips = ([ip] + [i for i in saved.get("ips", []) if i != ip])[:6]
        key, cert, priv, until = build(ips, int(saved["key"], 16) if saved.get("key") else None)
        saved = {"ips": ips, "key": "%x" % key, "cert": cert, "priv": priv, "until": until}
        secretstore.save("phone-certificate", saved)
    cx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    cx.minimum_version = ssl.TLSVersion.TLSv1_2
    f = paths.sub("secrets") / ("c-%s.tmp" % secrets.token_hex(8))        # Python can only read a key from a file
    fd = os.open(str(f), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write((saved["cert"] + saved["priv"]).encode())
        cx.load_cert_chain(str(f))
    finally:
        f.unlink()
    return cx
