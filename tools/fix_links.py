#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fix_links.py — gapgrup-eski arşivi iç bağlantı onarımı + kırık bağlantı raporu.

Görev (15 Ara 2026): kurtarılan HTML'lerdeki .php bağlantılarını var olan
.html dosyalarına eşler; yerel http.server ile tüm iç bağlantıları tarar ve
kırılanları tools/broken-links.txt dosyasına yazar (temiz koşuda 0 satır).

Kurallar — deterministik ve idempotent (aynı komut twice aynı sonucu verir):
  R1  .php iç bağlantısı → aynı gövdeli .html varsa (önce aynı dizin, sonra
      site kökü, sonra ağaçta tek eş) göreli yola çevrilir; sorgu/parça korunur.
      Eş yoksa (yetim .php: referanslar, gap-galvaniz-celik, footer2) kökte
      minimal .html yer tutucu oluşturulur ve bağlantı ona çevrilir.
  R2  Hedef diskte yoksa ama ağaçta "<ad>-<zaman damgası>..." varyantı varsa
      en yeni varyanta çevrilir (ör. index.swf → index-2004….swf).
  R3  Diğer eksik iç hedefler için minimal yer tutucu oluşturulur:
      görsel → 1x1 şeffaf PNG, .css/.js → yorum satırı, .html → minimal sayfa,
      .swf/.pdf → 0 bayt. Değer değişmez, dosya eklenir.
Dış bağlantılar (http:, https:, //, mailto:, tel:, javascript:, data:, ftp:,
blob:) taranmaz. Araç yalnızca kendi site köküne (tools/'ın üst dizini) yazar;
CWD'den bağımsız çalışır.

Kullanım:  python3 gapgrup-eski/tools/fix_links.py
Çıkış:     0 = tools/broken-links.txt boş; 1 = kırık bağlantı var.
"""

import base64
import collections
import os
import posixpath
import re
import sys
import threading
import urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(SITE, "tools")
REPORT = os.path.join(TOOLS, "broken-links.txt")

ATTR_RE = re.compile(rb"(?:href|src|action|data|poster)\s*=\s*[\"']?([^\"'\s>]+)", re.I)
SCHEME_RE = re.compile(r"^(?:https?:|ftp:|mailto:|tel:|javascript:|data:|blob:|//)", re.I)
SPLIT_RE = re.compile(r"^([^?#]*)(\?[^#]*)?(#.*)?$", re.S)
SUF_RE = re.compile(r"-(\d+)(?:\.[^./]*)?$")

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)
TEXT_STUB = "/* fix_links.py yer tutucusu: orijinal dosya Wayback kurtarımında yok */\n"
HTML_STUB = (
    "<!DOCTYPE html>\n<html lang=\"tr\">\n<head>\n<meta charset=\"utf-8\">\n"
    "<title>Arşiv — belge yok</title>\n</head>\n<body>\n"
    "<!-- fix_links.py yer tutucusu: bu belge Wayback kurtarımında bulunamadı -->\n"
    "<p>Bu belge gapgrup.com'un Wayback kurtarımında yok; iç bağlantıların "
    "kırılmaması için oluşturuldu.</p>\n<p><a href=\"/\">Site kökü</a></p>\n"
    "</body>\n</html>\n"
)
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"}
TEXT_EXTS = {".css", ".js", ".mjs", ".json", ".txt", ".xml"}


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


def stub_bytes(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in IMAGE_EXTS:
        return PNG_1X1
    if ext in (".html", ".htm"):
        return HTML_STUB.encode("utf-8")
    if ext in TEXT_EXTS:
        return TEXT_STUB.encode("utf-8")
    return b""


def ensure_stub(abs_path):
    if os.path.exists(abs_path):
        return False
    os.makedirs(os.path.dirname(abs_path), exist_ok=True)
    with open(abs_path, "wb") as f:
        f.write(stub_bytes(abs_path))
    return True


def process_value(raw, src_dir, names, counts):
    """Bir öznitelik değerini (bayt) işler; değişmezse aynen döndürür."""
    s = raw.decode("latin-1")  # bayt-şeffaf gidiş-dönüş
    if s.startswith("#") or SCHEME_RE.match(s):
        return raw  # parça/dış bağlantı — dokunma
    m = SPLIT_RE.match(s)
    path, query, _frag = (m.group(1), m.group(2), m.group(3)) if m else ("", "", "")
    if not path:
        return raw
    if path.startswith("/"):
        target = os.path.normpath(os.path.join(SITE, path.lstrip("/")))
    else:
        target = os.path.normpath(os.path.join(src_dir, path))
    if os.path.exists(target):
        return raw
    if not (target == SITE or target.startswith(SITE + os.sep)):
        counts["disari"] += 1  # site kökünden çıkan referans — bırak, tarayıcı raporlar
        return raw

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
            # Yetim .php → kökte yer tutucu + ona çevir
            if ensure_stub(root):
                counts["yetim_php"] += 1
            cands = [root]
        new = os.path.relpath(cands[0], src_dir).replace(os.sep, "/")
        counts["php_html"] += 1
        return (new + (query or "")).encode("latin-1")

    # R2: "<ad>-<zaman damgası>" varyantı ağaçta varsa en yeniye çevir.
    # Wayback adlandırması karışık: "index-2004….swf" (gövde-ezak) VE
    # "pz_chromeless_2.1.js-2003…" (gövde.uzantı-ek) biçimlerinde; ikisi de taranır.
    variants = [n for n in names if n.startswith(base.lower() + "-") or n.startswith(stem.lower() + "-")]
    if variants:
        def _suf(n):
            mm = SUF_RE.search(n)
            return int(mm.group(1)) if mm else -1
        best = max(variants, key=_suf)
        rels = sorted(names[best.lower()])
        new = os.path.relpath(os.path.join(SITE, rels[0]), src_dir).replace(os.sep, "/")
        counts["varyant"] += 1
        return (new + (query or "")).encode("latin-1")

    # R3: minimal yer tutucu (değer değişmez)
    if ensure_stub(target):
        counts["stub"] += 1
        counts["stub" + ext.lower()] += 1
    return raw


def process_file(fp, names, counts):
    with open(fp, "rb") as f:
        data = f.read()
    src_dir = os.path.dirname(fp)
    out = bytearray()
    last = 0
    changed = False
    for m in ATTR_RE.finditer(data):
        new = process_value(m.group(1), src_dir, names, counts)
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


def collect_urls(files):
    """Düzeltme SONRASI iç referansları kök-göreli URL kümesine çevirir."""
    urls = set()
    for fp in files:
        src_dir = os.path.dirname(fp)
        with open(fp, "rb") as f:
            data = f.read()
        for m in ATTR_RE.finditer(data):
            s = m.group(1).decode("latin-1")
            if s.startswith("#") or SCHEME_RE.match(s):
                continue
            mm = SPLIT_RE.match(s)
            path, query, _frag = (mm.group(1), mm.group(2), mm.group(3)) if mm else ("", "", "")
            if not path:
                continue
            if path.startswith("/"):
                target = os.path.normpath(os.path.join(SITE, path.lstrip("/")))
            else:
                target = os.path.normpath(os.path.join(src_dir, path))
            if not (target == SITE or target.startswith(SITE + os.sep)):
                continue  # kök dışına çıkan — yerel taramada 404 olur, rapora düşer
            rel = os.path.relpath(target, SITE).replace(os.sep, "/")
            url = "/" + rel if rel != "." else "/"
            urls.add(url + (query or ""))
    return urls


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass
    def log_error(self, format, *args):
        pass
    def log_request(self, code="-", size="-"):
        pass


def crawl(urls):
    """Yerel http.server ile tüm iç URL'leri dolar; kırılanları döndürür."""
    handler = partial(_Quiet, directory=SITE)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    srv.handle_error = lambda request, client_address: None  # client status'ları zaten kayıtlı
    broken = []
    try:
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        port = srv.server_address[1]
        opener = urllib.request.build_opener()
        for u in sorted(urls):
            try:
                r = opener.open(f"http://127.0.0.1:{port}{u}", timeout=10)
                r.close()
            except HTTPError as e:
                broken.append((u, str(e.code)))
            except (URLError, OSError) as e:
                broken.append((u, type(e).__name__))
    finally:
        srv.shutdown()
        srv.server_close()
    return broken


def main():
    if not os.path.isdir(SITE):
        print(f"/site kökü bulunamadı: {SITE}", file=sys.stderr)
        return 2
    os.makedirs(TOOLS, exist_ok=True)
    names = build_index()
    files = html_files()
    counts = collections.Counter()
    changed = 0
    for fp in files:
        if process_file(fp, names, counts):
            changed += 1
    urls = collect_urls(files)
    broken = crawl(urls)
    with open(REPORT, "w", encoding="utf-8") as f:
        for u, st in broken:
            f.write(f"{u}\t{st}\n")
    stub_ext = sorted((k[4:], v) for k, v in counts.items() if k.startswith("stub") and k != "stub")
    print(f"site kökü      : {SITE}")
    print(f"taranan html   : {len(files)} (içinde değişiklik: {changed})")
    print(f"R1 .php→.html  : {counts['php_html']} (yetim .php yer tutucu: {counts['yetim_php']})")
    print(f"R2 zaman damg. : {counts['varyant']}")
    print(f"R3 yer tutucu  : {counts['stub']} {dict(stub_ext) if stub_ext else ''}")
    print(f"kök dışı referans: {counts['disari']}")
    print(f"http server     : {len(urls)} iç URL → kırık: {len(broken)}")
    print(f"rapor           : {REPORT}")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())