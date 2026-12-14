#!/usr/bin/env bash
# temizle.sh — kurtarım ağacını temizler: boş dosyalar, Wayback hata sayfaları,
# artık uzantılar (.tmp/.wavb/*~) silinir; aynı içeriğin kopyaları (sha256) RAPORLANIR.
#
# Kullanım:
#   bash temizle.sh          # temizle + özet
#   bash temizle.sh --kuru   # yalnız silinecekleri listele
#
# Not: kurtarımın kanıtıdır — silme yalnız boş/bozuk/artaık dosyalara uygulanır,
# benzersiz içeriğe sahip gerçek dosyalara asla dokunulmaz.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KOK="$SCRIPT_DIR/.."
KURTARIM="$KOK/kurtarim"

KURU=0
[ "${1:-}" = "--kuru" ] && KURU=1

[ -d "$KURTARIM" ] || { echo "HATA: kurtarım ağacı yok: $KURTARIM (önce cek.sh)" >&2; exit 1; }

silinen=0; boyut=0

# 1) Boş (0 bayt) dosyalar
while IFS= read -r -d '' f; do
  if [ "$KURU" -eq 1 ]; then echo "KURU silinecek (boş): ${f#$KURTARIM/}"; else rm -f "$f"; echo "sildi (boş): ${f#$KURTARIM/}"; fi
  silinen=$((silinen+1))
done < <(find "$KURTARIM" -type f -empty -print0)

# 2) Wayback hata/artık sayfaları (bilinen hata imzaları)
while IFS= read -r -d '' f; do
  if LC_ALL=C grep -qE "doesn't have an archive of|An error occurred while fetching|Wayback Machine has not archived" "$f" 2>/dev/null; then
    if [ "$KURU" -eq 1 ]; then echo "KURU silinecek (hata sayfası): ${f#$KURTARIM/}"; else rm -f "$f"; echo "sildi (hata sayfası): ${f#$KURTARIM/}"; fi
    silinen=$((silinen+1))
  fi
done < <(find "$KURTARIM" -type f \( -name '*.html' -o -name '*.txt' \) -print0)

# 3) Artık uzantılar / yarı kalmış indirmeler
while IFS= read -r -d '' f; do
  if [ "$KURU" -eq 1 ]; then echo "KURU silinecek (artık): ${f#$KURTARIM/}"; else rm -f "$f"; echo "sildi (artık): ${f#$KURTARIM/}"; fi
  silinen=$((silinen+1))
done < <(find "$KURTARIM" -type f \( -name '*.tmp' -o -name '.cek.*' -o -name '*.wavb' -o -name '*~' \) -print0)

# 4) Yinelenen içerik raporu (silmez — karar insanda/Arda'da)
echo "--- sha256 yinelenenleri (silinmedi) ---"
find "$KURTARIM" -type f -print0 | xargs -0 -r sha256sum 2>/dev/null | sort | awk '
  {h[$1]=h[$1] " " $2; c[$1]++}
  END{for (k in c) if (c[k]>1) {n=split(h[k],a," "); printf "%s x%d:%s\n", substr(k,1,12), c[k], h[k]}}' | sed 's#'"$KURTARIM"'/##g'

dosya_sayisi=$(find "$KURTARIM" -type f | wc -l)
echo "özet: silinen=$silinen, ağaçta kalan dosya=$dosya_sayisi"
