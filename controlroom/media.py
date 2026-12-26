"""Video files: store what you pick, read its real specs (no ffmpeg needed), check them per platform."""
import hashlib
import os
import re
import struct
import time
import uuid

from . import paths

MAX_BYTES = 4 * 1024 ** 3


def _boxes(b, start, end):
    p = start
    while p + 8 <= end:
        size, kind = struct.unpack(">I4s", b[p:p + 8])
        head = 8
        if size == 1:
            if p + 16 > end:
                return
            size, head = struct.unpack(">Q", b[p + 8:p + 16])[0], 16
        elif size == 0:
            size = end - p
        if size < head:
            return
        yield kind.decode("latin-1"), p + head, min(p + size, end), p + size
        p += size


def _parse_moov(b, s, e):
    out = {"vcodec": None, "acodec": None}
    for kind, a, z, _ in _boxes(b, s, e):
        if kind == "mvhd":
            v = b[a]
            scale, dur = struct.unpack(">IQ", b[a + 20:a + 32]) if v else struct.unpack(">II", b[a + 12:a + 20])
            out["duration_s"] = round(dur / scale, 2) if scale else None
        elif kind == "trak":
            t = {}
            for k2, a2, z2, _ in _boxes(b, a, z):
                if k2 == "tkhd":
                    w, h = struct.unpack(">II", b[z2 - 8:z2])
                    m = struct.unpack(">9i", b[z2 - 44:z2 - 8])
                    t["w"], t["h"] = w >> 16, h >> 16
                    if m[0] == 0 and m[1] != 0:            # phone clips are often stored sideways
                        t["w"], t["h"] = t["h"], t["w"]
                elif k2 == "mdia":
                    for k3, a3, z3, _ in _boxes(b, a2, z2):
                        if k3 == "hdlr":
                            t["type"] = b[a3 + 8:a3 + 12].decode("latin-1")
                        elif k3 == "mdhd":
                            t["scale"], t["dur"] = (struct.unpack(">IQ", b[a3 + 20:a3 + 32]) if b[a3]
                                                    else struct.unpack(">II", b[a3 + 12:a3 + 20]))
                        elif k3 == "minf":
                            for k4, a4, z4, _ in _boxes(b, a3, z3):
                                if k4 != "stbl":
                                    continue
                                for k5, a5, z5, _ in _boxes(b, a4, z4):
                                    if k5 == "stsd" and z5 - a5 >= 16:
                                        t["codec"] = b[a5 + 12:a5 + 16].decode("latin-1")
                                        if z5 - a5 >= 44:
                                            t["rate"] = struct.unpack(">I", b[a5 + 40:a5 + 44])[0] >> 16
                                    elif k5 == "stsz" and z5 - a5 >= 12:
                                        t["samples"] = struct.unpack(">I", b[a5 + 8:a5 + 12])[0]
            if t.get("type") == "vide":
                out.update(width=t.get("w"), height=t.get("h"), vcodec=t.get("codec"))
                if t.get("samples") and t.get("dur") and t.get("scale"):
                    out["fps"] = round(t["samples"] * t["scale"] / t["dur"], 2)
            elif t.get("type") == "soun":
                out.update(acodec=t.get("codec"), audio_rate=t.get("rate"))
    return out


def probe_bytes(b):
    for kind, a, z, _ in _boxes(b, 0, len(b)):
        if kind == "moov":
            try:
                return _parse_moov(b, a, z)
            except (struct.error, IndexError):
                return {}
    return {}


def probe(path):
    """Duration, size, codecs, frame rate, and whether the index sits at the front."""
    size, info, pos = os.path.getsize(path), {}, 0
    with open(path, "rb") as f:
        seen_data = False
        while pos + 8 <= size:
            f.seek(pos)
            h = f.read(16)
            n, kind = struct.unpack(">I4s", h[:8])
            head = 8
            if n == 1 and len(h) == 16:
                n, head = struct.unpack(">Q", h[8:16])[0], 16
            elif n == 0:
                n = size - pos
            if n < head:
                break
            if kind == b"mdat":
                seen_data = True
            if kind == b"moov" and n < 200 * 1024 * 1024:
                f.seek(pos + head)
                body = f.read(n - head)
                try:
                    info = _parse_moov(body, 0, len(body))
                except (struct.error, IndexError):
                    info = {}
                info["index_first"] = not seen_data
                break
            pos += n
    info["size"] = size
    return info


def save_stream(db, name, stream, length):
    """Copy an upload from the browser to disk, hashing on the way."""
    if length <= 0 or length > MAX_BYTES:
        raise ValueError("Pick a video file under 4 GB.")
    name = re.sub(r"[\x00-\x1f<>:\"/\\|?*]", "_", os.path.basename(name or "video.mp4"))[:120] or "video.mp4"
    if not name.lower().endswith((".mp4", ".mov", ".m4v")):
        raise ValueError("Use an MP4 or MOV file. That's what both platforms take.")
    mid = uuid.uuid4().hex[:16]
    path = paths.sub("media") / (mid + os.path.splitext(name)[1].lower())
    h, left = hashlib.sha256(), length
    try:
        with open(path, "wb") as f:
            while left:
                chunk = stream.read(min(1 << 20, left))
                if not chunk:
                    raise ValueError("The file didn't arrive whole. Add it again.")
                h.update(chunk)
                f.write(chunk)
                left -= len(chunk)
        info = probe(path)
        if not info.get("vcodec"):
            raise ValueError("That file has no video this app can read. Export it as an MP4 and add it again.")
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    row = {"id": mid, "name": name, "path": str(path), "size": length, "sha256": h.hexdigest(), "info": info,
           "added_at": time.time()}
    db.upsert("media", row)
    return row


def file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()
