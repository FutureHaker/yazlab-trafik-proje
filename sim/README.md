# 7th Avenue koridoru

Model Manhattan'da güneye giden üç şeritli [7th Avenue](https://www.openstreetmap.org/way/496989355) üzerinde art arda gelen üç sinyalize kavşağı kapsar. Noktalar ve yönler [OpenStreetMap verisinden](https://api.openstreetmap.org/api/0.6/map.json?bbox=-73.9813,40.7640,-73.9797,40.7657) alındı. Kaynak © OpenStreetMap katkıcıları, [ODbL](https://www.openstreetmap.org/copyright).

| Kavşak | Kesişen yol | Modelde enine trafik |
|---|---|---|
| [J1](https://www.openstreetmap.org/node/42440022) | [West 57th Street](https://www.openstreetmap.org/way/5672752) | Her yönde bir şerit |
| [J2](https://www.openstreetmap.org/node/42431549) | [West 56th Street](https://www.openstreetmap.org/way/1442249234) | Doğuya iki şerit |
| [J3](https://www.openstreetmap.org/node/42440020) | [West 55th Street](https://www.openstreetmap.org/way/499172074) | Batıya bir şerit |

`corridor.json` içindeki merkez koordinatları J3 başlangıç alınarak yerel metre koordinatlarına çevrilir. Merkezler arası uzaklık yaklaşık 86 ve 78 metredir. `netconvert` düğüm, kenar ve şerit bağlantılarını SUMO ağına dönüştürür. Kavşak merkezleri arasındaki yollar doğrusaldır. Açık uçlar 200 metre uzatılır. Dönüşler, otobüs durakları ve yayalar kapsam dışındadır. Hız sınırı 11,18 m/s, 57. cadde şerit sayısı ve sinyal süreleri model varsayımlarıdır.

## Trafik talebi

Her saniyede her giriş şeridi için araç talep olasılığı saatlik hızın 3600'e bölümüdür. Tablodaki değerlerin birimi araç/saat/şerittir. İlk ve son %20'lik bölümde tüm deneyler normal talep kullanır. 600 saniyelik koşuda değişim 120. saniyeden 480. saniyeye kadar sürer.

| Senaryo | 7th Avenue | Yan yollar |
|---|---:|---:|
| normal | 420 | 180 |
| surge | 1040 | 180 |
| side | 420 | 860 |

Her tohumda her senaryo için tek rota dosyası oluşturulur. Sabit ve adaptif deneylerde aynı dosya ve SUMO tohumu kullanılır. Araç girişindeki gecikmeler nedeniyle fiilen yola çıkan araç sayısı değişebilir.

## Sinyaller ve ölçüm

Her çevrimde ana yol yeşili, 3 saniye sarı, yan yol yeşili ve 3 saniye sarı vardır. Sabit program yeşil sürelerini 27/27, ana yol öncelikli program 39/15 ve yan yol öncelikli program 15/39 saniye olarak dağıtır. Program geçişinde mevcut faz korunur. Fazın kalan süresi yeni süreden o ana kadar geçen süre çıkarılarak, en az bir saniye olacak biçimde ayarlanır. Ana ve yan yolların kuyrukları ayrı ayrı ölçülür.

TraCI saniyede bir her kavşağın giriş şeritlerini okur. Kuyruk duran araçların toplamı, doluluk şerit yüzdelerinin ortalamasıdır. Anlık bekleme ve hız, o anda giriş şeritlerindeki araç başına hesaplanır. Boş kavşakta iki değer de sıfır kabul edilir. Pencere değerleri saniyelik örneklerin aritmetik ortalamasıdır.

Deney tablosunda bekleme, seyahat süresi, hız ve duruş sayısı tamamlanan yolculukların SUMO `tripinfo` kayıtlarından hesaplanır. Hız her yolculuğun uzunluğunun süresine oranıdır. Throughput süre içinde tamamlanan yolculuk sayısıdır. Süre sonunda henüz bitmeyen yolculuklar ortalamaların dışında kaldığı için kuyruk ve throughput birlikte değerlendirilmelidir. Kuyruk tüm saniye ve kavşaklar üzerinden ortalanır.

## Yeniden üretim

Depo kökünde Python ortamı etkin ve `sumo`, `netconvert` komutları erişilebilir olmalıdır. Alternatif olarak `SUMO_HOME` kurulum dizinini gösterebilir.

```sh
python -m pip install -r sim/requirements.txt
python -m unittest sim.test_simulation -v
python -m sim.export --scenario surge --seed 11 --duration 600
python -m sim.experiment
```

`tmp/network/road.sumocfg` dosyası SUMO-GUI ile ağın incelenmesi içindir. Adaptif kontrol TraCI ile çalışır. Deney varsayılan olarak üç senaryo, 11/22/33 tohumları ve iki modla 18 koşu yapar. `DURATION`, `SEEDS` (virgülle ayrılır), `NETWORK_CONFIG` ve `RESULTS_DIR` değiştirilebilir.

`results/runs.csv` koşu özetlerini, `windows.csv` pencere kayıtlarını ve `replay.ndjson` son koşunun olaylarını içerir. Yerel deney Spark pencerelerini Python ile hesaplayıp aynı kontrol sınıfını çağırır. Ölçülen gecikme son örnekten TraCI uygulamasına kadardır. Plan değişimi yoksa alan boş kalır. Kayıt/saniye işlem döngüsü süresine, süreklilik ise beklenen örnek sayısına göre hesaplanır.

Canlı çalıştırmada `sim.producer` Kafka'ya kayıt gönderir, aynı koşuya ait komutları uygular ve uygulama zamanını yayımlar. `RESULTS_DIR` tanımlıysa her koşu için bir JSON özeti de yazar. Bu özette kayıt/saniye ve süreklilik üreticide Kafka onayı alan kayıtları ölçer. Depo kökündeki `experiments.py` canlı sonuç tablosunda bu iki alanı ClickHouse'a ulaşan pencere kayıtlarına göre yeniden hesaplar. Canlı gecikme Kafka, Spark, karar servisi ve TraCI geçişini kapsar.
