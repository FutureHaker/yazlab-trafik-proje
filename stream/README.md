# Spark Structured Streaming

Kafka kaynağı, her kavşaktan her simülasyon saniyesi için bir JSON örneği alır. Analiz katmanı sinyal planını değiştirmez.

| Ortam değişkeni | Varsayılan | İşlev |
|---|---|---|
| KAFKA_BOOTSTRAP_SERVERS | kafka:9092 | Kafka bağlantısı |
| RAW_TOPIC | traffic.raw | SUMO örnekleri |
| METRICS_TOPIC | traffic.metrics | Tamamlanan pencereler |
| WINDOW_SECONDS | 5 | Pencere genişliği |
| CHECKPOINT_DIR | /tmp/traffic-checkpoint | Spark ilerleme ve durum dizini |

Simülasyon zamanı 1’den başlar. Bir saniye çıkarıldıktan sonra Spark zaman damgasına çevrilir. Böylece ilk pencere 1–5, ikincisi 6–10 saniyeleridir. Hızlandırılmış simülasyon ile gerçek zamanlı simülasyon aynı örnekleri gruplar. Her koşu ve kavşak ayrı tutulur.

Eksik veya tekrarlı saniye içeren bir pencere o güncellemede yayımlanmaz. Tamamlanmış pencerelerde kuyruk, bekleme (sn), hız (m/sn), doluluk (%) ve araç sayısı, saniyelik ölçümlerin aritmetik ortalamasıdır. Plan ve üretim zamanı son saniyeden alınır. Bu nedenle uçtan uca gecikme hesabının başlangıcı son örneğin üretim anıdır. Bir mikro partide birden fazla pencere tamamlanırsa sonuçlar sıralanıp Kafka’ya gönderilir.

Çıktı en az bir kez teslim edilir. Tüketici koşu, kavşak ve simülasyon saniyesiyle tekrarlı kararları engeller. Sonlu deneyler için durum koşu boyunca tutulur. Sürekli üretimde bellek kullanımını sınırlamak için her koşuya özgü bir zaman tabanı ve filigran gerekir. Konteyner silinirse geçici kontrol noktası kaybolur. Kafka geçmişi korunuyorsa yeni işlem en eski kayıttan başlayabilir.

Proje kökünden test komutları

```sh
docker compose build spark
docker compose run --rm --no-deps --entrypoint /opt/spark/bin/spark-submit spark --master "local[2]" test_analysis.py
```

Test, Spark üzerinde sırasız örnekleri, kısmi pencereleri, bozuk JSON verisini ve farklı koşuların ayrılmasını sınar. Kafka gerektirmez.

Her örnekte ana yol (main_queue) ve yan yol (side_queue) kuyrukları ayrı sayılır. İki sayı negatif olamaz ve toplamları queue değerine eşit olmalıdır. Spark her iki yönün ortalamasını ayrı hesaplar. Normal plan normal, ana yol önceliği priority, yan yol önceliği cross olarak aktarılır.
