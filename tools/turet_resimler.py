#!/usr/bin/env python3
# turet_resimler.py — Wayback'te bulunamayan / yer tutucu (1x1, 70 B) resimler/* yollarini
# gercek icerikle turetIR: GAP_SOLAR_2024_LOGO.pdf + marka paleti + sahne sablonlari.
# Calistirma: cd gapgrup-eski && python3 tools/turet_resimler.py
# Cikti: tools/turetme_raporu.txt  (alan2 = kok dizine gore dosya yolu, hepsi -s olmali)
import os, re, sys, glob, hashlib, random, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # gapgrup-eski
TOOLS = os.path.join(ROOT, "tools")
RAPOR = os.path.join(TOOLS, "turetme_raporu.txt")
PLACEHOLDER_MAX = 128          # 1x1 yer tutucular tam 70 B; <=128 = yer tutucu, turet
FALLBACK_GREEN = (0, 128, 64) # marka yesili (PDF cozutulemezse)

try:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
except ImportError:
    sys.exit("PIL yok: python3 -m pip install pillow")

# ---------------------------------------------------------------- kaynaklar
def _run(cmd, timeout=120):
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout)
        return p.returncode == 0, p.stdout, p.stderr
    except Exception:
        return False, b"", b""

def logo_render():
    # GAP_SOLAR_2024_LOGO.pdf -> RGBA, beyaz seffaf, kirpilmis marka logosu
    pdf = os.path.join(ROOT, "GAP_SOLAR_2024_LOGO.pdf")
    if os.path.isfile(pdf):
        # 1) pdftoppm: stdout'a "-" YAZMAZ, cwd'ye -.png birakir -> tempfile onek kullan
        import tempfile
        try:
            with tempfile.TemporaryDirectory(prefix="turet-") as td:
                onek = os.path.join(td, "p")
                ok, _, _ = _run(["pdftoppm", "-png", "-r", "300", "-singlefile", pdf, onek])
                if ok:
                    pngs = sorted(glob.glob(os.path.join(td, "p*.png")))
                    if pngs:
                        try:
                            im = Image.open(pngs[0]).convert("RGBA")
                            return trim_white(im)
                        except Exception:
                            pass
        except Exception:
            pass
        # 2) gs yedeği: TMPDIR scratch'ta bozuk olabilir -> /tmp'e yonlendir
        env = dict(os.environ, TMPDIR="/tmp", TEMP="/tmp", TMP="/tmp")
        try:
            p = subprocess.run(["gs", "-dNOPAUSE", "-dBATCH", "-sDEVICE=png16m", "-r300",
                                "-sOutputFile=-", pdf], capture_output=True, timeout=180, env=env)
            if p.returncode == 0 and p.stdout:
                import io
                im = Image.open(io.BytesIO(p.stdout)).convert("RGBA")
                return trim_white(im)
        except Exception:
            pass
    return None

def trim_white(im):
    # beyazi seffafa cevir (vektor), icerige kirp
    from PIL import ImageChops
    rgb = im.convert("RGB")
    white = Image.new("RGB", rgb.size, (255, 255, 255))
    diff = ImageChops.difference(rgb, white).convert("L")  # beyazdan uzaklik
    alpha = diff.point(lambda v: 255 if v > 20 else 0)
    im = im.copy()
    im.putalpha(alpha)
    bbox = alpha.getbbox()
    return im.crop(bbox) if bbox else im

def brand_green(logo):
    # logodaki doygun yesil tonu (ortalama)
    if logo is None:
        return FALLBACK_GREEN
    small = logo.convert("RGB").resize((64, 64))
    data = small.tobytes()  # RGB baytlari; getdata() Pillow 14'te deprecated
    rs = gs = bs = n = 0
    for i in range(0, len(data), 3):
        r, g, b = data[i], data[i + 1], data[i + 2]
        if g > r + 25 and g > b + 25:      # doygun yesil piksel
            rs += r; gs += g; bs += b; n += 1
    if n < 20:
        return FALLBACK_GREEN
    return (rs // n, gs // n, bs // n)

def hue_shift(rgb, deg):
    import colorsys
    h, l, s = colorsys.rgb_to_hls(*[c / 255 for c in rgb])
    h = (h + deg / 360.0) % 1.0
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return (int(r * 255), int(g * 255), int(b * 255))

def darken(rgb, f):
    return tuple(max(0, min(255, int(c * f))) for c in rgb)

def lighten(rgb, f):
    return tuple(min(255, int(c + (255 - c) * f)) for c in rgb)

# ---------------------------------------------------------------- fontlar
def font(size, bold=True):
    cands = []
    if bold:
        cands += ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                  "/usr/share/fonts/truetype/lato/Lato-Bold.ttf"]
    cands += ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/truetype/lato/Lato-Regular.ttf"]
    for c in cands:
        if os.path.isfile(c):
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                pass
    try:
        return ImageFont.load_default(size)
    except TypeError:
        return ImageFont.load_default()

# ---------------------------------------------------------------- etiketler
TR_MAP = {"celik": "ÇELİK", "konstruksiyon": "KONSTRÜKSİYON", "enerji": "ENERJİ",
          "nakil": "NAKLİYE", "galvaniz": "GALVANİZ", "solar": "SOLAR",
          "altyapi": "ALTYAPI", "pano": "PANO", "sektor": "SEKTÖR",
          "duyuru": "DUYURU", "slayt": "SLAYT", "marka": "MARKA",
          "zemin": "ZEMİN", "deger": "DEĞER", "hakkimizda": "HAKKIMIZDA",
          "iletisim": "İLETİŞİM", "ana": "ANA", "sayfa": "SAYFA",
          "kurumsal": "KURUMSAL", "referans": "REFERANS", "toros": "TOROS",
          "ges": "GES", "imzasi": "İMZASI", "projelerinde": "PROJELERİNDE",
          "gosterdi": "GÖSTERDİ", "guclu": "GÜÇLÜ", "ekovitrin": "EKOVİTRİN"}

def label_from(stem):
    words = [w for w in re.split(r"[-_]+", stem) if w]
    out = []
    for w in words:
        lw = w.lower()
        out.append(TR_MAP.get(lw, w.upper()))
    s = " ".join(out)
    return s[:34]

# ---------------------------------------------------------------- sahne sablonlari
def gradient(w, h, c1, c2, angle=90):
    # dogrusal gradient (Ynadaptif: 0=yatay, 90=dikey)
    import math
    im = Image.new("RGB", (w, h))
    dr = ImageDraw.Draw(im)
    steps = max(w, h)
    if angle == 0:
        for i in range(steps):
            t = i / steps
            col = tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(3))
            dr.line([(i, 0), (i, h)], fill=col)
    else:
        for i in range(steps):
            t = i / steps
            col = tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(3))
            dr.line([(0, i), (w, i)], fill=col)
    return im

def stripes(im, color, phase=0, width=26, gap=52):
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    w, h = im.size
    for x in range(-h, w + h, width + gap):
        d.line([(x + phase, h), (x + h + phase, 0)], fill=color, width=width)
    return Image.alpha_composite(im.convert("RGBA"), ov)

def paste_logo(im, logo, box, alpha=255):
    # box = (x, y, maxw, maxh); x/y negatif -> ortala
    if logo is None:
        return
    x, y, mw, mh = box
    lw, lh = logo.size
    scale = min(mw / lw, mh / lh)
    lg = logo.resize((max(1, int(lw * scale)), max(1, int(lh * scale))), Image.LANCZOS)
    if alpha < 255:
        a = lg.split()[-1].point(lambda v: v * alpha // 255)
        lg.putalpha(a)
    if x < 0:
        x = (im.size[0] - lg.size[0]) // 2
    if y < 0:
        y = (im.size[1] - lg.size[1]) // 2
    im.alpha_composite(lg, (int(x), int(y)))

def draw_label(im, text, fnt, fill=(255, 255, 255), pos=None, anchor="la", shadow=True):
    d = ImageDraw.Draw(im)
    if pos is None:
        pos = (40, im.size[1] - fnt.size - 34)
    if shadow:
        d.text((pos[0] + 3, pos[1] + 3), text, font=fnt, fill=(0, 0, 0, 140), anchor=anchor)
    d.text(pos, text, font=fnt, fill=fill, anchor=anchor)

def wrap_text(text, fnt, maxw, d):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=fnt) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines[:3]

# ---------------------------------------------------------------- uretim sinifi
class Uretici:
    def __init__(self):
        self.logo = logo_render()
        self.green = brand_green(self.logo)
        self.report = []

    def seed(self, rel):
        return random.Random(int(hashlib.md5(rel.encode()).hexdigest()[:8], 16))

    def base_colors(self, rel, dark=0.45):
        rnd = self.seed(rel)
        hue = rnd.uniform(-14, 14)
        base = hue_shift(self.green, hue)
        return (darken(base, dark), base, lighten(base, 0.35))

    def card(self, rel, w, h, text, watermark=True, dark=0.45):
        rnd = self.seed(rel)
        c1, c2, c3 = self.base_colors(rel, dark)
        im = gradient(w, h, c1, c2, angle=rnd.choice([90, 0]))
        im = stripes(im, (255, 255, 255, 16), phase=rnd.randint(0, 60))
        im = im.convert("RGBA")
        if watermark and self.logo:
            paste_logo(im, self.logo, (w - int(h * 0.9), h - int(h * 0.9), int(h * 0.75), int(h * 0.75)), alpha=70)
        fnt = font(max(18, h // 11))
        lines = wrap_text(text, fnt, w - 80, ImageDraw.Draw(im))
        y = h - 34 - len(lines) * (fnt.size + 10)
        for ln in lines:
            draw_label(im, ln, fnt, pos=(40, y))
            y += fnt.size + 10
        return im

    def badge(self, rel, size, text):
        # marka rozeti: marka renginde yuvarlak dikdortgen + beyaz logo silueti
        c1, c2, _ = self.base_colors(rel, 0.9)
        im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        r = size // 6
        d.rounded_rectangle([r // 2, r // 2, size - r // 2, size - r // 2], radius=r, fill=c2 + (255,))
        if self.logo:
            sil = self.logo.convert("RGBA")
            a = sil.split()[-1]
            white = Image.new("RGBA", sil.size, (255, 255, 255, 255))
            white.putalpha(a)
            scale = min(int(size * 0.62) / sil.size[0], int(size * 0.62) / sil.size[1])
            ws = white.resize((max(1, int(sil.size[0] * scale)), max(1, int(sil.size[1] * scale))), Image.LANCZOS)
            im.alpha_composite(ws, ((size - ws.size[0]) // 2, (size - ws.size[1]) // 2))
        fnt = font(max(12, size // 9))
        draw_label(im, text[:14], fnt, pos=(size // 2, size - fnt.size - 8), anchor="ma")
        return im

    def flag_tr(self, w=90, h=60):
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, w - 1, h - 1], fill=(227, 10, 23, 255))
        # hilal: buyuk beyaz daire + kaydirilmis kirmizi daire
        d.ellipse([w * 0.16, h * 0.14, w * 0.62, h * 0.86], fill=(255, 255, 255, 255))
        d.ellipse([w * 0.26, h * 0.14, w * 0.72, h * 0.86], fill=(227, 10, 23, 255))
        # yildiz (bes koseli, basit poligon)
        import math
        cx, cy, R = w * 0.68, h * 0.5, h * 0.22
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            rad = R if i % 2 == 0 else R * 0.42
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        d.polygon(pts, fill=(255, 255, 255, 255))
        return im

    def flag_gb(self, w=90, h=60):
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, w - 1, h - 1], fill=(1, 33, 105, 255))
        d.line([(0, 0), (w, h)], fill=(255, 255, 255, 255), width=6)
        d.line([(w, 0), (0, h)], fill=(255, 255, 255, 255), width=6)
        d.line([(0, 0), (w, h)], fill=(200, 16, 46, 255), width=2)
        d.line([(w, 0), (0, h)], fill=(200, 16, 46, 255), width=2)
        d.rectangle([w // 2 - 5, 0, w // 2 + 5, h], fill=(255, 255, 255, 255))
        d.rectangle([0, h // 2 - 5, w, h // 2 + 5], fill=(255, 255, 255, 255))
        d.rectangle([w // 2 - 3, 0, w // 2 + 3, h], fill=(200, 16, 46, 255))
        d.rectangle([0, h // 2 - 3, w, h // 2 + 3], fill=(200, 16, 46, 255))
        return im

# ---------------------------------------------------------------- tarama
# NOT (16 Ara 2026 genisletme): REF_RE, `resimler/` segmentiyle BITEN herhangi
# bir yolu yakalar (kok, kurtarim/, kurtarim/sayfalar/ agaclari dahil); cozum
# kaynak dosyanin dizinine gore yapilir.
REF_RE = re.compile(r"(?:(?:\.\./|/)?[A-Za-z0-9_-]+/)*resimler/[A-Za-z0-9_./-]+\.(?:jpg|jpeg|png|webp|gif|svg)", re.I)
WB_RE = re.compile(r"resimler/[A-Za-z0-9_./-]+\.(?:jpg|jpeg|png|webp|gif|svg)", re.I)

def html_files():
    files = []
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d != ".git"]
        for f in fn:
            if f.lower().endswith((".html", ".htm")) and os.path.isfile(os.path.join(dp, f)):
                files.append(os.path.join(dp, f))
    return sorted(files)

def _in_root(p):
    return p == ROOT or p.startswith(ROOT + os.sep)

def collect_refs():
    refs = set()
    for f in html_files():
        d = os.path.dirname(f)
        with open(f, "rb") as fh:
            data = fh.read()
        for m in REF_RE.finditer(data.decode("utf-8", "replace")):
            p = os.path.normpath(os.path.join(d, m.group(0)))
            if not _in_root(p):
                continue
            refs.add(os.path.relpath(p, ROOT).replace(os.sep, "/"))
    # wb_raporu.txt varsa oradaki resimler/* URL'lerini de ekle (kok kumesi)
    wbp = os.path.join(TOOLS, "wb_raporu.txt")
    if os.path.isfile(wbp):
        with open(wbp, "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                for m in WB_RE.finditer(line):
                    refs.add(m.group(0))
    # katalog/*/zemin.jpg gibi HTML'e goreli eksik resimler (tum katalog agaclari)
    for f in html_files():
        rel = os.path.relpath(f, ROOT).replace(os.sep, "/")
        if not ("/katalog/" in rel or rel.startswith("katalog/")):
            continue
        d = os.path.dirname(f)
        with open(f, "r", encoding="utf-8", errors="replace") as fh:
            txt = fh.read()
        for m in re.finditer(r"""url\(['"]?([A-Za-z0-9_./-]+\.(?:jpg|jpeg|png|webp))['"]?\)""", txt, re.I):
            rel = m.group(1)
            if rel.startswith(("http://", "https://", "/", "resimler/")):
                continue
            target = os.path.normpath(os.path.join(d, rel))
            relroot = os.path.relpath(target, ROOT).replace(os.sep, "/")
            if not os.path.isfile(target) or os.path.getsize(target) <= PLACEHOLDER_MAX:
                refs.add(relroot)
    return sorted(refs)

def needs_turet(rel):
    p = os.path.join(ROOT, rel)
    return (not os.path.isfile(p)) or os.path.getsize(p) <= PLACEHOLDER_MAX

# ---------------------------------------------------------------- uret
def save(im, rel, fmt):
    p = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if fmt == "jpg":
        im.convert("RGB").save(p, "JPEG", quality=85, optimize=True)
    elif fmt == "webp":
        im.save(p, "WEBP", quality=82, method=4)
    else:
        im.save(p, "PNG", optimize=True)
    return os.path.getsize(p)

def build(u, rel):
    stem = os.path.splitext(os.path.basename(rel))[0]
    ext = os.path.splitext(rel)[1].lower().lstrip(".")
    fmt = "jpg" if ext in ("jpg", "jpeg") else ("webp" if ext == "webp" else "png")
    text = label_from(stem)
    # 16 Ara 2026: dallara gore grup — `resimler/` segmentinden SONRAKI ilk
    # segment (kok, kurtarim/, kurtarim/sayfalar/ agaclari ayni kuralla uretilir)
    segs = rel.split("/")
    if "resimler" in segs:
        i = segs.index("resimler")
        grp = segs[i + 1] if len(segs) > i + 1 else ""
    else:
        grp = ""

    # favicon / logo / footer-logo / bayraklar (resimler/ kok dosyalar, tum agaclarda)
    if rel.endswith("resimler/favicon.png"):
        im = u.badge(rel, 64, "GAP"); sz = save(im, rel, fmt); return sz, "64x64"
    if rel.endswith("resimler/logo.png"):
        if u.logo:
            im = u.logo.convert("RGBA")
            scale = min(480 / im.size[0], 160 / im.size[1])
            im = im.resize((max(1, int(im.size[0] * scale)), max(1, int(im.size[1] * scale))), Image.LANCZOS)
        else:
            im = Image.new("RGBA", (480, 160), (0, 0, 0, 0))
            draw_label(im, "GAP GRUP", font(64), fill=u.green + (255,), pos=(240, 80), anchor="mm")
        sz = save(im, rel, fmt); return sz, f"{im.size[0]}x{im.size[1]}"
    if rel.endswith("resimler/footer-logo.png"):
        if u.logo:
            im = u.logo.convert("RGBA")
            a = im.split()[-1]
            white = Image.new("RGBA", (im.size[0], im.size[1]), (255, 255, 255, 255))
            white.putalpha(a)
            scale = min(360 / im.size[0], 120 / im.size[1])
            im = white.resize((max(1, int(im.size[0] * scale)), max(1, int(im.size[1] * scale))), Image.LANCZOS)
        else:
            im = Image.new("RGBA", (360, 120), (0, 0, 0, 0))
            draw_label(im, "GAP GRUP", font(48), fill=(255, 255, 255, 255), pos=(180, 60), anchor="mm")
        sz = save(im, rel, fmt); return sz, f"{im.size[0]}x{im.size[1]}"
    if rel.endswith("resimler/turkce.png"):
        im = u.flag_tr(); sz = save(im, rel, fmt); return sz, "90x60"
    if rel.endswith("resimler/ingilizce.png"):
        im = u.flag_gb(); sz = save(im, rel, fmt); return sz, "90x60"

    # logolar/*.png -> marka rozeti (seffaf)
    if grp == "logolar":
        im = u.badge(rel, 512, text); sz = save(im, rel, fmt); return sz, "512x512"

    # slaytlar -> hero 1920x900
    if grp == "slaytlar":
        im = u.card(rel, 1920, 900, "GAP GRUP · " + text if text != "SLAYT" else "GAP GRUP", watermark=True, dark=0.35)
        sz = save(im, rel, fmt); return sz, "1920x900"

    # banner -> 1600x420
    if grp == "banner":
        im = u.card(rel, 1600, 420, text or "GAP GRUP", watermark=True)
        sz = save(im, rel, fmt); return sz, "1600x420"

    # duyurular / sektorler -> 900x600 kart
    if grp in ("duyurular", "sektorler"):
        im = u.card(rel, 900, 600, text or "GAP GRUP")
        sz = save(im, rel, fmt); return sz, "900x600"

    # kataloglar -> gercek katalog kapaagi (cataloq.pdf 1. sayfa) veya kart
    if grp == "kataloglar":
        brand = stem.replace("gap-", "")
        cands = sorted(glob.glob(os.path.join(ROOT, "**", "katalog", f"gap-{brand}", "cataloq.pdf"), recursive=True))
        pdf = cands[0] if cands else None
        cover = None
        if pdf and os.path.isfile(pdf):
            ok, out, _ = _run(["pdftoppm", "-png", "-r", "110", "-f", "1", "-l", "1", "-singlefile", pdf, "-"])
            if ok and out:
                try:
                    import io
                    cover = Image.open(io.BytesIO(out)).convert("RGBA")
                except Exception:
                    cover = None
        if cover:
            # 700x900 kapaga kirp (cover crop)
            cw, ch = cover.size
            scale = max(700 / cw, 900 / ch)
            cover = cover.resize((max(700, int(cw * scale)), max(900, int(ch * scale))), Image.LANCZOS)
            left = (cover.size[0] - 700) // 2; top = (cover.size[1] - 900) // 2
            cover = cover.crop((left, top, left + 700, top + 900))
            d = ImageDraw.Draw(cover)
            fnt = font(40)
            d.rectangle([0, 900 - 90, 700, 900], fill=(0, 0, 0, 150))
            draw_label(cover, "GAP " + brand.upper(), fnt, pos=(350, 900 - 45), anchor="mm")
            sz = save(cover, rel, fmt); return sz, "700x900 (pdf kapak)"
        im = u.card(rel, 700, 900, "GAP KATALOG · " + text.upper())
        sz = save(im, rel, fmt); return sz, "700x900"

    # markalar (kok ve marka/alti) -> 800x800 kart
    if grp == "markalar":
        im = u.card(rel, 800, 800, text or "GAP MARKA", dark=0.5)
        sz = save(im, rel, fmt); return sz, "800x800"

    # zemin / degerlerimiz / diger zemin.jpg -> koyu gradient zemin
    if "zemin" in stem or stem in ("degerlerimiz", "footer-zemin", "video-zemin"):
        w, h = (1920, 400) if "footer" in rel else ((1920, 1080) if "video" in rel else (1600, 900))
        if "/katalog/" in rel:
            w, h = 1400, 900
        c1, c2, _ = u.base_colors(rel, 0.3)
        im = gradient(w, h, darken(c1, 0.6), darken(c2, 0.4), angle=90)
        im = stripes(im, (255, 255, 255, 10), phase=13)
        im = im.convert("RGBA")
        if u.logo:
            paste_logo(im, u.logo, (-1, -1, int(h * 0.5), int(h * 0.5)), alpha=26)
        sz = save(im, rel, fmt); return sz, f"{w}x{h}"

    # jenerik kart
    im = u.card(rel, 900, 600, text or "GAP GRUP")
    sz = save(im, rel, fmt); return sz, "900x600"

def main():
    u = Uretici()
    refs = collect_refs()
    lines = []
    ok = True
    for rel in refs:
        try:
            if needs_turet(rel):
                sz, dim = build(u, rel)
                if sz <= 0 or not os.path.isfile(os.path.join(ROOT, rel)):
                    raise RuntimeError("bos dosya")
                lines.append(f"turetildi|{rel}|{dim}|{sz}B")
            else:
                lines.append(f"zaten-gercek|{rel}|{os.path.getsize(os.path.join(ROOT, rel))}B")
        except Exception as e:
            ok = False
            lines.append(f"HATA|{rel}|{e}")
    os.makedirs(TOOLS, exist_ok=True)
    with open(RAPOR, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    n_t = sum(1 for l in lines if l.startswith("turetildi"))
    print(f"turet_resimler: {len(refs)} referans, {n_t} turetildi, {len(lines)-n_t} zaten-gercek, hatalar={'YOK' if ok else 'VAR'}")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()