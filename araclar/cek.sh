#!/usr/bin/env bash
# cek.sh — gapgrup.com Wayback kurtarımı: yol-listesi.tsv'deki satırları indirir.
#
# Kullanım:
#   bash cek.sh              # eksikleri indir (mevcut dosyaya dokunmaz)
#   bash cek.sh --kuru       # yalnız ne indirileceğini yaz, indirme
#   bash cek.sh --zorla      # mevcut dosyaları yeniden indir
#   bash cek.sh --bekleme S  # istekler arası bekleme saniyesi (varsayılan 1.5)
#
# Kaynak: her satır için https://web.archive.org/web/<ts>id_/<orijinal_url>
# (id_ = Wayback'in orijinal baytları, yeniden yazım yok).
# Çıkış: 0 = tüm «ana» satırlar yerinde; 1 = eksik var.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TSV="$SCRIPT_DIR/yol-listesi.tsv"
GOSTE="$SCRIPT_DIR/.."      # gapgrup-eski/ — TSV'deki yerel_yol bu köke göreli
KURTARIM="$GOSTE/kurtarim" # çıktı ağacı (TSV yolları 'kurtarim/...' ile başlar)

KURU=0; ZORLA=0; BEKLEME=1.5
while [ $# -gt 0 ]; do
  case "$1" in
    --kuru) KURU=1 ;;
    --zorla) ZORLA=1 ;;
    --bekleme) BEKLEME="$2"; shift ;;
    *) echo "bilinmeyen seçenek: $1" >&2; exit 2 ;;
  esac
  shift
done

[ -f "$TSV" ] || { echo "HATA: manifest yok: $TSV" >&2; exit 1; }

# Manifest ön doğrulaması: başlık + en az bir satır, her veri satırında >=4 alan.
awk -F'\t' 'NR>1 && NF<4{bad=1} END{exit bad+0}' "$TSV" \
  || { echo "HATA: manifest bozuk (NF<4 satır var)" >&2; exit 1; }

sayac_toplam=0; sayac_indir=0; sayac_var=0; sayac_hata=0; sayac_ana_hata=0

while IFS=$'\t' read -r yerel tip orijinal ts rol not; do
  [ "$yerel" = "yerel_yol" ] && continue          # başlık
  [ -z "${yerel:-}" ] && continue
  sayac_toplam=$((sayac_toplam+1))
  hedef="$GOSTE/$yerel"   # TSV yerel_yol'u gapgrup-eski/ köküne göreli
  baglanti="https://web.archive.org/web/${ts}id_/${orijinal}"

  if [ -s "$hedef" ] && [ "$ZORLA" -eq 0 ]; then
    sayac_var=$((sayac_var+1)); continue
  fi
  if [ "$KURU" -eq 1 ]; then
    echo "KURU: $yerel  <-  $baglanti"
    continue
  fi

  mkdir -p "$(dirname "$hedef")"
  gecici="$(mktemp "$(dirname "$hedef")/.cek.XXXXXX")"
  if curl -sS -L --fail --max-time 90 --retry 2 --retry-delay 5 -o "$gecici" "$baglanti" \
     && [ -s "$gecici" ]; then
    mv "$gecici" "$hedef"
    sayac_indir=$((sayac_indir+1))
    echo "indir: $yerel ($(wc -c < "$hedef") bayt)"
  else
    rm -f "$gecici"
    sayac_hata=$((sayac_hata+1))
    [ "${rol:-ana}" = "ana" ] && sayac_ana_hata=$((sayac_ana_hata+1))
    echo "HATA: $yerel  <-  $baglanti" >&2
  fi
  sleep "$BEKLEME"
done < <(tail -n +2 "$TSV")

echo "özet: toplam=$sayac_toplam indir=$sayac_indir zaten-var=$sayac_var hata=$sayac_hata (ana-hata=$sayac_ana_hata)"
if [ "$KURU" -eq 0 ] && [ "$sayac_ana_hata" -gt 0 ]; then
  exit 1
fi
exit 0
