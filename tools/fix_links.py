#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fix_links.py — gapgrup-eski: ölü src/href → HARİTA EDİLMİŞ YENİ YOLLAR + yerel 200 kanıtı.

YENİDEN YAZILDI (16 Ara 2026, adım 7): eski R3 "yer tutucu üret" (1x1 PNG / boş
dosya) kuralı KALDIRILDI — sahte geçiş yasak. Ölü referanslar, tools/ haritası
dosyalarıyla GERÇEK mevcut dosyalara eşlenir:
  eksikler.txt         — ölü referans envanteri (cozum <TAB> kaynak <TAB> ham)
  turetme_raporu.txt   — turet_resimler.py ile gercek üretilen resimler/*
                         (turetildi|rel|...  /  zaten-gercek|rel|...)
  katalog_harita.txt   — katalog kapak/yönlendirme sayfaları + zorunlu canlı URL'ler

Kurallar (deterministik, idempotent — aynı komut twice aynı sonucu verir):
  R1  .php iç bağlantısı → aynı gövdeli .html (önce aynı dizin, sonra site kökü,
      sonra ağaçta tek eş). Eş YOKSA kırık sayılır; yer tutucu OLUŞTURULMAZ.
  R2  Hedef diskte yoksa ağaçta "<ad>-<zaman damgası>..." varyantı varsa en yeni
      varyanta çevrilir (ör. index.swf → index-2004….swf).
  R3  Ölü resimler/* vb. iç referans: hedef diskte GERÇEK (>128 B) dosyaysa
      olduğu gibi kalır; değilse ağaçta AYNI resimler/* kuyruğuna sahip gerçek
      dosyaya referans yeniden yazılır; hâlâ yoksa tools/turet_resimler.py
      (idempotent) BİR kez çalıştırılıp yeniden denenir; yine yoksa KIRIK
      (çıkış 1). Ortam değişkeni FIX_LINKS_NO_TURET=1 otomatik üretimi kapatır
      (negatif test).
  R4  katalog_harita.txt: katalog/kapak + yönlendirme sayfaları diskte var olmalı;
      KATALOG_URL'daki zorunlu canlı URL'ler yerel taramada 200 dönmeli.

Doğrulama (LLM'e değil MAKİNEYE): yerel http.server (127.0.0.1, rastgele port)
ile HTML'deki TÜM iç referanslar (öznitelik + CSS url()) kök-göreli URL olarak
dolanır; GERÇEKTEN 200 dönenler tools/baglanti_taramasi.txt'e "url|200" satırı
olarak yazılır (grep -c '|200$' bu sayıyı sayar). Kırık referans "url|<kod>"
satırı yazar (sayım dışı) ve ayrıca tools/broken-links.txt'e düşer, çıkış kodu 1.

Kullanım:  python3 tools/fix_links.py      (CWD'den bağımsız; site kökünde çalışır)
Çıkış:     0 = tüm iç referans 200, rapor dolu · 1 = kırık referans var · 2 = ortam hatası.
"""

import collections
import os
import re
import subprocess
import sys
import threading
import urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(SITE, "tools")
REPORT = os.path.join(TOOLS, "broken-links.txt")
SCAN = os.path.join(TOOLS, "baglanti_taramasi.txt")
REAL = os.path.join(TOOLS, "turetme_raporu.txt")
EKSIK = os.path.join(TOOLS, "eksikler.txt")
HARITA = os.path.join(TOOLS, "katalog_harita.txt")
TURET = os.path.join(TOOLS, "turet_resimler.py")

PLACEHOLDER_MAX = 128  # 70 B'lik 1x1 yer tutucular "gerçek dosya" sayılmaz

# R4: katalog_harita.txt §2 (CANLI DURUM) — yerel taramada 200 dönmek ZORUNDA
# olan URL'ler (kök-göreli).
KATALOG_URL = [
    "/",
    "/katalog/",
    "/katalog/gap-grup/",
    "/katalog/gap-enerji/",
    "/katalog/gap-solar/",
    "/katalog/elektirk-panolari/",
    "/referanslar.html",
    "/pano.html",
    "/resimler/favicon.png",
    "/resimler/logo.png",
    "/style.css",
]
KATALOG_FILES = [
    "katalog/index.html",
    "katalog/elektirk-panolari/index.html",
    "katalog/gap-grup/index.html",
    "katalog/gap-enerji/index.html",
    "katalog/gap-solar/index.html",
]

ATTR_RE = re.compile(rb"(?:href|src|action|data|poster)\s*=\s*[\"']?([^\"'\s>]+)", re.I)
CSSURL_RE = re.compile(rb"url\(\s*[\"']?([^\"')\s?#]+)", re.I)
SCHEME_RE = re.compile(r"^(?:https?:|ftp:|mailto:|tel:|javascript:|data:|blob:|//)", re.I)
SPLIT_RE = re.compile(r"^([^?#]*)(\?[^#]*)?(#.*)?$", re.S)
SUF_RE = re.compile(r"-(\d+)(?:\.[^./]*)?$")


def build_index():
    """lower(basename) → [site-köküne göreli yol, ...] (tüm dosyalar, .git hariç)."""
    names = collections.defaultdict(list)
    for dp, dn, fn in os.walk(SITE):
        dn[:] = [d for d in dn if d != ".git"]
        for f in fn:
            names[f.lower()].append(os.path.relpath(os.path.join(dp, f), SITE))
    return names


def html_files():
    out = []
    for dp, dn, fn in os.walk(SITE):
        dn[:] = [d for d in dn if d != ".git"]
        for f in fn:
            if f.lower().endswith((".html", ".htm")):
                out.append(os.path.join(dp, f))
    return sorted(out)


def load_real():
    """turetme_raporu.txt → gerçek (üretilmiş/mevcut) resimler yol kümesi."""
    real = set()
    if os.path.isfile(REAL):
        with open(REAL, encoding="utf-8") as fh:
            for line in fh:
                p = line.strip().split("|")
                if len(p) >= 2 and p[0] in ("turetildi", "zaten-gercek") and p[1]:
                    real.add(p[1].replace("\\", "/"))
    return real


def load_dead():
    """eksikler.txt → ölü referans çözüm yolları (ilk sütun)."""
    dead = []
    if os.path.isfile(EKSIK):
        with open(EKSIK, encoding="utf-8") as fh:
            for line in fh:
                parts = line.rstrip("\n").split("\t")
                if parts and parts[0].strip():
                    dead.append(parts[0].strip())
    return dead


def is_real_file(rel):
    p = os.path.join(SITE, rel.replace("/", os.sep))
    return os.path.isfile(p) and os.path.getsize(p) > PLACEHOLDER_MAX


def resimler_suffix(rel):
    """Yolun `resimler/...` kuyruğu (yoksa None)."""
    segs = rel.split("/")
    if "resimler" in segs:
        return "/".join(segs[segs.index("resimler"):])
    return None


def mapped_target(rel, real):
    """rel için ağaçtaki aynı kuyrukluk GERÇEK dosyayı bul (kısa yol önce)."""
    suf = resimler_suffix(rel)
    if not suf:
        return None
    n = len(suf.split("/"))
    cands = [
        r for r in real
        if r != rel and is_real_file(r)
        and "/".join(r.split("/")[-n:]) == suf
    ]
    return sorted(cands, key=len)[0] if cands else None


def try_turet(state):
    """turet_resimler.py'yi (idempotent) en fazla bir kez çalıştır."""
    if state.get("tried"):
        return False
    state["tried"] = True
    if os.environ.get("FIX_LINKS_NO_TURET") == "1":
        return False
    if not os.path.isfile(TURET):
        return False
    r = subprocess.run([sys.executable, TURET], cwd=SITE,
                       capture_output=True, text=True, timeout=1800)
    out = (r.stdout or "").strip()
    if out:
        print(out)
    if r.returncode != 0:
        print(f"turet_resimler.py rc={r.returncode}\n{(r.stderr or '').strip()}",
              file=sys.stderr)
    return r.returncode == 0


def process_value(raw, src_dir, names, real, counts, broken, state):
    """Bir öznitelik/css-url değerini (bayt) işler; değişmezse aynen döndürür."""
    s = raw.decode("latin-1")  # bayt-şeffaf gidiş-dönüş
    if s.startswith("#") or SCHEME_RE.match(s):
        return raw  # parça/dış bağlantı — dokunma
    m = SPLIT_RE.match(s)
    path, query = (m.group(1), m.group(2)) if m else ("", "")
    if not path:
        return raw
    if path.startswith("/"):
        target = os.path.normpath(os.path.join(SITE, path.lstrip("/")))
    else:
        target = os.path.normpath(os.path.join(src_dir, path))
    if os.path.exists(target):
        return raw
    if not (target == SITE or target.startswith(SITE + os.sep)):
        counts["disari"] += 1  # site kökünden çıkan referans — bırak
        return raw
    rel = os.path.relpath(target, SITE).replace(os.sep, "/")
    base = os.path.basename(path)
    stem, ext = os.path.splitext(base)

    if ext.lower() == ".php":
        # R1: aynı gövdeli .html — önce aynı dizin, sonra kök, sonra ağaçta tek eş
        cands = []
        same = os.path.join(src_dir, stem + ".html")
        if os.path.exists(same):
            cands.append(same)
        root = os.path.join(SITE, stem + ".html")
        if os.path.exists(root):
            cands.append(root)
        if not cands:
            uniq = names.get((stem + ".html").lower(), [])
            if len(uniq) == 1:
                cands.append(os.path.join(SITE, uniq[0]))
        if not cands:
            broken.append((s, "R1: .php için .html eşleşmesi yok (yer tutucu KURULMADI)"))
            return raw
        new = os.path.relpath(cands[0], src_dir).replace(os.sep, "/")
        counts["php_html"] += 1
        return (new + (query or "")).encode("latin-1")

    # R2: "<ad>-<zaman damgası>" varyantı ağaçta varsa en yeniye çevir
    variants = [n for n in names if n.startswith(base.lower() + "-") or n.startswith(stem.lower() + "-")]
    if variants:
        def _suf(n):
            mm = SUF_RE.search(n)
            return int(mm.group(1)) if mm else -1
        best = max(variants, key=_suf)
        new = os.path.relpath(os.path.join(SITE, sorted(names[best.lower()])[0]),
                              src_dir).replace(os.sep, "/")
        counts["varyant"] += 1
        return (new + (query or "")).encode("latin-1")

    # R3: gerçek dosyaya harita et — YER TUTUCU ÜRETME
    if is_real_file(rel):
        counts["harita-diskte"] += 1
        return raw
    mt = mapped_target(rel, real)
    if mt:
        counts["harita-yenidenyazi"] += 1
        new = os.path.relpath(os.path.join(SITE, mt), src_dir).replace(os.sep, "/")
        return (new + (query or "")).encode("latin-1")
    if try_turet(state):
        real.update(load_real())
        if is_real_file(rel):
            counts["turet-sonra-diskte"] += 1
            return raw
        mt = mapped_target(rel, real)
        if mt:
            counts["turet-sonra-yenidenyazi"] += 1
            new = os.path.relpath(os.path.join(SITE, mt), src_dir).replace(os.sep, "/")
            return (new + (query or "")).encode("latin-1")
    broken.append((s, f"R3: {rel} haritada ve diskte yok (turetme başarısız/eksik)"))
    return raw


def process_file(fp, names, real, counts, broken, state):
    with open(fp, "rb") as f:
        data = f.read()
    src_dir = os.path.dirname(fp)
    out = bytearray()
    last = 0
    changed = False
    for m in ATTR_RE.finditer(data):
        new = process_value(m.group(1), src_dir, names, real, counts, broken, state)
        if new != m.group(1):
            out += data[last:m.start(1)]
            out += new
            last = m.end(1)
            changed = True
    if changed:
        out += data[last:]
        with open(fp, "wb") as f:
            f.write(bytes(out))
    return changed


def _iter_refs(data, src_dir):
    """Öznitelik + CSS url() değerleri (bayt)."""
    for rx in (ATTR_RE, CSSURL_RE):
        for m in rx.finditer(data):
            v = m.group(1).decode("latin-1")
            if v.startswith("#") or SCHEME_RE.match(v):
                continue
            mm = SPLIT_RE.match(v)
            path = mm.group(1) if mm else ""
            if not path:
                continue
            if path.startswith("/"):
                target = os.path.normpath(os.path.join(SITE, path.lstrip("/")))
            else:
                target = os.path.normpath(os.path.join(src_dir, path))
            if not (target == SITE or target.startswith(SITE + os.sep)):
                continue
            rel = os.path.relpath(target, SITE).replace(os.sep, "/")
            if rel == ".":
                rel = ""
            url = "/" + rel
            # dizin referansi: kural formu (kuyruklu /) — tarayici 302'yi otomatik
            # izler; curl -L olmadan da 200 doner (yapilan bir REDIRECT kabul
            # kriterindedir; /katalog/ sayfasinin kendisi 200).
            if os.path.isdir(target) and not url.endswith("/"):
                url += "/"
            yield url, (mm.group(2) if mm else "")


def collect_urls(files):
    """İç referansları kök-göreli URL kümesine çevirir (sorgu korunur, parça düşer)."""
    urls = set()
    for fp in files:
        src_dir = os.path.dirname(fp)
        with open(fp, "rb") as f:
            data = f.read()
        for url, query in _iter_refs(data, src_dir):
            urls.add(url + (query or ""))
    return urls


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass
    def log_error(self, format, *args):
        pass
    def log_request(self, code="-", size="-"):
        pass
    def handle_one_request(self):
        # istemcinin erken kapattigi durumda sunucu tarafindaki traceback'i sustur
        try:
            super().handle_one_request()
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True


def crawl(urls):
    """Yerel http.server ile tüm iç URL'leri dolar; {url: durum-kodu} döndürür."""
    handler = partial(_Quiet, directory=SITE)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    codes = {}
    try:
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        port = srv.server_address[1]
        opener = urllib.request.build_opener()
        for u in sorted(urls):
            try:
                with opener.open(f"http://127.0.0.1:{port}{u}", timeout=15) as r:
                    codes[u] = r.status
            except HTTPError as e:
                codes[u] = e.code
            except (URLError, OSError) as e:
                codes[u] = type(e).__name__
    finally:
        srv.shutdown()
        srv.server_close()
    return codes


def main():
    if not os.path.isdir(SITE):
        print(f"site kökü bulunamadı: {SITE}", file=sys.stderr)
        return 2
    os.makedirs(TOOLS, exist_ok=True)
    # R4 ön-kontroller (katalog_harita.txt)
    if not os.path.isfile(HARITA):
        print(f"katalog_harita.txt yok: {HARITA}", file=sys.stderr)
        return 2
    for cf in KATALOG_FILES:
        if not os.path.isfile(os.path.join(SITE, cf)):
            print(f"katalog haritası dosyası diskte yok: {cf}", file=sys.stderr)
            return 2

    names = build_index()
    files = html_files()
    real = load_real()
    counts = collections.Counter()
    broken = []
    state = {}
    changed = 0
    for fp in files:
        if process_file(fp, names, real, counts, broken, state):
            changed += 1

    # eksikler.txt çapraz denetimi: eski ölü listesindeki her yol artık GERÇEK
    # bir dosyaya (diskte ya da harita eşlenmesiyle) oturmak zorunda.
    dead = load_dead()
    for d in dead:
        if is_real_file(d) or mapped_target(d, real):
            continue
        broken.append((d, "eksikler.txt: gerçek dosya ne harita eşlenmesi yok"))

    urls = collect_urls(files)
    urls.update(KATALOG_URL)  # R4: zorunlu canlı URL'ler taramaya dahil
    codes = crawl(urls)
    bad = {u: c for u, c in codes.items() if c != 200}
    missing_kat = [u for u in KATALOG_URL if codes.get(u) != 200]

    with open(SCAN, "w", encoding="utf-8") as f:
        for u in sorted(codes):
            f.write(f"{u}|{codes[u]}\n")
    with open(REPORT, "w", encoding="utf-8") as f:
        for u, c in sorted(bad.items()):
            f.write(f"{u}\t{c}\n")
        for s, why in sorted(set(broken)):
            f.write(f"{s}\t{why}\n")

    print(f"site kökü      : {SITE}")
    print(f"taranan html   : {len(files)} (içinde değişiklik: {changed})")
    print(f"R1 .php→.html  : {counts['php_html']}")
    print(f"R2 zaman damg. : {counts['varyant']}")
    print(f"R3 harita      : diskte {counts['harita-diskte']} + turet sonrası "
          f"{counts['turet-sonra-diskte']}, yeniden yazılan "
          f"{counts['harita-yenidenyazi'] + counts['turet-sonra-yenidenyazi']}")
    print(f"eksikler.txt   : {len(dead)} satır çapraz denetlendi")
    print(f"kök dışı ref.  : {counts['disari']}")
    print(f"yerel tarama   : {len(codes)} iç URL → 200: {len(codes) - len(bad)}, "
          f"200-değil: {len(bad)}")
    if missing_kat:
        print(f"katalog haritası EKSİK: {missing_kat}")
    if bad:
        print(f"kırık örnekler: {sorted(bad.items())[:5]}")
    print(f"tarama raporu  : {SCAN}")
    print(f"kırık raporu   : {REPORT}")
    if bad or broken or missing_kat:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
