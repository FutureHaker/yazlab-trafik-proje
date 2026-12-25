# Trafik sinyal kontrolü

Yazılım Geliştirme I · Proje II

Manhattan’daki üç bağlantılı kavşakta aynı talep altında sabit ve eşik tabanlı sinyal planlarını karşılaştırıyoruz.

```mermaid
flowchart LR
  S[SUMO] <-->|TraCI| P[Python]
  P --> R[(traffic.raw)]
  R --> A[Spark Structured Streaming]
  A --> M[(traffic.metrics)]
  M --> C[Kontrol]
  C --> K[(traffic.commands)]
  K --> P
  P --> U[(traffic.applied)]
  U --> D[Dashboard]
  R --> D
  M --> B[Arşiv]
  U --> B
  B --> H[(ClickHouse)]
  H --> G[Grafana]
```

## Kayıtlı gösterim

Deney çıktıları mevcutsa Python ile `python -m dashboard --replay results/replay.ndjson --rate 10` komutunu çalıştırıp [ekranı açın](http://localhost:8080). Bu gösterim son deneyi bir dakikada oynatır. Çıkmak için Ctrl+C kullanın.

## Başlatma

Docker Compose v2 ve Linux konteynerleri gerekir. İlk kurulumda imajlar, Spark Kafka bağlantısı ve Grafana ClickHouse eklentisi internetten indirilir. Proje kökünde çalıştırın.

```sh
docker compose up --build
```

[Canlı ekran](http://localhost:8080) saniyelik örnekleri, [Grafana](http://localhost:3000/d/trafik) tamamlanan pencereleri ve plan değişikliklerini gösterir. İlk Spark işi başlayana kadar Grafana boş kalabilir. Üç kavşak için grafikler ve tablolar son koşuya aittir. Trafik üreticisi 600 saniyede biter, diğer servisler açık kalır.

```sh
docker compose ps -a
docker compose logs spark control simulation archive
docker compose run --rm -e SCENARIO=side -e MODE=fixed -e SEED=22 simulation
docker compose down
```

ClickHouse verileri adlandırılmış diskte kalır. Portlar yalnızca yerel bilgisayara açılır. Varsayılan parolalar yerel deneme içindir. Gerekirse ilk başlatmadan önce .env dosyasında CH_PASSWORD ve GF_PASSWORD tanımlayın.

## Deney

| Senaryo | Ana yol | Yan yol |
|---|---:|---:|
| normal | 420 | 180 |
| surge | 1040 | 180 |
| side | 420 | 860 |

Değerler şerit başına araç/saat cinsindendir. Artışlar sürenin %20–80 aralığındadır. Bir koşuda bir saniye için her şeritte araç üretme olasılığı talep / 3600 değeridir. [Ağ tanımı](sim/corridor.json) üç kavşağın konumunu, şeritleri, planları ve talebi içerir. Kaynak [OpenStreetMap katılımcıları](https://www.openstreetmap.org/way/496989355), [ODbL](https://www.openstreetmap.org/copyright). Düz geçişler modellenir, dönüşler ve yayalar kapsam dışıdır.

Tüm servislerle deney için önce normal gösterimi durdurun. Python 3.12 ve Docker Compose ile aşağıdaki komutları sırayla çalıştırın. Aynı anda başka bir simülasyon başlatmayın. Varsayılan hızda yaklaşık üç saat sürer.

```sh
docker compose down
python experiments.py
python compare.py results/live/runs.csv
docker compose down
```

Yerel karşılaştırma için Kafka, Spark ve Docker gerekmiyor. Windows üzerinde Python 3.12 veya daha yeni bir sürüm kullanın.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r sim/requirements.txt
python -m sim.experiment
python compare.py
python -m dashboard --replay results/replay.ndjson --rate 10
```

Her iki yöntemde de normal, yan yol ve ana yol senaryoları için 11, 22, 33 tohumları kullanılır. Her çift aynı rotalarla ve başlangıç fazıyla başlar. Yerel deneyde rota dosyası iki kez okunur. Canlı deneyde aynı tohumla yeniden üretilir. Yerel sonuçlar results, dağıtık sonuçlar results/live altındadır. runs.csv tekil koşuları, comparison.csv ortalamaları ve 100 × (adaptif − sabit) / sabit değişimini verir. Sıfır tabanda yüzde tanımsızdır.

Bekleme, seyahat, hız ve duruş tamamlanan yolculuklara aittir. Throughput tamamlanan araç sayısıdır. Kuyruk tüm kavşak ve saniyelerin ortalamasıdır. Gecikme, karara neden olan pencerenin son örneğinden TraCI onayına kadar ölçülür. Değişiklik yoksa boş bırakılır. Yerel hız ve süreklilik örnek üretimini, canlı deneyde ise ClickHouse’a ulaşan tam pencerelerdeki kayıtları ölçer. Eksik pencereler süreklilik oranını düşürür. Yerel sonuçlar ağ gecikmesini içermez.

## Kontrol

| .env | Varsayılan | İşlev |
|---|---|---|
| SCENARIO / MODE | surge / adaptive | normal, surge, side ve fixed, adaptive |
| SEED / DURATION | 11 / 600 | Tohum ve saniye |
| STEP_DELAY | 1 | Bir simülasyon adımının hedef gerçek süresi (s) |
| WINDOW_SECONDS | 5 | Çakışmayan pencere (s) |
| LOW_QUEUE / HIGH_QUEUE | 3 / 8 | Düşük ve yüksek kuyruk sınırları |
| HIGH_WINDOWS | 2 | Arka arkaya yüksek pencere sayısı |
| MIN_INTERVAL | 60 | İki değişim arasındaki en kısa süre (s) |

Kuyruk 8 veya üzerindeyse yüksek, 3 veya altındaysa düşük, aradaysa ortadır. İki ardışık yüksek pencerede son 60 saniyedeki ana ve yan yol kuyruk ortalamaları ayrı toplanır. Kuyruğu daha büyük olan yönün yeşili 27 saniyeden 39 saniyeye çıkar, diğer yön 15 saniyeye iner. Eşitlikte ana yol seçilir. Düşük yoğunlukta süre koşulu sağlanınca normal plana dönülür. Sabit modda komut üretilmez. Ağ değişikliği için sim/corridor.json ve dashboard/settings.py dosyalarını birlikte düzenleyin. Deney betiği üç kavşak için ayarlanmıştır.

Kafka konuları RAW_TOPIC, METRICS_TOPIC, COMMAND_TOPIC ve APPLIED_TOPIC ile değiştirilir. Varsayılanlar şemada yer alır. Servisler arası adres kafka:9092, ClickHouse tablosu default.traffic. [Spark](stream/README.md) ve [ekran](dashboard/README.md) ayrıntıları ilgili dizinlerdedir.

## Kontrol komutları

```sh
docker compose config --quiet
python -m unittest control.test_policy dashboard.test_monitor test_compare sim.test_simulation
node --check dashboard/public/app.js
```

Simülasyon testleri için SUMO kurulumu gerekir. [Model ve harita](sim/README.md) bölümünde ağın SUMO-GUI için dışa aktarılması açıklanmıştır.

## Yerel sonuçlar

İlk denemede toplam kuyruk arttığında yalnızca ana yola öncelik verilmesi yan yol senaryosunda beklemeyi %87,26 artırdı. Bu denemenin özetleri initial_runs.csv ve initial_comparison.csv dosyalarında bulunur. Yönlerin ayrı değerlendirildiği son deneyin [karşılaştırması](results/comparison.csv) aşağıdadır.

| Senaryo | Bekleme | Kuyruk | Tamamlanan yolculuk |
|---|---:|---:|---:|
| Normal | −%5,76 | −%5,58 | −%0,94 |
| Ana yol artışı | −%16,17 | −%6,37 | −%0,55 |
| Yan yol artışı | −%5,92 | −%4,55 | −%0,31 |

Bu sonuçlar yerel SUMO deneyine aittir. Bekleme azalırken tamamlanan yolculuk sayısı da hafifçe düşmüştür. Dağıtık akış gecikmesi ayrıca ölçülmelidir.
