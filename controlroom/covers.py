"""Covers for the invented sample videos. Drawn here as small lit scenes, so the app ships no stock pictures."""
import math

DEFS = ('<radialGradient id="k" cx=".3" cy=".18" r="1"><stop stop-color="%s"/><stop offset=".55" stop-color="%s"/><stop offset="1" stop-color="%s"/></radialGradient>'
        '<linearGradient id="m" x2=".9" y2="1"><stop stop-color="#fff"/><stop offset=".22" stop-color="#b9bcc2"/><stop offset=".55" stop-color="#4a4d55"/><stop offset=".8" stop-color="#8e929b"/><stop offset="1" stop-color="#1c1d21"/></linearGradient>'
        '<linearGradient id="d" x2=".7" y2="1"><stop stop-color="#5a5d66"/><stop offset=".3" stop-color="#26282d"/><stop offset="1" stop-color="#0a0a0c"/></linearGradient>'
        '<radialGradient id="v" cy=".45" r=".75"><stop offset=".55" stop-opacity="0"/><stop offset="1" stop-opacity=".7"/></radialGradient>'
        '<filter id="b" x="-50%%" y="-50%%" width="200%%" height="200%%"><feGaussianBlur stdDeviation="9"/></filter><filter id="c" x="-50%%" y="-50%%" width="200%%" height="200%%"><feGaussianBlur stdDeviation="2.2"/></filter>'
        '<filter id="g"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="4"/><feColorMatrix values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .55 -.2"/></filter>')


def scene(a, b, c, body, defs=""):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 320"><defs>%s%s</defs><rect width="180" height="320" fill="url(#k)"/>%s'
            '<rect width="180" height="320" fill="url(#v)"/><rect width="180" height="320" filter="url(#g)" opacity=".16"/></svg>' % (DEFS % (a, b, c), defs, body))


def around(n, f):
    return "".join(f(360.0 * i / n, i) for i in range(n))


def pixels():
    s = ""
    for r in range(15):
        for c in range(9):
            on = .25 + .75 * max(0, math.sin(r * .55 + c * .8)) ** 2
            s += "".join('<rect x="%.1f" y="%d" width="5.6" height="19" rx="2.6" fill="%s" opacity="%.2f"/>' % (c * 24 + k * 7.4, r * 24, q, on) for k, q in enumerate(("#ff5648", "#62f09a", "#4d86ff")))
    return scene("#1b2036", "#090b14", "#030305", '<g transform="rotate(-24 90 160) translate(-30 -20) scale(1.15)">%s<g filter="url(#b)" opacity=".6">%s</g></g>' % (s, s))


def key():
    cap = lambda x, y, f, o=1: '<g transform="translate(%d %d)" opacity="%s"><rect x="3" y="7" width="70" height="72" rx="10" fill="#050506"/><rect width="70" height="70" rx="10" fill="url(#d)"/><rect x="8" y="5" width="54" height="52" rx="8" fill="%s"/></g>' % (x, y, o, f)
    s = "".join(cap(x, y, "#2c2f36", .9) for x in (-28, 134) for y in (-10, 70, 150, 230, 310)) + "".join(cap(53, y, "#2c2f36", .9) for y in (-10, 70, 230, 310))
    return scene("#4a5262", "#1a1d24", "#060709", '<g transform="rotate(-9 90 160)">%s<rect x="42" y="142" width="94" height="94" rx="18" fill="#ffb648" filter="url(#b)" opacity=".75"/>%s<path d="M77 178h22M88 168v20M80 194h16" stroke="#3a2200" stroke-width="4"/></g>' % (s, cap(53, 148, "#ffc566")))


def fan():
    bl = around(9, lambda a, i: '<path transform="rotate(%.1f 90 170)" d="M90 170C74 134 82 84 118 60c26 20 26 60-6 92-8 8-14 14-22 18Z" fill="url(#m)" opacity="%s" stroke="#0b0c10" stroke-width="1"/>' % (a, .95 if i % 2 else .78))
    return scene("#7fb6cc", "#1f4a5e", "#071218", '<circle cx="90" cy="170" r="132" fill="#04090c" opacity=".55"/>%s<circle cx="90" cy="170" r="30" fill="url(#d)"/><circle cx="90" cy="170" r="29" fill="none" stroke="#dfe9ee" stroke-opacity=".5"/><path d="M78 164a14 14 0 1 1 4 18M78 164l-3-9M78 164l9-3" fill="none" stroke="#ff7a45" stroke-width="4"/>' % bl)


def barcode():
    w, x, s = (3, 1, 2, 5, 1, 3, 2, 1, 4, 2, 1, 5, 2, 3, 1, 2, 4, 1, 3, 2), 22, ""
    for i, k in enumerate(w):
        s += '<rect x="%.1f" y="74" width="%.1f" height="150" fill="#0d0c0b"/>' % (x, k * 1.75)
        x += k * 1.75 + 2.6
    return scene("#ffffff", "#d8d3ca", "#6b655c", '<g transform="rotate(7 90 160)">%s<path d="M-20 212C40 150 90 178 210 88" stroke="#f7f4ee" stroke-width="9" fill="none"/><path d="M-20 215C40 153 90 181 210 91" stroke="#8d867b" stroke-width="1.6" fill="none"/></g>' % s)


def screws():
    s = ""
    for r in range(6):
        for c in range(4):
            x, y, a = 12 + c * 52 + (r % 2) * 14, 20 + r * 58, (r * 47 + c * 71) % 180
            s += '<circle cx="%d" cy="%d" r="22" fill="#030304" opacity=".6"/><circle cx="%d" cy="%d" r="20" fill="url(#m)"/><circle cx="%d" cy="%d" r="13.5" fill="url(#d)"/><path transform="rotate(%d %d %d)" d="M%d %dh18M%d %dv18" stroke="%s" stroke-width="4.5"/>' % (
                x + 3, y + 5, x, y, x, y, a, x, y, x - 9, y, x, y - 9, "#ff7a45" if (r, c) == (2, 1) else "#050506")
    return scene("#6d7079", "#33353b", "#0d0e10", s)


def files():
    s = ""
    for i in range(6):
        s += '<rect x="%d" y="%d" width="104" height="132" fill="#eef1f4" opacity="%.2f"/>' % (22 + i * 7, 62 + i * 9, .1 + i * .16)
    for i in range(70):
        a, b = (i * 61) % 100 / 100.0, (i * 37) % 100 / 100.0
        s += '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" opacity="%.2f"/>' % (57 + a * 104 + b * 14, 178 + b * 118, 7 - b * 4, 7 - b * 4, "#ffb35c" if i % 6 == 0 else "#eef1f4", 1 - b * .8)
    return scene("#6a4a7e", "#2a1c3d", "#0a0712", s + '<path d="M72 132h70M72 146h54M72 160h62" stroke="#2a1c3d" stroke-width="5"/>')


def battery():
    return scene("#ff8a4c", "#8d2a12", "#1a0603", '<rect x="46" y="70" width="92" height="226" rx="16" fill="#000" opacity=".45" filter="url(#b)"/><rect x="72" y="48" width="36" height="16" rx="4" fill="url(#m)"/><rect x="44" y="62" width="92" height="222" rx="14" fill="url(#d)"/>'
                 '<rect x="44" y="62" width="92" height="60" rx="14" fill="url(#m)"/><rect x="54" y="66" width="9" height="212" rx="4" fill="#fff" opacity=".28"/><path d="M96 140 74 186h16l-8 42 30-54H94l10-34Z" fill="#ffd27a"/><path d="M96 140 74 186h16l-8 42 30-54H94l10-34Z" fill="#ffb03a" filter="url(#b)" opacity=".8"/>')


def drive():
    rings = "".join('<circle cx="84" cy="150" r="%d" fill="none" stroke="#fff" stroke-opacity=".09"/>' % r for r in range(36, 122, 7))
    return scene("#8e97a6", "#30343d", "#090a0d", '<circle cx="84" cy="150" r="124" fill="url(#m)"/><path d="M84 150 40 34a124 124 0 0 1 66-6Z" fill="#fff" opacity=".55" filter="url(#c)"/><path d="M84 150l70 104a124 124 0 0 1-60 20Z" fill="#fff" opacity=".28" filter="url(#c)"/>%s<circle cx="84" cy="150" r="30" fill="url(#d)"/><circle cx="84" cy="150" r="12" fill="url(#m)"/>'
                 '<path d="M168 300 92 184l8-6 82 104Z" fill="#17181c"/><path d="M168 300 92 184l8-6 82 104Z" fill="url(#m)" opacity=".5"/><circle cx="164" cy="290" r="22" fill="url(#d)"/><circle cx="95" cy="181" r="4.5" fill="#ff7a45"/>' % rings)


def charger():
    return scene("#f2f3f5", "#a9adb6", "#3a3d45", '<rect x="42" y="108" width="100" height="112" rx="22" fill="#000" opacity=".4" filter="url(#b)"/><path d="M62 62h12v52H62ZM106 62h12v52h-12Z" fill="url(#m)"/><rect x="38" y="104" width="104" height="112" rx="22" fill="#fafafa"/><rect x="38" y="104" width="104" height="112" rx="22" fill="url(#h)"/><rect x="80" y="214" width="20" height="28" rx="4" fill="#d6d8dd"/><path d="M90 240c0 60 60 30 70 90" stroke="#e9ebee" stroke-width="11" fill="none"/>',
                 '<radialGradient id="h" cy=".62" r=".6"><stop stop-color="#ff4a1c"/><stop offset=".45" stop-color="#ff8a3c" stop-opacity=".75"/><stop offset="1" stop-color="#ffc08a" stop-opacity="0"/></radialGradient>')


def chip():
    s = "".join('<path d="M%d 0v96M%d 224v96" stroke="#d9a441" stroke-width="3" opacity=".75"/>' % (x, x) for x in range(38, 150, 9)) + "".join('<path d="M0 %dh36M144 %dh36" stroke="#d9a441" stroke-width="3" opacity=".75"/>' % (y, y) for y in range(104, 224, 9))
    cells = "".join('<rect x="%d" y="%d" width="%d" height="%d" fill="%s" opacity="%.2f"/>' % (60 + (i * 13) % 58, 124 + (i * 29) % 68, 5 + i % 9, 4 + i % 11, ("#77e0ff", "#b58cff", "#ffd37a")[i % 3], .25 + (i % 5) * .13) for i in range(46))
    return scene("#2f6b52", "#123527", "#04100b", s + '<rect x="32" y="92" width="116" height="136" rx="6" fill="url(#d)"/><rect x="54" y="116" width="72" height="88" fill="#131a2c"/>' + cells + '<path d="M54 116h72v88Z" fill="#fff" opacity=".12"/>')


def router():
    arcs = "".join('<path d="M%d %da%d %d 0 0 1 %d 0" fill="none" stroke="#8fc4ff" stroke-width="3" opacity="%.2f"/>' % (90 - r, 128, r, r, 2 * r, .75 - r / 170.0) for r in (22, 42, 62, 82, 102))
    return scene("#23406e", "#0d1a33", "#04070f", arcs + '<path d="M50 236 42 128M130 236l8-108" stroke="#1b1e25" stroke-width="9" stroke-linecap="round"/><path d="M48 236 40 130M132 236l8-106" stroke="#5b6370" stroke-width="2"/><rect x="22" y="222" width="136" height="42" rx="9" fill="url(#d)"/><rect x="22" y="222" width="136" height="2" fill="#fff" opacity=".35"/>'
                 + "".join('<circle cx="%d" cy="245" r="3.2" fill="%s"/><circle cx="%d" cy="245" r="8" fill="%s" filter="url(#c)" opacity=".7"/>' % (x, c, x, c) for x, c in ((52, "#6dff9c"), (68, "#6dff9c"), (84, "#ffb648"), (100, "#6dff9c"))))


def lens():
    s = "".join('<circle cx="90" cy="158" r="%d" fill="%s" stroke="#fff" stroke-opacity="%.2f"/>' % (r, f, o) for r, f, o in ((104, "url(#d)", .25), (90, "#08090c", .12), (78, "url(#d)", .2), (62, "#0b0c14", .3), (46, "#10132a", .25), (30, "#1b1440", .3), (15, "#050409", .4)))
    return scene("#5c5f69", "#1f2026", "#070709", s + around(48, lambda a, i: '<path transform="rotate(%.1f 90 158)" d="M90 56v9" stroke="#c9ccd4" stroke-opacity=".5" stroke-width="2"/>' % a)
                 + '<ellipse cx="66" cy="128" rx="24" ry="13" transform="rotate(-42 66 128)" fill="#8fb4ff" opacity=".5" filter="url(#c)"/><ellipse cx="112" cy="184" rx="15" ry="8" transform="rotate(-42 112 184)" fill="#ff8a5c" opacity=".6" filter="url(#c)"/><circle cx="72" cy="120" r="5" fill="#fff"/>')


def headlight():
    return scene("#7c94a8", "#26323e", "#07090c", '<circle cx="90" cy="150" r="96" fill="#dff1ff" opacity=".55" filter="url(#b)"/><circle cx="90" cy="150" r="58" fill="url(#d)"/><circle cx="90" cy="150" r="49" fill="#f4fbff"/>' + "".join('<path d="M%d 104v92" stroke="#9fbccd" stroke-width="2" opacity=".6"/>' % x for x in range(58, 124, 9))
                 + '<path d="M0 214q60-26 120 0t120 0v110H0Z" fill="#dfe8ee" opacity=".22" filter="url(#b)"/><path d="M12 104q30-42 78-42t78 42" fill="none" stroke="url(#m)" stroke-width="9"/>')


def disc():
    h = around(16, lambda a, i: '<circle transform="rotate(%.1f 90 160)" cx="90" cy="%d" r="5" fill="#0a0a0c"/>' % (a, 76 if i % 2 else 92))
    return scene("#a35a2a", "#41200f", "#0d0603", '<circle cx="90" cy="160" r="102" fill="url(#m)"/><circle cx="90" cy="160" r="56" fill="#160b06"/>%s%s<circle cx="90" cy="160" r="20" fill="url(#m)"/><path d="M126 60c34 14 52 42 58 74l-30 8c-6-24-18-40-40-52Z" fill="#c62f16"/><path d="M34 118 22 96M42 206l-20 14" stroke="#ffcf9a" stroke-width="3"/>' % (h, around(5, lambda a, i: '<path transform="rotate(%.1f 90 160)" d="M84 142 78 104h24l-6 38Z" fill="url(#d)"/>' % a)))


def road(top, mid, low, sun=None, fog=.8):
    return scene(top, mid, low, ('<circle cx="%d" cy="%d" r="%d" fill="%s"/><circle cx="%d" cy="%d" r="%d" fill="%s" filter="url(#b)" opacity=".8"/>' % (sun[:4] * 2) if sun else "")
                 + '<path d="M0 176q40-22 80-8t100-12v164H0Z" fill="#000" opacity=".45"/><path d="M84 172h12l84 150H0Z" fill="#17181b"/>' + "".join('<path d="M%.1f %.1fh%.1fl%.1f %.1fh-%.1fZ" fill="#f3efe4" opacity=".9"/>' % (90 - w / 2, y, w, w * .12, h, w * 1.24) for y, w, h in ((180, 1.6, 6), (194, 2.6, 11), (216, 4.4, 18), (250, 7.5, 30), (300, 12, 40)))
                 + '<rect y="132" width="180" height="74" fill="%s" opacity="%s" filter="url(#b)"/>' % (top, fog))


def chain():
    s = ""
    for i in range(8):
        x, y = -6 + i * 27, 26 + i * 40
        s += '<g transform="translate(%d %d) rotate(56)"><rect x="-6" y="-15" width="60" height="30" rx="15" fill="url(#%s)" stroke="#08080a"/><circle cx="9" r="8" fill="#0b0b0d"/><circle cx="39" r="8" fill="#0b0b0d"/><circle cx="9" r="4.5" fill="url(#m)"/><circle cx="39" r="4.5" fill="url(#m)"/></g>' % (x, y, "m" if i % 2 else "d")
    return scene("#d9a62e", "#6d4a0c", "#140d02", '<g transform="translate(-8 8)" opacity=".5" filter="url(#b)">%s</g>%s' % (s, s))


def exhaust():
    return scene("#5e6470", "#22252c", "#070809", '<ellipse cx="96" cy="166" rx="86" ry="92" fill="url(#m)"/><ellipse cx="90" cy="160" rx="72" ry="78" fill="url(#d)"/><ellipse cx="90" cy="160" rx="52" ry="57" fill="#050505"/><ellipse cx="90" cy="172" rx="38" ry="40" fill="#ff5a1c" filter="url(#b)" opacity=".75"/><ellipse cx="90" cy="178" rx="20" ry="20" fill="#ffd08a" filter="url(#b)"/>'
                 + around(22, lambda a, i: '<path transform="rotate(%.1f 90 160)" d="M90 88v8" stroke="#c9b08a" stroke-width="3" opacity=".6"/>' % a))


def rain():
    s = "".join('<g transform="translate(%d %d) scale(%.2f)"><ellipse cx="1.500" cy="3" rx="9" ry="12" fill="#000" opacity=".45"/><ellipse rx="9" ry="12" fill="#9fc6d6" opacity=".55"/><ellipse cx="-2.500" cy="-5" rx="3" ry="4" fill="#fff"/><path d="M-6 5a7 8 0 0 0 12 0" stroke="#ff9a5c" stroke-width="1.800" fill="none"/></g>' % ((i * 67) % 180, (i * 113) % 320, .35 + (i * 31 % 10) / 9.0) for i in range(46))
    return scene("#4f7f8c", "#183640", "#050d10", '<circle cx="54" cy="96" r="30" fill="#ff7a3c" filter="url(#b)"/><circle cx="132" cy="196" r="22" fill="#ffd27a" filter="url(#b)"/>' + s)


def gears():
    def cog(x, y, r, n, f):
        return '<g>%s<circle cx="%d" cy="%d" r="%d" fill="url(#%s)"/><circle cx="%d" cy="%d" r="%.1f" fill="#0a0a0b"/><circle cx="%d" cy="%d" r="%.1f" fill="url(#m)"/></g>' % (
            around(n, lambda a, i: '<rect transform="rotate(%.1f %d %d)" x="%.1f" y="%d" width="%.1f" height="16" rx="2" fill="url(#%s)"/>' % (a, x, y, x - r * .13, y - r - 11, r * .26, f)), x, y, r, f, x, y, r * .62, x, y, r * .4)
    return scene("#b9372a", "#4c120c", "#120303", cog(44, 96, 66, 18, "d") + cog(134, 206, 58, 16, "m") + cog(40, 276, 38, 12, "d"))


TECH = [pixels, key, fan, barcode, screws, files, battery, drive, charger, chip, router, lens]
RIDE = [headlight, disc, lambda: road("#c3ccd2", "#7d8992", "#2b3036", None, .95), chain, lambda: road("#ffb066", "#c2512e", "#200a10", (90, 150, 30, "#ffe6b0"), .35), exhaust, rain, gears]
