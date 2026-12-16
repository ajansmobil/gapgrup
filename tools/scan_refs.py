#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scan_refs.py — gapgrup-eski yerel kopyası: resim/iç-bağlantı/sayfa referans taraması.

İş (16 Ara 2026): site kökündeki (tools/'ın bir üst dizini) TÜM HTML
sayfalarındaki referansları çıkar; diskte olmayan (ölü) olanların listesini üret.

Referans kaynakları (dosya başına taranır):
  A. öznitelik değerleri: href, src, action, data, poster — fix_links.py ile
     aynı desen (data-src= gibi türevler src/data alternatifinden yakalanır)
  B. CSS url(...) — style="..." öznitelikleri ve <style> blokları (tam dosya)
  (#parça ve dış referanslar — http:, https:, //, mailto:, tel:, javascript:,
   data:, blob: — ölü sayılmaz; dış olanlar refs.csv'de durum=disari.)

İç referans disk göre çözülür:
  /yol        → site-kökü/yol
  göreli-yol  → kaynak dosyanın dizini + yol
  durum=var   : çözülen yol diskte var (dosya VEYA dizin)
  durum=eksik : yok → tools/eksikler.txt'e yazılır

Çıktılar (tools/ içine yazılır; deterministik + idempotent — aynı girdi → aynı çıktı):
  refs.csv      kaynak,ozellik,ham,cozum,durum  (tam envanter, sıralı)
  eksikler.txt  ölü referans başına bir satır: cozum\tkaynak\tham (sıralı)

KUM KURALI notu: betik salt-okunur tarar; HTML'i DEĞİŞTİRMEZ.
CWD'den bağımsız (site kökü betiğin kendi konumundan bulunur).
Çıkış: tarama tamamlandıysa daima 0 (ölü liste işin ürünüdür, arıza değil);
       site kökü bulunamazsa 2.
"""
import csv
import os
import re
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(TOOLS)
REFS = os.path.join(TOOLS, "refs.csv")
EKSIK = os.path.join(TOOLS, "eksikler.txt")

ATTR_RE = re.compile(r"(href|src|action|data|poster)\s*=\s*[\"']?([^\"'\s>]+)", re.I)
URL_RE = re.compile(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", re.I)
SCHEME_RE = re.compile(r"^(?:https?:|ftp:|mailto:|tel:|javascript:|data:|blob:|//)", re.I)


def resolve(src_dir, raw):
    """raw → (cozum, durum) veya None (parça/boş → dosya referansı değil).

    cozum: site-köküne göreli iç yol ya da dış adresin ham değeri.
    durum: var | eksik | disari.
    """
    p = raw.split("?", 1)[0].split("#", 1)[0]
    if not p:
        return None
    if SCHEME_RE.match(p):
        return raw, "disari"
    if p.startswith("/"):
        rel = os.path.normpath(p.lstrip("/"))
    elif src_dir:
        rel = os.path.normpath(os.path.join(src_dir, p))
    else:
        rel = os.path.normpath(p)
    rel = rel.replace(os.sep, "/").lstrip("/")
    if not rel or rel == ".":
        rel = ""  # site kökü
    if rel.startswith("../") or rel == "..":
        return rel, "disari"  # kök dışına kaçış → fix_links ile aynı muamele
    target = os.path.join(SITE, rel) if rel else SITE
    return (rel if rel else "/"), ("var" if os.path.exists(target) else "eksik")


def main():
    if not os.path.isdir(SITE):
        print("site kökü bulunamadı: " + SITE, file=sys.stderr)
        return 2

    htmls = []
    for dp, dn, fn in os.walk(SITE):
        dn[:] = [d for d in dn if d != ".git"]
        for f in fn:
            if f.lower().endswith((".html", ".htm")):
                htmls.append(os.path.join(dp, f))
    htmls.sort()

    rows = []   # (kaynak, ozellik, ham, cozum, durum)
    eksik = []  # (cozum, kaynak, ham)
    for fp in htmls:
        with open(fp, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        kaynak = os.path.relpath(fp, SITE).replace(os.sep, "/")
        src_dir = os.path.dirname(kaynak)  # kök dosyada "" → göreli yol köke göre çözülür

        def add(ozellik, ham):
            r = resolve(src_dir, ham)
            if r is None:
                return
            cozum, durum = r
            rows.append((kaynak, ozellik, ham, cozum, durum))
            if durum == "eksik":
                eksik.append((cozum, kaynak, ham))

        for m in ATTR_RE.finditer(text):
            add(m.group(1).lower(), m.group(2))
        for m in URL_RE.finditer(text):
            add("css-url", m.group(1))

    rows.sort(key=lambda r: (r[0], r[1], r[2]))
    eksik.sort(key=lambda r: (r[0], r[1], r[2]))

    with open(REFS, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["kaynak", "ozellik", "ham", "cozum", "durum"])
        w.writerows(rows)

    with open(EKSIK, "w", encoding="utf-8", newline="") as fh:
        for cozum, kaynak, ham in eksik:
            fh.write("%s\t%s\t%s\n" % (cozum, kaynak, ham))

    n_var = sum(1 for r in rows if r[4] == "var")
    n_eksik = sum(1 for r in rows if r[4] == "eksik")
    n_dis = sum(1 for r in rows if r[4] == "disari")
    print("HTML: %d  referans: %d  var: %d  eksik: %d  disari: %d"
          % (len(htmls), len(rows), n_var, n_eksik, n_dis))
    print("yazıldı: " + REFS)
    print("yazıldı: " + EKSIK)
    return 0


if __name__ == "__main__":
    sys.exit(main())
