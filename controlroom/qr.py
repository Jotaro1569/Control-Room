"""A small QR code maker for the pairing link: byte mode, error level M, up to 106 characters. Nothing to install."""

# version: (error-correction bytes per block, blocks, data bytes per block, alignment centre)
SIZES = {1: (10, 1, 16, 0), 2: (16, 1, 28, 18), 3: (26, 1, 44, 22), 4: (18, 2, 32, 26), 5: (24, 2, 43, 30), 6: (16, 4, 27, 34)}
EXP, LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    EXP[_i], LOG[_x] = _x, _i
    _x = _x << 1 ^ (0x11D if _x & 128 else 0)
for _i in range(255, 512):
    EXP[_i] = EXP[_i - 255]
MASKS = [lambda r, c: (r + c) % 2, lambda r, c: r % 2, lambda r, c: c % 3, lambda r, c: (r + c) % 3,
         lambda r, c: (r // 2 + c // 3) % 2, lambda r, c: r * c % 2 + r * c % 3, lambda r, c: (r * c % 2 + r * c % 3) % 2,
         lambda r, c: ((r + c) % 2 + r * c % 3) % 2]


def _ecc(data, n):
    gen = [1]
    for i in range(n):
        gen = [(gen[j] if j < len(gen) else 0) ^ (EXP[LOG[gen[j - 1]] + i] if j and gen[j - 1] else 0) for j in range(len(gen) + 1)]
    rem = list(data) + [0] * n
    for i in range(len(data)):
        if rem[i]:
            for j, g in enumerate(gen):
                rem[i + j] ^= EXP[LOG[rem[i]] + LOG[g]] if j else 0
            rem[i] = 0
    return rem[len(data):]


def _codewords(raw, ver):
    n, blocks, size, _ = SIZES[ver]
    room = blocks * size
    bits = "0100" + format(len(raw), "08b") + "".join(format(b, "08b") for b in raw)
    bits += "0" * min(4, room * 8 - len(bits))
    bits += "0" * (-len(bits) % 8)
    words = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    words += [0xEC, 0x11] * room
    parts = [words[i * size:(i + 1) * size] for i in range(blocks)]
    checks = [_ecc(p, n) for p in parts]
    return [p[i] for i in range(size) for p in parts] + [c[i] for i in range(n) for c in checks]


def _format(mask):
    v = mask                       # level M is 00
    r = v << 10
    for i in range(14, 9, -1):
        if r >> i & 1:
            r ^= 0x537 << (i - 10)
    return (v << 10 | r) ^ 0x5412


def _cost(m):
    n, cost = len(m), 0
    for rows in (m, list(zip(*m))):
        for row in rows:
            s = "".join("1" if x else "0" for x in row)
            run = 1
            for a, b in zip(s, s[1:] + "x"):
                if a == b:
                    run += 1
                else:
                    cost += run - 2 if run >= 5 else 0
                    run = 1
            cost += 40 * (s.count("10111010000") + s.count("00001011101"))
    cost += 3 * sum(m[r][c] == m[r + 1][c] == m[r][c + 1] == m[r + 1][c + 1] for r in range(n - 1) for c in range(n - 1))
    return cost + 10 * int(abs(sum(map(sum, m)) * 100 / n / n - 50) // 5)


def make(text):
    """Rows of 0 and 1. Leave four blank squares around it when drawing."""
    raw = text.encode("utf-8")
    ver = next((v for v, (_, b, d, _a) in SIZES.items() if len(raw) <= b * d - 2), None)
    if not ver:
        raise ValueError("too long for a QR code")
    n, align = 17 + 4 * ver, SIZES[ver][3]
    base = [[None] * n for _ in range(n)]
    for r0, c0 in ((0, 0), (0, n - 7), (n - 7, 0)):
        for r in range(-1, 8):
            for c in range(-1, 8):
                if 0 <= r0 + r < n and 0 <= c0 + c < n:
                    ring = max(abs(r - 3), abs(c - 3))
                    base[r0 + r][c0 + c] = int(ring != 2 and ring != 4)
    if align:
        for r in range(-2, 3):
            for c in range(-2, 3):
                base[align + r][align + c] = int(max(abs(r), abs(c)) != 1)
    for i in range(8, n - 8):
        base[6][i] = base[i][6] = int(i % 2 == 0)
    spots = [[(8, i if i < 6 else i + 1) if i < 8 else (14 - i if i > 8 else 7, 8) for i in range(15)],
             [(n - 1 - i, 8) if i < 7 else (8, n - 15 + i) for i in range(15)]]
    for r, c in spots[0] + spots[1]:
        base[r][c] = 0
    base[n - 8][8] = 1
    bits = "".join(format(w, "08b") for w in _codewords(raw, ver)) + "0" * 7
    order, up = [], True
    for c in range(n - 1, 0, -2):
        c -= c <= 6
        for r in (range(n - 1, -1, -1) if up else range(n)):
            order += [(r, x) for x in (c, c - 1) if base[r][x] is None]
        up = not up
    best = None
    for k, rule in enumerate(MASKS):
        m = [row[:] for row in base]
        for (r, c), b in zip(order, bits):
            m[r][c] = int(b) ^ int(rule(r, c) == 0)
        f = _format(k)
        for spot in spots:
            for i, (r, c) in enumerate(spot):
                m[r][c] = f >> (14 - i) & 1
        cost = _cost(m)
        if best is None or cost < best[0]:
            best = (cost, m)
    return best[1]
