# Kavşak izleme

Grafana’ya ek olarak çalışan bu ekran, Kafka’daki ham ölçümleri ve SUMO’nun uyguladığını doğruladığı plan değişikliklerini gösterir. Docker Compose ile [yerel ekranı](http://localhost:8080/) açın. Çizgiler son 60 simülasyon saniyesindeki kuyruğu ortak ölçekte gösterir. Tablodan bir kavşak seçilebilir. Görünümü duraklatmak simülasyonu durdurmaz.

Yerel deneylerden sonra kayıtlı koşuyu 10 kat hızla oynatmak için proje kökünden çalıştırın.

```sh
python -m dashboard --replay results/replay.ndjson --rate 10 --port 8080
```

Tekrar modunda yalnızca Python standart kütüphanesi gerekir. Ekranda “Tekrar” görünür. Bu modda süreler yerel çalıştırmaya aittir ve Kafka veya Spark gecikmesini göstermez. Canlı ekran için Kafka bağlantısı, RAW_TOPIC ve APPLIED_TOPIC Compose üzerinden ayarlanır. Farklı bir ağ için LOCATION, CORRIDOR ve JUNCTION_NAMES (kimlikten sokak adına JSON sözlüğü) değişkenlerini dashboard servisine ekleyin.

- GET /api/state en son koşunun ölçümlerini ve son 100 değişikliği verir.
- GET /healthz web sunucusunun yanıtını denetler. Kafka akışı beş saniye kesilirse sayfada uyarı görünür.
- Eksik örnek sayısı her kavşakta gözlenen ardışık zamanlar arasındaki boşlukların toplamıdır.
- Uçtan uca gecikme, komutun dayandığı son örneğin üretimi ile planın uygulanması arasındaki gerçek zaman farkıdır.

Testler proje kökünden çalıştırılır.

```sh
python -m unittest dashboard.test_monitor -v
node --check dashboard/public/app.js
```

Kartlarda ana yol ve yan yol kuyrukları ayrı gösterilir. Çizginin değeri iki yönün toplamıdır. Normal plan yeşil, ana yol önceliği (priority) sarı ve yan yol önceliği (cross) mor etiket taşır.
