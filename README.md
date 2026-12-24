# İY 0.5 ÜST Scanner — OpenLigaDB bağlantısı

## Kurulum
1. ZIP içeriğini mevcut `hasancansevik-lgtm/iy05ust-scanner` GitHub deposunun kök dizinine yükleyin; mevcut dosyaların üzerine yazın ve `.github/workflows/scan.yml` dosyasını da ekleyin.
2. GitHub → Actions → **Daily Football Data** → **Run workflow** ile ilk çalıştırmayı başlatın.
3. Çalışma bitince `data/latest.json` güncellenir. GitHub Pages aynı depodan yayınlanıyorsa `app.js` üzerinden sonuçlar okunabilir (arayüzde henüz sonuç kartları bağlanmamışsa JSON dosyası doğrudan kontrol edilebilir).

## Veri ve sınırlar
- Kaynak: OpenLigaDB; hesap/API anahtarı yok. Resmî servis 60 istek/dakika sınırı bildirir.
- Kapsam, OpenLigaDB'de sezon verisi bulunan seçili lig kısaltmalarıyla sınırlıdır; liglerin hepsi her sezon bulunmayabilir.
- İlk yarı sonucu `HalfTime` türünden okunur. Son 4 mevcut sezon indirilir.
- Her iki takımın son 30 maçında ilk yarıda en az bir gol olma yüzdesi hesaplanır; iki yüzde ortalanır. Bu değer gerçek/kalibre edilmiş gelecek olasılığı değildir.
- OpenLigaDB maç oranı sağlamaz. Bu nedenle 1.30 minimum oran filtresi doğrulanamaz; bu sürüm oran varmış gibi davranmaz.
- Günlük en fazla 10 aday listelenir; %85 eşiği uygulanır.
