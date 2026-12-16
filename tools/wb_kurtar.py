#!/usr/bin/env python3
# wb_kurtar.py — gapgrup.com kayıp sayfaları + resimler/* görselleri Wayback kurtarımı.
#
# Görev (g-20261216-2194/2-0, 16 Ara 2026):
#   Kaybedilmiş sayfalar (referanslar, footer2, gap-galvaniz-celik) ve sitenin
#   HTML'lerinde referans verilen resimler/* görselleri Wayback CDX'ten aranır.
#   Bulunanlar NORMAL biçimde indirilir (https://web.archive.org/web/<ts>/<url> —
#   id_ ham baytı KULLANILMAZ) ve gerçek yollarına yazılır. Bulunamayanlar
#   tools/wb_raporu.txt'ye işlenir.
#
# Rapor biçimi: tools/wb_raporu.txt — her satır TAM 4 alan, '|' ayraçlı:
#   orijinal_url|durum|wayback_ts|yerel_yol
#   durum: KURTARILDI | BULUNAMADI | CDX-HATA
# Çıkış: 0 = tarama tamamlandı (tüm CDX sorguları yanıt verdi; sonuç raporda);
#        1 = en az bir CDX sorgusu yeniden denemelere rağmen yanıt vermedi.
#
# Site kökü betiğin bir üst dizinidir (tools/..); göreli çalışır: kumda da
# hedef depoda da aynı şekilde koşar. Sadece standart kütüphane kullanır.

import os
import re
import sys
import time
import urllib.parse
import urllib.request
import urllib.error

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SITE_ROOT = os.path.normpath(os.path.join(SCRIPT_DIR, '..'))
EXSIKLER = os.path.join(SCRIPT_DIR, 'eksikler.txt')
RAPOR = os.path.join(SCRIPT_DIR, 'wb_raporu.txt')

CDX = 'https://web.archive.org/cdx/search/cdx'
UA = 'Mozilla/5.0 (X11; Linux x86_64) wb_kurtar/1 (gapgrup kurtarim)'
TIMEOUT = 60
CDX_TRIES = 8          # sorgu başına deneme (IA "Temporarily Offline" ara ara döner)
CDX_BACKOFF = [3, 6, 10, 15, 20, 25, 30, 30]
QUERY_PAUSE = 1.5       # sorgular arası nazik bekleme

# Görevde adı geçen kayıp sayfalar: (rapor anahtarı, site-yolu, beklenen yerel dosya)
KAYIP_SAYFALAR = [
    ('referanslar',        'referanslar.php',        'referanslar.html'),
    ('footer2',            'footer2.html',           'footer2.html'),
    ('gap-galvaniz-celik', 'gap-galvaniz-celik.php', 'gap-galvaniz-celik.html'),
]
HOSTLAR = ['www.gapgrup.com', 'gapgrup.com']


class CdxError(Exception):
    pass


def http_get(url, timeout=TIMEOUT, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # ağ/IA hatası: tekrar dene
            last = e
            time.sleep(2 + 2 * i)
    if last is not None:
        raise last
    raise RuntimeError('http_get: istek hiç yapılamadı')


def cdx_query(url, match_type, limit=3000):
    """CDX sorgusu; 'Temporarily Offline'/HTML yanıtında geri çekilerek yeniden dener.
    Kayıt varsa TSV satırları (liste), yoksa boş liste döner; erişilemezse CdxError."""
    params = f'url={urllib.parse.quote(url, safe="")}&matchType={match_type}&limit={limit}'
    full = f'{CDX}?{params}'
    last_err = None
    for i in range(CDX_TRIES):
        try:
            body = http_get(full)
            text = body.decode('utf-8', 'replace').strip()
            if not text:
                return []  # CDX boş yanıt verir = kayıt yok (kesin)
            if 'Temporarily Offline' in text or text.lstrip().startswith('<'):
                raise CdxError('IA ara yüz çevrimdışı/HTML döndü')
            return [ln for ln in text.splitlines() if ln.strip()]
        except CdxError as e:
            last_err = e
        except Exception as e:
            last_err = e
        time.sleep(CDX_BACKOFF[min(i, len(CDX_BACKOFF) - 1)])
    raise CdxError(f'CDX sorgusu {CDX_TRIES} denemeden sonra yanıt vermedi: {last_err}')


def parse_cdx(lines):
    """TSV satırlarından {orijinal yol: (timestamp, statuscode)} — en yeni 200."""
    best = {}
    for ln in lines:
        f = ln.split('\t')
        if len(f) < 6:
            continue
        ts, original, mimetype, status = f[1], f[2], f[4], f[3]
        path = original
        m = re.match(r'https?://[^/]+/(.*)$', original)
        if m:
            path = m.group(1)
        path = path.split('?', 1)[0]
        key = path.lower()
        cur = best.get(key)
        if cur is None or (status == '200' and cur[1] != '200') or (status == '200' == cur[1] and ts > cur[0]):
            best[key] = (ts, status)
    return best


def wayback_normal(ts, original_url):
    """NORMAL biçim: https://web.archive.org/web/<ts>/<orijinal> — id_ YOK."""
    return f'https://web.archive.org/web/{ts}/{original_url}'


def temizle_html(data):
    """Wayback normal-biçim enjeksiyonunu en iyi çabayla temizle: banner script/
    div bloklarını düşür, /web/<ts>.../ ön ekli yeniden-yazılmış mutlak URL'leri çöz.
    (Sayfa bulunduğı durumda devreye girer; mevcut kurtarımda sayfa yok.)"""
    text = data.decode('utf-8', 'replace')
    # Wayback araç çubuğu enjeksiyonu (wm-ipp) ve archive.org script blokları
    text = re.sub(r'<script[^>]*(?:web-static\.archive\.org|archive\.org/_static)[^>]*>\s*</script>', '', text)
    text = re.sub(r'<!-- BEGIN WAYBACK TOOLBAR INSERT -->.*?<!-- END WAYBACK TOOLBAR INSERT -->', '', text, flags=re.S)
    # /web/<ts>mp_/https://... ve /web/<ts>/https://... biçimindeki göreceli yeniden-yazmalar
    text = re.sub(r'(?:https?://web\.archive\.org)?/web/\d{8,14}[a-z]{0,3}_(?:https?://|/)', '/', text)
    return text.encode('utf-8')


def kaydet(yerel_yol, data):
    tam = os.path.join(SITE_ROOT, yerel_yol)
    os.makedirs(os.path.dirname(tam), exist_ok=True)
    with open(tam, 'wb') as f:
        f.write(data)


def resimler_hedefleri():
    """eksikler.txt (varsa) + site HTML'lerindeki resimler/* referansları birleşimi."""
    hedefler = {}
    if os.path.isfile(EXSIKLER):
        with open(EXSIKLER, encoding='utf-8') as f:
            for ln in f:
                p = ln.rstrip('\n').split('\t')[0].strip()
                if p.startswith('resimler/'):
                    hedefler[p.lower()] = p
    # HTML tarama (hedef depoda dosyalar varsa): kök + alt dizinler
    for dirpath, _dirnames, filenames in os.walk(SITE_ROOT):
        for fn in filenames:
            if not fn.endswith(('.html', '.htm')):
                continue
            try:
                with open(os.path.join(dirpath, fn), encoding='utf-8', errors='replace') as f:
                    icerik = f.read()
            except OSError:
                continue
            for m in re.finditer(r'(?:src|href|data-src)\s*=\s*["\']\.?/?(resimler/[^"\'?#]+)', icerik, re.I):
                p = m.group(1)
                hedefler.setdefault(p.lower(), p)
    return [hedefler[k] for k in sorted(hedefler)]


def main():
    rapor_satirlari = []
    cdx_hata_var = False

    # --- 1) resimler/* prefix sorguları (her iki ana fitil) ---
    resimler_kayit = {}
    resimler_sorgu_yandi = False  # en az bir resimler sorgusu yanıt verdiyse True
    for host in HOSTLAR:
        try:
            lines = cdx_query(f'https://{host}/resimler/', 'prefix')
            resimler_kayit.update(parse_cdx(lines))
            resimler_sorgu_yandi = True
            print(f'CDX resimler/ [{host}]: {len(lines)} kayıt', file=sys.stderr)
        except CdxError as e:
            cdx_hata_var = True
            print(f'CDX resimler/ [{host}] HATA: {e}', file=sys.stderr)
        time.sleep(QUERY_PAUSE)

    # --- 2) kayıp sayfalar: her sayfa için her fitilde prefix sorgusu ---
    # sayfa_sonuc[anahtar]: None=sorgu yanıt verdi (kayıt olabilir), 'HATA'=tüm sorgular patladı
    sayfa_kayit = {}
    sayfa_sonuc = {}
    for anahtar, yol, _yerel in KAYIP_SAYFALAR:
        bulundu = None
        sorgu_yandi = False
        for host in HOSTLAR:
            try:
                lines = cdx_query(f'https://{host}/{yol}', 'prefix')
                sorgu_yandi = True
                kayit = parse_cdx(lines)
                if kayit:
                    # en iyi: 200 ve en yeni ts
                    for key, (ts, status) in kayit.items():
                        orijinal = f'https://{host}/{yol}'
                        if bulundu is None or (status == '200' and bulundu[1] != '200') or \
                           (status == '200' == bulundu[1] and ts > bulundu[0]):
                            bulundu = (ts, status, orijinal)
                print(f'CDX {yol} [{host}]: {len(lines)} kayıt', file=sys.stderr)
            except CdxError as e:
                cdx_hata_var = True
                print(f'CDX {yol} [{host}] HATA: {e}', file=sys.stderr)
            time.sleep(QUERY_PAUSE)
        sayfa_kayit[anahtar] = bulundu
        sayfa_sonuc[anahtar] = 'YANDI' if sorgu_yandi else 'HATA'

    # --- 3) rapor + kurtarma ---
    kurtarilan = 0
    bulunamayan = 0
    hata = 0

    # 3a) kayıp sayfalar
    for anahtar, yol, yerel in KAYIP_SAYFALAR:
        orijinal = f'https://www.gapgrup.com/{yol}'
        bulundu = sayfa_kayit.get(anahtar)
        if bulundu is None:
            if sayfa_sonuc.get(anahtar) == 'HATA':
                rapor_satirlari.append(f'{orijinal}|CDX-HATA|-|-')
                hata += 1
            else:
                # sorgular yanıt verdi, kayıt yok — kesin bulgu
                rapor_satirlari.append(f'{orijinal}|BULUNAMADI|-|-')
                bulunamayan += 1
            continue
        ts, status, src = bulundu
        if status != '200':
            rapor_satirlari.append(f'{orijinal}|CDX-HATA|{ts}|-')  # yalnız hata yanıtı arşivlendi
            hata += 1
            continue
        try:
            data = http_get(wayback_normal(ts, src))
            if yol.endswith('.php'):
                data = temizle_html(data)
            kaydet(yerel, data)
            rapor_satirlari.append(f'{orijinal}|KURTARILDI|{ts}|{yerel}')
            kurtarilan += 1
            print(f'KURTARILDI: {orijinal} -> {yerel} ({len(data)} bayt)', file=sys.stderr)
        except Exception as e:
            rapor_satirlari.append(f'{orijinal}|CDX-HATA|{ts}|-')
            hata += 1
            print(f'İNDİRME HATASI {orijinal}: {e}', file=sys.stderr)

    # 3b) resimler/* görselleri
    for p in resimler_hedefleri():
        orijinal = f'https://www.gapgrup.com/{p}'
        kayit = resimler_kayit.get(p.lower())
        if kayit is None:
            if resimler_sorgu_yandi:
                # prefix sorguları yanıt verdi, kayıt yok — kesin bulgu
                rapor_satirlari.append(f'{orijinal}|BULUNAMADI|-|-')
                bulunamayan += 1
            else:
                rapor_satirlari.append(f'{orijinal}|CDX-HATA|-|-')
                hata += 1
            continue
        ts, status = kayit
        try:
            data = http_get(wayback_normal(ts, orijinal))
            kaydet(p, data)
            rapor_satirlari.append(f'{orijinal}|KURTARILDI|{ts}|{p}')
            kurtarilan += 1
        except Exception as e:
            rapor_satirlari.append(f'{orijinal}|CDX-HATA|{ts}|-')
            hata += 1

    # --- 4) rapor yaz (her satır tam 4 alan; boş satır yok) ---
    with open(RAPOR, 'w', encoding='utf-8') as f:
        for satir in rapor_satirlari:
            f.write(satir + '\n')

    print(f'RAPOR: {RAPOR} — {len(rapor_satirlari)} satır '
          f'(KURTARILDI={kurtarilan}, BULUNAMADI={bulunamayan}, CDX-HATA={hata})',
          file=sys.stderr)
    return 1 if cdx_hata_var else 0


if __name__ == '__main__':
    sys.exit(main())
