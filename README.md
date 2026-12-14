# gapgrup — eski gapgrup.com sitesinin Wayback kurtarımı

Bu depo, eski **gapgrup.com** (Gap Grup) sitesinin web arşivinden (web.archive.org) kurtarılan herkese açık arşividir. Kurtarma 14 Aralık 2026'da yapıldı; yöntem: Wayback CDX sorgusu + `id_` çekimi (orijinal baytlar, Wayback yeniden yazımı/enjeksiyonu yok).

## İçerik

- Kök sayfalar (PHP sayfaları `.html` olarak kurtarıldı): `ana-sayfa`, `hakkimizda`, `hizmetlerimiz`, `kurumsal`, `markalarimiz`, `duyurular`, `haberler`, `enerji`, `solar-altyapi`, `galvaniz-celik`, `pano`, `tava`, `iletisim` — 2022-2025 yakalamaları.
- `arsiv-2003/` — 2003-2005 dönem arşivi (ana sayfa yakalamaları, robots.txt, index.swf, pz_chromeless js).
- `katalog/` — gap-grup, gap-enerji, gap-solar katalog yönlendirme sayfaları.
- `kurtarim/` — kurtarma ağacı: `sayfalar/` (12 sayfa), `katalog/`, `tarihce/` (2003-2005), `varlik/` (css/js), `logo/GAP_SOLAR_2024_LOGO.pdf`.
- `assets/` — css/js varlıkları (bootstrap, jquery, isotope, slick, magnific-popup, metismenu, animate) + `style.css`.
- `araclar/` — kurtarma araçları (cek.sh, cek-duz.sh, cek-arsiv.sh, temizle.sh) ve CDX manifestleri (yol-listesi*.tsv, cdx-*.txt/tsv).
- `wayback-indeksi.md` — tam dosya indeksi: her dosya için kaynak URL, Wayback zaman damgası ve boyut.

## Notlar

- Her kurtarılmış HTML'in ilk çocuğu `<base href="https://www.gapgrup.com/">` taşır; göreli başvurular orijinal kökene çözülür.
- Enjeksiyon taraması (`_static.archive.org`, `_wab`, `highlight`): 52 HTML dosyasında 0 eşleşme.
- Konak sunucusu 404 gövdeleri (imza: onlinegroup.net) Wayback enjeksiyonu değil, o dönemdeki gerçek HTTP yanıtlarıdır; site arşivi kanıtı olarak korundu.

Depo: https://github.com/ajansmobil/gapgrup (public)