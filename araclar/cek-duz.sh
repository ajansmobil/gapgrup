#!/usr/bin/env bash
# gapgrup-eski Wayback kurtarimi — DÜZ (flat) yerlesim.
# yol-listesi-duz.tsv'deki 2022-2025 (20250708) yeni-donem satirlarini indirir.
# Her dosya orijinal baytlariyla (id_) cekilir; yeniden yazim yoktur.
# Hedef yerlesim (dogrulama komutu bunu arar):
#   gapgrup-eski/*.html            (PHP sayfaları .html)
#   gapgrup-eski/GAP_SOLAR_2024_LOGO.pdf
#   gapgrup-eski/assets/{css,js}/*  (+ assets/style.css)
#   gapgrup-eski/katalog/*/index.html
# Kullanim:  bash cek-duz.sh [--kuru] [--zorla] [--bekleme S]
set -u
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TSV="$SCRIPT_DIR/yol-listesi-duz.tsv"
KAYIT="$SCRIPT_DIR/cdx-duz-kayit.tsv"
GOSTE="$SCRIPT_DIR/.."          # gapgrup-eski/ — TSV'deki yerel_yol bu koke goreli
KURU=0; ZORLA=0; BEKLEME=1.5
while [ $# -gt 0 ]; do case "$1" in
  --kuru) KURU=1 ;; --zorla) ZORLA=1 ;;
  --bekleme) shift; BEKLEME="${1:-1.5}" ;;
  *) echo "bilinmeyen: $1" >&2; exit 2 ;; esac; shift; done

[ -f "$TSV" ] || { echo "HATA: $TSV yok" >&2; exit 1; }
H=0; OK=0; ATT=0; VAR=0; HATA=0; ANA_HATA=0
sayac_toplam() { awk 'NR>1{n++} END{print n+0}' "$TSV"; }
TOPLAM=$(sayac_toplam)
echo "cek-duz: $TOPLAM satir, hedef=$GOSTE, kuru=$KURU, zorla=$ZORLA"

# Kayit basligi (append; her kosida satir eklenir)
if [ ! -s "$KAYIT" ]; then
  printf 'orijinal_url\tdurum\twayback_ts\tbayt\tyerel_dosya\tnot\n' > "$KAYIT"
fi

while IFS=$'\t' read -r yerel tip orijinal ts rol not; do
  [ -z "$yerel" ] && continue
  case "$yerel" in yerel_yol|\#*) continue ;; esac   # baslik/yorum atla
  [ "$orijinal" != "${orijinal#http}" ] || { echo "SATIR HATALI (url yok): $yerel" >&2; H=$((H+1)); continue; }
  hedef="$GOSTE/$yerel"
  if [ -s "$hedef" ] && [ "$ZORLA" -eq 0 ]; then
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$orijinal" "var" "$ts" "$(stat -c%s "$hedef" 2>/dev/null)" "$yerel" "zaten mevcut" >> "$KAYIT"
    VAR=$((VAR+1)); continue
  fi
  if [ "$KURU" -eq 1 ]; then
    printf 'KURU: %s <- %s\n' "$yerel" "https://web.archive.org/web/${ts}id_/${orijinal}"
    OK=$((OK+1)); continue
  fi
  url="https://web.archive.org/web/${ts}id_/${orijinal}"
  mkdir -p "$(dirname "$hedef")"
  if curl -sS --compressed -L --fail --max-time 90 --retry 2 --retry-delay 5 -o "$hedef" "$url" 2>>"$KAYIT.err"; then
    boy=$(stat -c%s "$hedef" 2>/dev/null || echo 0)
    if [ "$boy" -gt 0 ]; then
      printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$orijinal" "ok" "$ts" "$boy" "$yerel" "$rol" >> "$KAYIT"
      OK=$((OK+1)); printf 'OK  %-40s %8s bayt\n' "$yerel" "$boy"
    else
      printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$orijinal" "BOS" "$ts" 0 "$yerel" "$rol" >> "$KAYIT"
      HATA=$((HATA+1)); [ "$rol" = "ana" ] && ANA_HATA=$((ANA_HATA+1)); echo "BOS: $yerel" >&2
    fi
  else
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$orijinal" "HATA" "$ts" 0 "$yerel" "$rol" >> "$KAYIT"
    HATA=$((HATA+1)); [ "$rol" = "ana" ] && ANA_HATA=$((ANA_HATA+1)); echo "HATA: $yerel ($url)" >&2
  fi
  ATT=$((ATT+1)); sleep "$BEKLEME"
done < "$TSV"

echo "cek-duz bitti: ok=$OK mevcut=$VAR hata=$HATA satir-hatali=$HATA ana-hata=$ANA_HATA"
if [ "$ANA_HATA" -gt 0 ]; then echo "ANA rolunde $ANA_HATA hata — kabul olcutu risk altinda" >&2; exit 1; fi
exit 0
