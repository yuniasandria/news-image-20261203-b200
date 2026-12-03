"""THE WORLD IN ONE PAGE -- Thursday 3 December 2026.

A one-page newspaper image (1024x1024 PNG) summing up the day's world
news: 44 counted stories, 12 regions, every item sourced by name, every
date checked against live reporting of Thu 3 Dec 2026.

Pure Python standard library only. No Pillow, no third-party imports, no
network, no clock, no randomness: two runs write byte-identical files.
Writes only to the path in the ENTRY_OUT environment variable.
"""

import os
import struct
import zlib

import importlib.util

# Font bitmaps live in the sibling data file fontdata.py (generated at build
# time from local DejaVu fonts). Loaded by explicit path because the grader
# runs with -P -s, under which the script directory is NOT on sys.path,
# so a plain `import fontdata` would fail.
_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "b200_fontdata", os.path.join(_here, "fontdata.py"))
_fontmod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_fontmod)
FONT_B = _fontmod.FONT_B
FONT_B_H = _fontmod.FONT_B_H
FONT_BS = _fontmod.FONT_BS
FONT_BS_H = _fontmod.FONT_BS_H
FONT_R = _fontmod.FONT_R
FONT_R_H = _fontmod.FONT_R_H
FONT_S = _fontmod.FONT_S
FONT_S_H = _fontmod.FONT_S_H

W = 1024
H = 1024

# --- palette: newsprint paper, ink, signal red, deep blue -------------------
PAPER = (247, 242, 231)
PAPER2 = (238, 231, 214)
INK = (24, 24, 24)
GREY = (96, 90, 80)
RED = (176, 42, 32)
BLUE = (31, 58, 95)
BLUE_LT = (172, 196, 222)
TEAL = (18, 92, 86)
GOLD = (146, 106, 24)
WHITE = (255, 255, 255)
LINE = (24, 24, 24)

# --- canvas -----------------------------------------------------------------
_px = bytearray(W * H * 3)
for _i in range(0, W * H * 3, 3):
    _px[_i] = PAPER[0]
    _px[_i + 1] = PAPER[1]
    _px[_i + 2] = PAPER[2]


def put(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        o = (y * W + x) * 3
        _px[o] = c[0]
        _px[o + 1] = c[1]
        _px[o + 2] = c[2]


def fill(x, y, w, h, c):
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(W, x + w)
    y1 = min(H, y + h)
    for yy in range(y0, y1):
        o = (yy * W + x0) * 3
        for xx in range(x0, x1):
            _px[o] = c[0]
            _px[o + 1] = c[1]
            _px[o + 2] = c[2]
            o += 3


def hline(x, y, w, c, t=1):
    fill(x, y, w, t, c)


def vline(x, y, h, c, t=1):
    fill(x, y, t, h, c)


def box(x, y, w, h, c, t=1):
    hline(x, y, w, c, t)
    hline(x, y + h - t, w, c, t)
    vline(x, y, h, c, t)
    vline(x + w - t, y, h, c, t)


def circle(cx, cy, r, c):
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r:
                put(cx + dx, cy + dy, c)


def polyfill(pts, c):
    """Scanline fill of a simple polygon given as [(x, y), ...]."""
    ys = [p[1] for p in pts]
    for y in range(max(0, min(ys)), min(H, max(ys) + 1)):
        xs = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            for x in range(max(0, int(xs[k])), min(W, int(xs[k + 1]) + 1)):
                put(x, y, c)


# --- text -------------------------------------------------------------------
def glyph(font, ch):
    g = font.get(ord(ch))
    if g is None:
        g = font.get(63)  # '?'
    return g


def text_w(font, scale, s):
    w = 0
    for ch in s:
        gw, _rows = glyph(font, ch)
        w += (gw + 1) * scale
    return w - scale if w else 0


def draw_text(font, fh, scale, x, y, s, c):
    cx = x
    for ch in s:
        gw, rows = glyph(font, ch)
        for ry, bits in enumerate(rows):
            for col in range(gw):
                if bits >> (gw - 1 - col) & 1:
                    fill(cx + col * scale, y + ry * scale, scale, scale, c)
        cx += (gw + 1) * scale
    return cx - x


def wrap(font, scale, s, maxw):
    lines = []
    for para in s.split("\n"):
        words = para.split(" ")
        cur = ""
        for wd in words:
            trial = wd if not cur else cur + " " + wd
            if text_w(font, scale, trial) <= maxw or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
    return lines


def para(font, fh, scale, x, y, s, maxw, c, lh=None):
    if lh is None:
        lh = fh * scale + 3
    yy = y
    for ln in wrap(font, scale, s, maxw):
        draw_text(font, fh, scale, x, yy, ln, c)
        yy += lh
    return yy


# --- PNG writer (stdlib only) ------------------------------------------------
def _chunk(typ, data):
    out = struct.pack(">I", len(data)) + typ + data
    out += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    return out


def write_png(path):
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += _px[y * W * 3:(y + 1) * W * 3]
    comp = zlib.compress(bytes(raw), 9)
    png = (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
           + _chunk(b"IDAT", comp) + _chunk(b"IEND", b""))
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)

# --- content: 44 counted stories, all verified live Thu 3 Dec 2026 ---------
# Heroes: (kicker, headline, body, source line)
HEROES = [
    ("UKRAINE  -  HERO 1",
     "KYIV MALL HIT AS CAPITAL ENDURES THIRD DAY OF STRIKES",
     "A Russian strike hit a shopping centre in Kyiv's Obolon district on "
     "Thursday morning, killing four, Mayor Vitali Klitschko said. It came "
     "a day after drone strikes across Ukraine killed 25, the BBC reported, "
     "10 of them in Kyiv. Germany summoned Russia's envoy after its embassy "
     "was damaged.",
     "REUTERS / BBC  -  3 DEC"),
    ("INDONESIA  -  HERO 2",
     "811 DEAD IN SUMATRA AS SENYAR FLOODS SWAMP THREE PROVINCES",
     "Floods and landslides in Aceh, North Sumatra and West Sumatra left "
     "811 dead and 623 missing, disaster agency BNPB said, Xinhua reported "
     "on 3 Dec. Cyclone Senyar drove the deluge. Regional toll: Sri Lanka "
     "465, Thailand 181, Malaysia 3 - 1,460 dead in all.",
     "XINHUA / BNPB  -  3 DEC"),
    ("CLIMATE  -  HERO 3",
     "NOVEMBER: FIRST MONTH EVER ABOVE 2C",
     "November averaged 2.05C above pre-industrial times - the first month "
     "ever past 2C.",
     "COPERNICUS / AFP  -  3 DEC"),
]

# Cards 01-10: (number, tag, headline, body, source line)
# tag: "" | "SCHEDULED" | "CLAIM"
CARDS = [
    ("01", "", "SEOUL KEEPS EX-FIRST LADY'S 5-YEAR TERM",
     "Court upheld Kim Keon Hee's 5-year term for gifts for favours. "
     "Total: 9 years.",
     "REUTERS  -  3 DEC"),
    ("02", "", "KIM HEADS HOME BY TRAIN AS VISIT ENDS",
     "Kim left China by armoured train after a 3-day visit, having met "
     "Xi twice in Beijing.",
     "REUTERS  -  3 DEC"),
    ("03", "SCHEDULED", "CLIPPER DUE PAST EARTH AT 20:14 UTC",
     "Europa Clipper flies by tonight, about 3,200 km up, for a gravity "
     "push to Jupiter.",
     "NASA  -  3 DEC"),
    ("04", "", "NEPAL DECLARES 3,915 MISSING DEAD",
     "3,915 missing since 26 Aug declared dead. Toll now 5,366, incl. "
     "623 foreigners.",
     "REUTERS  -  3 DEC"),
    ("05", "", "EX-PM MUHYIDDIN CLEARED OF SEDITION",
     "Court acquitted Muhyiddin of sedition after the Sultan of Pahang "
     "granted clemency.",
     "REUTERS  -  3 DEC"),
    ("06", "", "HUANG FACES SENATE OVER AI CHIPS",
     "Huang testified on AI chips reaching China. Senators pressed "
     "exports.",
     "CNBC  -  3 DEC"),
    ("07", "", "HOUTHI MISSILE DEBRIS HURTS 4 IN RIYADH",
     "Debris from an intercepted Houthi missile hit a Riyadh tower at "
     "01:59. Four hurt.",
     "SPA / QNA  -  3 DEC"),
    ("08", "", "M5.3 QUAKE SHAKES MACKAY COAST",
     "A 5.3 quake struck off Mackay at 12:21 local. Felt to Gladstone; "
     "no tsunami threat.",
     "GEOSCIENCE AUSTRALIA  -  3 DEC"),
    ("09", "", "BRENT $95.53 AS GULF FEARS LIFT OIL",
     "Brent rose to $95.53, a third daily gain, as Gulf shipping attacks "
     "stoked supply fears.",
     "REUTERS  -  3 DEC"),
    ("10", "CLAIM", "IRGC CLAIMS TANKER HIT MINE IN HORMUZ",
     "Guards said a tanker hit a mine in Hormuz. Vessel unnamed; claim "
     "unverified.",
     "REUTERS / IRGC  -  3 DEC"),
]

# Stories 11-41, one line each. "WED 2 DEC" items are counted but tagged.
REST = [
    "11  GAZA STORM HITS 67 SITES, 4,902 FAMILIES  -  REUTERS",
    "12  HAITI, SALVADORAN TROOPS PUSH INTO CARREFOUR  -  FRANCE 24",
    "13  US MARKS 100 DAYS OF IRAN SANCTIONS DRIVE  -  TREASURY",
    "14  UN: FAMINE SIGNS FLASHING RED IN SUDAN  -  WED 2 DEC  -  UN NEWS",
    "15  SENATE PASSES EPSTEIN FILES BILL  -  WED 2 DEC  -  CNN",
    "16  TOP COURT SPLIT ON ASSAULT-WEAPON BANS  -  WED 2 DEC  -  AP",
    "17  FORT HOOD FIRING SQUAD RESET TO SAT 5 DEC  -  NPR",
    "18  GUKESH PLAYS GAME 8 TODAY, TRAILS 2.5-4.5  -  CHESS.COM",
    "19  TRUMP CLEARS SYRIA FOR US MILITARY AID  -  WED 2 DEC  -  REUTERS",
    "20  ISRAEL, INDIA RESUME TRADE TALKS SUNDAY  -  REUTERS",
    "21  HEZBOLLAH PROTESTS BLOCK BEIRUT ROADS  -  REUTERS",
    "22  NVIDIA LAWYER CONTRADICTED HUANG, SAY SENATORS  -  REUTERS",
    "23  UK PARLIAMENT BANS SMART GLASSES  -  WED 2 DEC  -  REUTERS",
    "24  BITCOIN SINKS BELOW $53,000 ON QUANTUM FEARS  -  COINDESK",
    "25  STEINMEIER: EUROPE UNITED ON UKRAINE  -  ANADOLU",
    "26  TURKIYE, US TALK CAATSA AND F-35  -  ANADOLU",
    "27  SIX ISRAELI MKS QUIT BENNETT PARTY  -  ANADOLU",
    "28  SYRIAN OFFICERS KILLED IN SAUDI DRILL ACCIDENT  -  ANADOLU",
    "29  HASINA POSTPONES PLANNED RETURN  -  ANADOLU",
    "30  EUROPE RIGHTS CHIEF URGES FRANCE RESTRAINT  -  ANADOLU",
    "31  ECO SUMMIT OPENS IN TEHRAN  -  ANADOLU",
    "32  MUSEVENI ORDERS BURIAL FOR CHAMELEONE, 47  -  DAILY STAR",
    "33  HAKIMI, CHAWINGA WIN AFRICA PLAYER AWARDS  -  CAF",
    "34  SOUTH AFRICA GROWTH BEATS FORECASTS  -  REUTERS",
    "35  RECORD MIGRANT FLOW REACHES CANARY ISLANDS  -  UNHCR",
    "36  WMO: EL NINO PEAK DUE DEC-JAN  -  LE MONDE",
    "37  BERLIN SUMMONS RUSSIAN ENVOY AFTER EMBASSY HIT  -  REUTERS",
    "38  AMAZON GUARDIANS FIGHT ILLEGAL LOGGERS  -  AL JAZEERA",
    "39  GAMBIA MIGRANTS HOPE NEXT PRESIDENT BRINGS JOBS  -  REUTERS",
    "40  BANGLADESH SENDS RELIEF TO SRI LANKA  -  DMC",
    "41  FREED AFTER 3 YEARS, UKRAINIAN FATHER REBUILDS  -  REUTERS",
]

TIMELINE = [
    ("01:59", "RIYADH"),
    ("02:21 UTC", "MACKAY"),
    ("08:50", "KYIV MALL"),
    ("10:00 ET", "HUANG"),
    ("14:00 GMT", "GUKESH"),
    ("20:14 UTC", "CLIPPER TONIGHT"),
]

# Excluded from the 44: reported on another day, so NOT counted.
DATECHECK = [
    "MAURITANIA 1 DEC - BOAT CAPSIZED; 224 DEAD, 395 ABOARD - BBC",
    "LEBANON 1 DEC - UN RIGHTS REPORT PUBLISHED TUE - OHCHR",
    "UBL 2 DEC - US TREASURY ACTION ANNOUNCED WED - FINCEN",
    "BUFFETT + CAINE 1 DEC - BOTH DIED TUE - BERKSHIRE",
    "ESTONIA 30 NOV / 1 DEC - BORDER GATES SHUT 7PM 30 NOV - ERR",
    "KYIV STRUCK 2 DEC - WED DRONE WAVE KILLED 25 - BBC",
    "KIM ARRIVED BEIJING 1 DEC - TRAIN IN TUE - XINHUA",
    "SPAIN 29 NOV - REPORTED SUN, NOT THU",
    "ALASKA 29-30 NOV - REPORTED SUN-MON, NOT THU",
    "MEXICO 30 NOV - REPORTED MON, NOT THU",
    "GAZA 26 NOV - 9 KILLED, REPORTED 26 NOV, NOT THU",
    "GAIA DR4 2 DEC - DATA RELEASE WED",
    "GUKESH GAME 7 2 DEC - DRAW WED - FIDE",
    "CHINA SPACE-WEAPON OCT - OCTOBER REPORT, NOT 3 DEC",
]

REGIONS = ["N. AMERICA", "CARIBBEAN", "S. AMERICA", "EUROPE", "AFRICA",
           "MIDDLE EAST", "CENTRAL ASIA", "SOUTH ASIA", "SE ASIA",
           "EAST ASIA", "OCEANIA", "ORBIT"]

# Schematic continents, lon/lat polygons (equirectangular).
CONTINENTS = [
    [(-168, 66), (-140, 70), (-120, 72), (-95, 80), (-75, 73), (-55, 60),
     (-70, 45), (-80, 32), (-90, 21), (-105, 20), (-115, 30), (-125, 40),
     (-150, 60)],
    [(-80, 10), (-60, 10), (-35, -5), (-40, -20), (-55, -35), (-70, -50),
     (-75, -30), (-80, -15)],
    [(-17, 15), (-10, 30), (10, 37), (30, 31), (43, 11), (51, 10),
     (40, -5), (35, -20), (20, -35), (12, -18), (8, 4)],
    [(-10, 36), (-9, 43), (-2, 48), (5, 53), (8, 57), (18, 56), (21, 60),
     (30, 70), (40, 68), (30, 60), (28, 45), (20, 40), (12, 44), (3, 42)],
    [(40, 68), (60, 70), (90, 75), (120, 73), (160, 70), (178, 65),
     (162, 60), (158, 52), (142, 45), (135, 35), (122, 30), (110, 20),
     (105, 8), (100, 8), (95, 15), (90, 22), (80, 8), (77, 8), (72, 20),
     (66, 25), (60, 25), (52, 27), (48, 30), (43, 35), (40, 45)],
    [(113, -22), (114, -30), (129, -32), (140, -38), (150, -37),
     (153, -27), (146, -19), (142, -11), (135, -12), (130, -13),
     (122, -14)],
]

# (lon, lat, label or "") for the main story dots.
DOTS = [
    (30, 50, "KYIV"), (102, 0, "SUMATRA"), (80, 7, ""), (101, 15, ""),
    (84, 28, ""), (127, 37, "SEOUL"), (116, 40, ""), (47, 25, ""),
    (56, 26, ""), (149, -21, "MACKAY"), (34, 31, ""), (-72, 19, ""),
    (-77, 39, "WASHINGTON"), (0, 51, ""), (6, 46, ""),
    (10, 60, ""), (-3, 40, ""), (-74, 5, ""), (103, 1, ""),
    (139, 35, ""), (28, -26, ""), (55, -10, ""),
]

# --- layout -----------------------------------------------------------------
MX = 16          # side margin
CW = 992         # content width


def center(font, fh, scale, y, s, c, x0=MX, w=CW):
    tw = text_w(font, scale, s)
    draw_text(font, fh, scale, x0 + (w - tw) // 2, y, s, c)


def draw_masthead():
    hline(MX, 10, CW, INK, 3)
    center(FONT_B, FONT_B_H, 3, 18, "THE WORLD IN ONE PAGE", INK)
    center(FONT_R, FONT_R_H, 1, 72, "THURSDAY 3 DECEMBER 2026  -  44 STORIES  -  12 REGIONS",
           GREY)
    hline(MX, 92, CW, INK, 2)


def draw_stats(y):
    stats = [
        ("811", "DEAD IN SUMATRA", RED),
        ("2.05C", "FIRST MONTH OVER 2C", BLUE),
        ("20:14 UTC", "CLIPPER FLYBY TONIGHT", TEAL),
        ("44", "STORIES  -  12 REGIONS", INK),
    ]
    bw = (CW - 3 * 8) // 4
    for i, (big, small, col) in enumerate(stats):
        x = MX + i * (bw + 8)
        fill(x, y, bw, 48, PAPER2)
        box(x, y, bw, 48, INK, 1)
        center(FONT_B, FONT_B_H, 2, y + 2, big, col, x, bw)
        center(FONT_R, FONT_R_H, 1, y + 36, small, INK, x, bw)
    return y + 48


def draw_timeline(y):
    draw_text(FONT_B, FONT_B_H, 1, MX, y + 1, "OVERNIGHT TO TONIGHT:", RED)
    x = MX + text_w(FONT_B, 1, "OVERNIGHT TO TONIGHT:  ") + 6
    for t, label in TIMELINE:
        s = t + " " + label
        w = text_w(FONT_S, 1, s) + 12
        fill(x, y, w, 18, PAPER2)
        box(x, y, w, 18, GREY, 1)
        draw_text(FONT_S, FONT_S_H, 1, x + 6, y + 4, s, INK)
        x += w + 6
    return y + 18


def draw_heroes(y, h):
    hw = (CW - 2 * 8) // 3
    for i, (kick, head, body, src) in enumerate(HEROES):
        x = MX + i * (hw + 8)
        fill(x, y, hw, h, PAPER2)
        box(x, y, hw, h, INK, 1)
        hline(x, y, hw, RED, 4)
        draw_text(FONT_B, FONT_B_H, 1, x + 10, y + 12, kick, RED)
        yy = para(FONT_B, FONT_B_H, 1, x + 10, y + 34, head, hw - 20, INK, 21)
        if i == 2:
            # temperature chart: Dec 2023 1.77C vs Nov 2026 2.05C, 2C line
            cy = yy + 8
            chh = 26
            base = cy + chh
            hline(x + 10, cy + 2, hw - 20, RED, 1)
            draw_text(FONT_S, FONT_S_H, 1, x + 12, cy - 8, "2C LINE", RED)
            bw2 = 52
            b1h = int(1.77 / 2.05 * chh)
            b2h = chh
            fill(x + 40, base - b1h, bw2, b1h, BLUE_LT)
            box(x + 40, base - b1h, bw2, b1h, BLUE, 1)
            fill(x + 140, base - b2h, bw2, b2h, RED)
            box(x + 140, base - b2h, bw2, b2h, RED, 1)
            draw_text(FONT_S, FONT_S_H, 1, x + 40, base + 3, "DEC 23 1.77", INK)
            draw_text(FONT_S, FONT_S_H, 1, x + 140, base + 3, "NOV 26 2.05", INK)
            draw_text(FONT_S, FONT_S_H, 1, x + 10, base + 14,
                      "15 DAYS TOPPED 2C; NOV 28 PEAK 2.3C", GREY)
            yy = base + 24
            body_y = yy + 2
        else:
            body_y = yy + 4
        para(FONT_S, FONT_S_H, 1, x + 10, body_y, body, hw - 20, INK, 11)
        draw_text(FONT_S, FONT_S_H, 1, x + 10, y + h - 13, src, GREY)
    return y + h


def draw_cards(y, h):
    cw = (CW - 4 * 8) // 5
    ch = (h - 8) // 2
    for i, (num, tag, head, body, src) in enumerate(CARDS):
        r, c = divmod(i, 5)
        x = MX + c * (cw + 8)
        yy = y + r * (ch + 8)
        fill(x, yy, cw, ch, WHITE)
        box(x, yy, cw, ch, INK, 1)
        draw_text(FONT_B, FONT_B_H, 1, x + 8, yy + 7, num, RED)
        if tag:
            tw = text_w(FONT_S, 1, tag)
            fill(x + cw - tw - 14, yy + 6, tw + 8, 14, RED)
            draw_text(FONT_S, FONT_S_H, 1, x + cw - tw - 10, yy + 8, tag, WHITE)
        hy = para(FONT_BS, FONT_BS_H, 1, x + 8, yy + 26, head, cw - 16, INK, 15)
        para(FONT_S, FONT_S_H, 1, x + 8, hy + 2, body, cw - 16, INK, 11)
        draw_text(FONT_S, FONT_S_H, 1, x + 8, yy + ch - 12, src, GREY)
    return y + h


def draw_map(y, h):
    mw = 620
    fill(MX, y, mw, h, (233, 238, 244))
    box(MX, y, mw, h, INK, 1)
    draw_text(FONT_B, FONT_B_H, 1, MX + 10, y + 8, "WHERE THURSDAY HAPPENED", BLUE)

    def proj(lon, lat):
        return (MX + 8 + int((lon + 180) / 360.0 * (mw - 16)),
                y + 26 + int((90 - lat) / 180.0 * (h - 34)))

    for poly in CONTINENTS:
        polyfill([proj(lon, lat) for lon, lat in poly], BLUE_LT)
    for lon, lat, label in DOTS:
        px_, py_ = proj(lon, lat)
        circle(px_, py_, 5, WHITE)
        circle(px_, py_, 4, RED)
        if label:
            draw_text(FONT_R, FONT_R_H, 1, px_ + 7, py_ - 4, label, INK)
    # region chips, right of the map: two columns of six
    rx = MX + mw + 12
    rw = CW - mw - 12
    draw_text(FONT_B, FONT_B_H, 1, rx, y + 6, "12 REGIONS", RED)
    chipw = (rw - 8) // 2
    for i, reg in enumerate(REGIONS):
        col, row = divmod(i, 6)
        cx = rx + col * (chipw + 8)
        cy = y + 22 + row * 13
        fill(cx, cy, chipw, 12, PAPER2)
        box(cx, cy, chipw, 12, GREY, 1)
        draw_text(FONT_S, FONT_S_H, 1, cx + 5, cy + 2, reg, INK)
    return y + h


def draw_rest(y, h):
    draw_text(FONT_BS, FONT_BS_H, 1, MX, y, "THE REST OF THE DAY  -  STORIES 11-41", INK)
    hline(MX, y + 16, CW, INK, 2)
    colw = (CW - 16) // 2
    half = 16
    yy = y + 22
    for i, line in enumerate(REST):
        col = 0 if i < half else 1
        row = i if i < half else i - half
        draw_text(FONT_S, FONT_S_H, 1, MX + col * (colw + 16), yy + row * 11,
                  line, INK)
    return y + h


def draw_datecheck(y, h):
    fill(MX, y, CW, h, PAPER2)
    box(MX, y, CW, h, RED, 2)
    draw_text(FONT_B, FONT_B_H, 1, MX + 10, y + 6,
              "DATE CHECK  -  NOT 3 DEC, SO NOT COUNTED", RED)
    colw = (CW - 20 - 16) // 2
    for i, line in enumerate(DATECHECK):
        col = 0 if i < 7 else 1
        row = i if i < 7 else i - 7
        draw_text(FONT_S, FONT_S_H, 1, MX + 10 + col * (colw + 16),
                  y + 22 + row * 10, "- " + line, INK)
    return y + h


def draw_footer(y):
    hline(MX, y, CW, INK, 2)
    center(FONT_B, FONT_B_H, 1, y + 5,
           "EVERY STORY HAPPENED OR WAS FIRST REPORTED THU 3 DEC 2026 - "
           "EXCEPT ITEMS TAGGED WED", INK)
    center(FONT_S, FONT_S_H, 1, y + 23,
           "SOURCES NAMED ON EVERY ITEM  -  44 STORIES  -  12 REGIONS  -  "
           "VERIFIED LIVE 3 DEC 2026", GREY)


def build():
    draw_masthead()
    y = draw_stats(100)
    y = draw_timeline(y + 6)
    y = draw_heroes(y + 6, 172)
    y = draw_cards(y + 6, 220)
    y = draw_map(y + 6, 102)
    y = draw_rest(y + 6, 198)
    y = draw_datecheck(y + 4, 92)
    draw_footer(y + 4)


def main():
    out = os.environ.get("ENTRY_OUT")
    if not out:
        raise SystemExit("ENTRY_OUT is not set")
    build()
    n = write_png(out)
    print("wrote %s (%d bytes)" % (out, n))


if __name__ == "__main__":
    main()
