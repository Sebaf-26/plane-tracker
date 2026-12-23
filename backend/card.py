"""Foto della notifica: mappa con la scia dell'aereo e i dati del volo (PNG 1080x1350)."""
import asyncio
import io
import math
import os

import httpx
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1350
MAP_H = 850
SS = 2                      # disegno a doppia risoluzione, poi ridotto
TILE = 512                  # tile @2x
FONTS = os.path.join(os.path.dirname(__file__), "fonts")

CARTO_KEY = os.getenv("CARTO_KEY", "")
TILE_URL = "https://a.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png" + (
    f"?key={CARTO_KEY}" if CARTO_KEY else ""
)
ATTRIBUTION = "© OpenStreetMap © CARTO"

# (prefissi, etichetta, colore): stessi colori di specialCallsigns.js nel frontend
CATEGORIES = [
    (("PEGASO", "PGSO", "PELIKA", "PELIC", "INSUB", "GRIFO", "NIKO", "HEMS"), "Elisoccorso 118", "#ff453a"),
    (("VOLP",), "Guardia di Finanza", "#ff9f0a"),
    (("POLI",), "Polizia di Stato", "#3d9dff"),
    (("FIAMMA", "FIAA", "CC"), "Carabinieri", "#f0504a"),
    (("DRAG", "DRG", "VF", "VVF"), "Vigili del Fuoco", "#ff5a3c"),
    (("KOALA", "KLA", "CP", "GABBIA", "GABBN"), "Guardia Costiera", "#30d158"),
    (("ICARO", "RESCUE"), "Aeronautica Militare, SAR", "#64d2ff"),
    (("AMI",), "Aeronautica Militare", "#64d2ff"),
    (("PONY",), "Frecce Tricolori", "#30d158"),
    (("MARINA", "MM"), "Marina Militare", "#5ac8fa"),
]
HELI_CATEGORIES = {"A7", "B1", "B2"}
INK = (24, 10, 8)


def _category(flight):
    f = (flight or "").upper().strip()
    for prefixes, label, color in CATEGORIES:
        for p in prefixes:
            # Sigle di due lettere solo se segue una cifra: CCM, MMA e simili sono voli di linea
            if f.startswith(p) and (len(p) > 2 or f[2:3].isdigit()):
                return label, color
    return "", "#fac123"


def _font(size, bold=True):
    name = "Inter-ExtraBold.ttf" if bold else "Inter-SemiBold.ttf"
    return ImageFont.truetype(os.path.join(FONTS, name), round(size))


def _fit(draw, text, size, max_w, bold=True):
    font = _font(size, bold)
    while size > 24 and draw.textlength(text, font=font) > max_w:
        size -= 4
        font = _font(size, bold)
    return font


def _project(lat, lon):
    """Web Mercator normalizzato: il mondo va da 0 a 1."""
    s = math.sin(math.radians(max(-85.0, min(85.0, lat))))
    return (lon + 180) / 360, 0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)


def _last(points, key):
    return next((p[key] for p in reversed(points) if p.get(key) is not None), None)


def _bearing(a, b):
    la1, la2, dlon = math.radians(a["lat"]), math.radians(b["lat"]), math.radians(b["lon"] - a["lon"])
    y = math.sin(dlon) * math.cos(la2)
    x = math.cos(la1) * math.sin(la2) - math.sin(la1) * math.cos(la2) * math.cos(dlon)
    return math.degrees(math.atan2(y, x)) % 360


def _view(coords):
    """Zoom e angolo in alto a sinistra che contengono tutti i punti."""
    xy = [_project(*c) for c in coords]
    xs, ys = [p[0] for p in xy], [p[1] for p in xy]
    pad = 150
    span = max((max(xs) - min(xs)) / (W - 2 * pad), (max(ys) - min(ys)) / (MAP_H - 2 * pad), 1e-9)
    scale = max(TILE * 2 ** 5, min(1 / span, TILE * 2 ** 12.5))   # pixel per l'intero mondo
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    return scale, cx * scale - W / 2, cy * scale - MAP_H / 2


async def _basemap(scale, left, top, tile_url):
    zoom = max(0, min(18, round(math.log2(scale / TILE))))
    size = scale / 2 ** zoom                       # lato di una tile nella foto
    x0, x1 = int(left // size), int((left + W) // size)
    y0, y1 = int(top // size), int((top + MAP_H) // size)
    n = 2 ** zoom
    canvas = Image.new("RGB", (W, MAP_H), (24, 26, 29))

    async with httpx.AsyncClient(timeout=8) as client:
        async def get(x, y):
            if not 0 <= y < n:
                return None
            try:
                r = await client.get(tile_url.format(z=zoom, x=x % n, y=y),
                                     headers={"User-Agent": "HydraPlanes/1.0"})
                r.raise_for_status()
                return x, y, r.content
            except httpx.HTTPError:
                return None                        # tile mancante: resta lo sfondo scuro
        tiles = await asyncio.gather(*(get(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)))

    for t in filter(None, tiles):
        x, y, raw = t
        px, py = round(x * size - left), round(y * size - top)
        px2, py2 = round((x + 1) * size - left), round((y + 1) * size - top)
        with Image.open(io.BytesIO(raw)) as im:
            canvas.paste(im.convert("RGB").resize((px2 - px, py2 - py), Image.LANCZOS), (px, py))
    # La mappa scura sul telefono si legge poco: schiarisce strade, costa e nomi
    return canvas.point([min(255, round(v * 1.35 + 6)) for v in range(256)] * 3)


def _shape(points, x, y, angle, size):
    a = math.radians(angle)
    return [(x + (px * math.cos(a) - py * math.sin(a)) * size,
             y + (px * math.sin(a) + py * math.cos(a)) * size) for px, py in points]


def _draw_aircraft(d, x, y, track, heli, color):
    """Sagoma vista dall'alto, con il muso verso la rotta."""
    r = 58 * SS
    d.ellipse((x - r, y - r, x + r, y + r), fill=color, outline=(255, 255, 255), width=6 * SS)
    s = 42 * SS
    if heli:
        body = [(0, -.72), (.2, -.58), (.29, -.25), (.24, .12), (.07, .34), (.05, .8),
                (.2, .8), (.2, .92), (-.2, .92), (-.2, .8), (-.05, .8), (-.07, .34),
                (-.24, .12), (-.29, -.25), (-.2, -.58)]
        d.polygon(_shape(body, x, y, track, s), fill=INK)
        for blade in (45, 135):
            w = .055
            d.polygon(_shape([(-w, -.95), (w, -.95), (w, .95), (-w, .95)],
                             *_shape([(0, -.14)], x, y, track, s)[0], track + blade, s), fill=INK)
    else:
        plane = [(0, -1), (.12, -.75), (.13, -.25), (.95, .3), (.95, .48), (.13, .2), (.1, .68),
                 (.36, .88), (.36, 1), (0, .9), (-.36, 1), (-.36, .88), (-.1, .68), (-.13, .2),
                 (-.95, .48), (-.95, .3), (-.13, -.25), (-.12, -.75)]
        d.polygon(_shape(plane, x, y, track, s), fill=INK)


def _draw(base, view, points, receiver, flight, aircraft, distance_km, attribution):
    scale, left, top = view
    label, color = _category(flight)
    rgb = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))

    def px(lat, lon):
        x, y = _project(lat, lon)
        return (x * scale - left) * SS, (y * scale - top) * SS

    layer = Image.new("RGBA", (W * SS, MAP_H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    white = (255, 255, 255)

    if receiver:
        rx, ry = px(*receiver)
        km_px = scale * SS / (40075.017 * math.cos(math.radians(receiver[0])))
        step = next((s for s in (2, 5, 10, 25, 50, 100) if s * km_px > 150 * SS), 200)
        for i in range(1, 7):
            r = step * i * km_px
            d.ellipse((rx - r, ry - r, rx + r, ry + r), outline=(*white, 70), width=2 * SS)
            # Etichetta nel primo punto del cerchio dentro la mappa e lontano dall'aereo
            ax, ay = px(points[-1]["lat"], points[-1]["lon"])
            for deg in (-90, -60, -120, -30, 0, 30, 60, 90, 120, 150, 180, 210):
                lx, ly = rx + r * math.cos(math.radians(deg)), ry + r * math.sin(math.radians(deg))
                if (70 * SS < lx < (W - 70) * SS and 40 * SS < ly < (MAP_H - 50) * SS
                        and math.hypot(lx - ax, ly - ay) > 130 * SS):
                    d.text((lx, ly), f"{step * i} km", font=_font(26 * SS, False), fill=(*white, 215),
                           anchor="mm", stroke_width=5 * SS, stroke_fill=(40, 42, 46, 215))
                    break
        r = 13 * SS
        d.ellipse((rx - r, ry - r, rx + r, ry + r), fill=(250, 193, 35), outline=INK, width=4 * SS)

    trail = [px(p["lat"], p["lon"]) for p in points]
    x, y = trail[-1]
    track = _last(points, "track")
    if track is None:
        track = _bearing(points[0], points[-1]) if len(points) > 1 else 0

    # Fascio davanti al muso: dove sta andando
    cone = Image.new("L", (W * SS // 8, MAP_H * SS // 8), 0)
    cd = ImageDraw.Draw(cone)
    for i in range(24, 0, -1):
        r = i / 24 * 300 * SS / 8
        cx, cy = x / 8, y / 8
        cd.pieslice((cx - r, cy - r, cx + r, cy + r), track - 90 - 13, track - 90 + 13, fill=round(150 * (1 - i / 25)))
    glow = Image.new("RGBA", layer.size, (*rgb, 0))
    glow.putalpha(cone.filter(ImageFilter.GaussianBlur(3)).resize(layer.size, Image.BICUBIC))
    layer = Image.alpha_composite(glow, layer)
    d = ImageDraw.Draw(layer)

    if len(trail) > 1:
        for width, fill in ((20 * SS, (*INK, 255)), (11 * SS, (*rgb, 255))):
            d.line(trail, fill=fill, width=width)
            r = width / 2
            for tx, ty in trail:
                d.ellipse((tx - r, ty - r, tx + r, ty + r), fill=fill)
    category = _last(points, "category")
    heli = category in HELI_CATEGORIES or label == "Elisoccorso 118"
    _draw_aircraft(d, x, y, track, heli, (*rgb, 255))

    img = Image.new("RGB", (W, H), rgb)
    img.paste(base, (0, 0))
    img.paste(layer.resize((W, MAP_H), Image.LANCZOS), (0, 0),
              layer.resize((W, MAP_H), Image.LANCZOS))
    d = ImageDraw.Draw(img)
    d.text((W - 20, MAP_H - 16), attribution, font=_font(20, False), fill=(190, 190, 190), anchor="rs")

    m = 60
    name = (flight or "").strip() or (aircraft.get("hex") or "").upper()
    d.text((m, MAP_H + 146), name, font=_fit(d, name, 140, W - 2 * m), fill=INK, anchor="ls")
    parts = [label, aircraft.get("type"), aircraft.get("registration"), aircraft.get("owner")]
    line = "  ·  ".join(p for p in parts if p)
    d.text((m, MAP_H + 214), line, font=_fit(d, line, 38, W - 2 * m, False), fill=INK, anchor="ls")

    alt, gs = _last(points, "alt_baro"), _last(points, "gs")
    facts = []
    if distance_km is not None:
        facts.append((f"{distance_km:.1f}".replace(".", ","), "km", "distanza"))
    if alt is not None:
        facts.append((str(round(alt * 0.3048)), "m", f"{round(alt)} ft"))
    if gs is not None:
        facts.append((str(round(gs * 1.852)), "km/h", f"{round(gs)} kt"))
    if facts:
        d.rectangle((m, MAP_H + 262, W - m, MAP_H + 266), fill=INK)
    for i, (value, unit, sub) in enumerate(facts):
        fx = m + i * (W - 2 * m + 30) / 3
        font = _font(92)
        d.text((fx, MAP_H + 378), value, font=font, fill=INK, anchor="ls")
        d.text((fx + d.textlength(value, font=font) + 10, MAP_H + 378), unit, font=_font(40), fill=INK, anchor="ls")
        d.text((fx, MAP_H + 434), sub, font=_font(36, False), fill=INK, anchor="ls")

    out = io.BytesIO()
    img.save(out, "PNG", optimize=True)
    return out.getvalue()


async def render_card(points, receiver, flight, aircraft, distance_km,
                      tile_url=TILE_URL, attribution=ATTRIBUTION):
    """points: posizioni in ordine di tempo; receiver: (lat, lon) oppure None."""
    points = [p for p in points if p.get("lat") is not None and p.get("lon") is not None]
    if not points:
        return None
    coords = [(p["lat"], p["lon"]) for p in points]
    view = _view(coords + ([receiver] if receiver else []))
    base = await _basemap(*view, tile_url)
    return await asyncio.to_thread(_draw, base, view, points, receiver, flight, aircraft or {},
                                   distance_km, attribution)
