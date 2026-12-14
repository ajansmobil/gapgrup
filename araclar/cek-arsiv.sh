#!/usr/bin/env bash
# cek-arsiv.sh — Wayback CDX listesinin ESKİ DÖNEM (2003-2005) kayıtlarını arşiv ağacına çeker.
#
# Görev: g-20261214-28b5/2-0 — «Wayback CDX listesindeki URL'leri (robots.txt, index.swf,
#        2003-2004 sayfaları) arşiv ağacına çek».
#        CDX listesinde eski dönem 44 kayıt var (2003-2004: 41 + 2005 robots: 3);
#        her kayıt çekilir ve cdx-kayit.tsv'ye İşlenir: başarı «ok», başarısızlık «hata».
#
# Kaynak liste: cdx-gapgrup.txt (1-0 adımının çektiği gerçek Wayback CDX kaydı;
#   canlı CDX API ile çapraz doğrulandı: cdx-ozse-canli-2003-2004.txt, 41 satır, birebir).
# Çekim: https://web.archive.org/web/<ts>id_/<orijinal_url>
#   (id_ = Wayback'in orijinal baytları; -L, Wayback'in 302→gerçek kayıt yönlendirmesini takip eder.)
# Çıktılar (hepsi gapgrup-eski/ altında, göreli):
#   arsiv-2003/<yıl>/<ad>-<ts>.<uzantı>  — çekilen dosyalar (404 yakalamalar ağaca yazılmaz)
#   araclar/cdx-kayit.tsv                 — çekim kaydı; 2. alan = durum (ok/hata)
#   robots.txt                             — en yeni başarılı eski dönem robots.txt yakalaması
#
# Kullanım: bash cek-arsiv.sh [bekleme-sn]   (varsayılan 1.0)
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GOSTE="$SCRIPT_DIR/.."          # gapgrup-eski/ — TSV/arsiv yolları bu köke göreli
ARSIV="$GOSTE/arsiv-2003"
CDX="$SCRIPT_DIR/cdx-gapgrup.txt"
KAYIT="$SCRIPT_DIR/cdx-kayit.tsv"
BEKLEME="${1:-1.0}"

[ -f "$CDX" ] || { echo "HATA: CDX listesi yok: $CDX" >&2; exit 1; }
mkdir -p "$ARSIV"

printf 'orijinal_url\tdurum\twayback_ts\tcdx_status\tbayt\tyerel_dosya\tnot\n' > "$KAYIT"

toplam=0; ok=0; hata=0
robots_en_iyi_ts=""; robots_dosya=""

while read -r ts url cdxstatus mime _rest; do
  case "$ts" in 2003*|2004*|2005*) ;; *) continue ;; esac
  [ -n "${ts:-}" ] || continue
  toplam=$((toplam+1))
  yil="${ts:0:4}"

  # URL yolu → yerel ad (kök "/" → ana-sayfa; uzayı korunur; ts eki koşulla izlenebilirlik)
  yol="${url#*://}"; yol="${yol#*/}"
  if [ -z "$yol" ]; then
    ad="ana-sayfa-$ts.html"
  else
    case "$yol" in
      *.html) ad="${yol%.html}-$ts.html" ;;
      *.swf)  ad="${yol%.swf}-$ts.swf" ;;
      *.txt)  ad="${yol%.txt}-$ts.txt" ;;
      *)      ad="${yol}-$ts" ;;
    esac
  fi
  yerel="arsiv-2003/$yil/$ad"

  baglanti="https://web.archive.org/web/${ts}id_/${url}"
  mkdir -p "$ARSIV/$yil"
  gecici="$(mktemp "$ARSIV/$yil/.cek.XXXXXX")"

  if kod=$(curl -sS -L --fail --max-time 90 --retry 3 --retry-delay 5 -w '%{http_code}' -o "$gecici" "$baglanti" 2>/dev/null); then
    bayt=$(wc -c < "$gecici" | tr -d ' ')
    if [ "${bayt:-0}" -gt 0 ]; then
      mv "$gecici" "$GOSTE/$yerel"
      ok=$((ok+1))
      if [ "$cdxstatus" = "302" ]; then
        not="cdx 302 → takip edildi, HTTP $kod"
      else
        not="cdx $cdxstatus, HTTP $kod"
      fi
      printf '%s\tok\t%s\t%s\t%s\t%s\t%s\n' "$url" "$ts" "$cdxstatus" "$bayt" "$yerel" "$not" >> "$KAYIT"
      # robots.txt seçimi: en yeni başarılı eski dönem yakalaması kök robots.txt olur
      if [ "$yol" = "robots.txt" ]; then
        if [[ "$ts" > "$robots_en_iyi_ts" ]]; then robots_en_iyi_ts="$ts"; robots_dosya="$GOSTE/$yerel"; fi
      fi
      echo "ok: $yerel ($bayt bayt) <- $ts"
    else
      rm -f "$gecici"
      hata=$((hata+1))
      printf '%s\thata\t%s\t%s\t0\t-\tcdx %s ama govde bos (HTTP %s)\n' "$url" "$ts" "$cdxstatus" "$kod" >> "$KAYIT"
      echo "HATA: bos govde: $url @ $ts (HTTP $kod)" >&2
    fi
  else
    rm -f "$gecici"
    hata=$((hata+1))
    printf '%s\thata\t%s\t%s\t0\t-\tcekim basarisiz (HTTP %s)\n' "$url" "$ts" "$cdxstatus" "${kod:-000}" >> "$KAYIT"
    echo "HATA: $url @ $ts (HTTP ${kod:-000})" >&2
  fi
  sleep "$BEKLEME"
done < "$CDX"

# kök robots.txt: en yeni başarılı eski dönem yakalaması
if [ -n "$robots_dosya" ] && [ -s "$robots_dosya" ]; then
  cp "$robots_dosya" "$GOSTE/robots.txt"
  echo "robots.txt <- $robots_en_iyi_ts yakalaması ($(wc -c < "$GOSTE/robots.txt" | tr -d ' ') bayt)"
else
  echo "UYARI: robots.txt yakalaması bulunamadı" >&2
fi

find "$ARSIV" -type f -name '.cek.*' -delete 2>/dev/null
echo "özet: toplam=$toplam ok=$ok hata=$hata"
[ "$ok" -ge 20 ] && echo "olcut: ok esigi saglandi ($ok >= 20)" || echo "olcut: OK! ($ok < 20)"
exit 0
