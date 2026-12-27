# Test ve Kalite Güvencesi Raporu — SeqLab

> `[DOLDUR]` işaretli alanlar testler koşulduktan sonra gerçek çıktıyla
> doldurulur. `pytest --cov` çıktısını olduğu gibi yapıştırmak yeterlidir.

## Test Stratejisi

Test piramidi üç katmanda kuruldu:

```mermaid
graph TB
    E2E["Uçtan uca — 3 senaryo<br/>canlı URL üzerinde elle + smoke"]
    INT["Entegrasyon — ~15 test<br/>FastAPI TestClient + SQLite"]
    UNIT["Birim — ~55 test<br/>saf algoritma, veritabanısız"]
    UNIT --> INT --> E2E
    style UNIT fill:#e8f4ea,stroke:#2d6a4f
    style INT fill:#fdf2e3,stroke:#b07d2b
    style E2E fill:#fbe9e9,stroke:#9b2c2c
```

### Katman 1 — Birim testleri (`tests/unit/`)

Alan çekirdeği framework'ten bağımsız olduğu için (ADR-02) bu testler
veritabanı veya HTTP istemcisi kurmadan çalışır.

| Dosya | Ne doğrular | Neden önemli |
|---|---|---|
| `test_matrices.py` | BLOSUM62/PAM250 simetrisi, bilinen değerler (W/W=11, C/C=12), bilinmeyen matris hatası | Elle girilen matris verisinde tek karakterlik kayma tüm skorları bozar; bu testler onu anında yakalar |
| `test_sequence.py` | FASTA ayrıştırma (tek/çok kayıt, başlıksız), alfabe tespiti, geçersiz karakter reddi, GC%, ters tümleyen | Kullanıcı girdisi en kirli yüzeydir |
| `test_needleman.py` | Ders kitabı örnekleri, özdeş diziler, boş dizi, tek karakter, geri izleme yolu sürekliliği; Biopython oracle karşılaştırması dahil | Temel algoritma |
| `test_smith.py` | Kanonik örnek (`GGTTGACTA`/`TGTTACGG` → 13), skorun asla negatif olmaması, alt dizi konum doğruluğu; Biopython oracle karşılaştırması dahil | Yerel hizalamanın sıfır tabanı ve başlangıç indeksi klasik hata kaynağı |
| `test_gotoh.py` | Afin ceza aritmetiği (uzun tek boşluk < çok kısa boşluk), `gap_open == gap_extend` iken doğrusal modelle aynı sonuç; Biopython oracle karşılaştırması dahil | Afin modelin tanımlayıcı davranışı |
| `test_seed_extend.py` | k-mer indeksi doğruluğu, tohum bulma, köşegen zincirleme, ortak k-mer yokken boş sonuç | Heuristiğin duyarlılık sınırı |
| `test_project_structure.py` (`tests/` kökünde) | Teslim sözleşmesi ve zorunlu dizin yapısı doğrulaması | Ödev otomatik değerlendirme hattıyla okunur; yapı bozulursa teslim geçersiz sayılabilir |

### Katman 2 — Entegrasyon testleri (`tests/integration/`)

FastAPI `TestClient` ve bellek içi SQLite kullanır (ADR-05).

| Dosya | Ne doğrular |
|---|---|
| `test_health.py` | `/health` 200 döner, veritabanı bağlantı durumunu raporlar |
| `test_align_api.py` | Geçerli istek 200 + doğru şema; geçersiz dizi 400; 5000+ karakter 413; bozuk JSON 422 |
| `test_analyses_api.py` | Analiz kalıcılaşıyor, oturum belirteciyle listeleniyor, silme 204 |
| `test_benchmark_api.py` | Benchmark uç noktası artan uzunluk için ölçüm döndürür |
| `test_matrix_payload.py` | 200×200 altında matris geliyor, üstünde `included: false` (ADR-04) |

### Katman 3 — Uçtan uca

Canlı URL üzerinde elle yürütülen ve demo videosunda gösterilen senaryolar:

1. Örnek dizi yükle → global afin hizala → matris ve istatistikleri gör
2. Geçersiz karakter gir → anlaşılır hata mesajı al
3. Benchmark çalıştır → süre/uzunluk grafiğinin O(nm) eğrisini görsel doğrula

### Kapsanmayanlar ve gerekçesi

- **Yük/stres testi** — MVP kapsamı dışı; ücretsiz barındırma katmanında
  anlamlı sonuç vermez.
- **Tarayıcı otomasyonu (Playwright)** — 7 günlük bütçede kurulum maliyeti
  getirisinden yüksek; arayüz elle doğrulanıyor.
- **Mutasyon testi** — Değerli olurdu ancak zaman kısıtı nedeniyle
  gelecek sürüme bırakıldı.

## Çalıştırma Komutları

```bash
# Geliştirme bağımlılıkları
pip install -r requirements-dev.txt

# Günlük koşum ('slow' işaretli testler hariç)
pytest

# Yavaş testler dahil tüm paket (CI bunu koşar)
pytest -m "slow or not slow"
# veya: pytest --override-ini addopts=""

# Kapsam raporuyla
pytest --cov=src/seqlab --cov-report=term-missing --cov-report=html

# Yalnızca hızlı birim testleri (veritabanısız)
pytest tests/unit -q

# Yalnızca oracle karşılaştırmaları (@pytest.mark.oracle işaretçisiyle seçilir)
pytest -m oracle -v

# Linter ve biçim denetimi
ruff check src tests
ruff format --check src tests

# Tip denetimi
mypy src/seqlab

# Frontend
cd web && npm run lint && npm run build

# Docker ile uçtan uca
docker compose up --build
curl http://localhost:8000/health
```

## Test Sonuçları

### Özet

| Metrik | Değer |
|---|---|
| Toplam test | `[DOLDUR]` |
| Geçen | `[DOLDUR]` |
| Başarısız | `[DOLDUR]` |
| Satır kapsamı (`src/seqlab`) | `[DOLDUR: %X]` |
| Dal kapsamı | `[DOLDUR: %X]` |
| Koşum süresi | `[DOLDUR: X.Xs]` |
| Son CI koşusu | `[DOLDUR: bağlantı]` |

### pytest çıktısı

```
[DOLDUR: pytest --cov çıktısını buraya yapıştırın]
```

### Modül bazında kapsam

| Modül | Kapsam | Not |
|---|---|---|
| `core/matrices.py` | `[DOLDUR]` | |
| `core/sequence.py` | `[DOLDUR]` | |
| `algorithms/needleman.py` | `[DOLDUR]` | |
| `algorithms/smith.py` | `[DOLDUR]` | |
| `algorithms/gotoh.py` | `[DOLDUR]` | |
| `algorithms/seed_extend.py` | `[DOLDUR]` | |
| `api/` | `[DOLDUR]` | |

### Oracle karşılaştırma sonucu

| Mod | Test edilen çift | Biopython ile skor eşleşmesi |
|---|---|---|
| Global (NW) | `[DOLDUR]` | `[DOLDUR]` |
| Yerel (SW) | `[DOLDUR]` | `[DOLDUR]` |
| Global afin (Gotoh) | `[DOLDUR]` | `[DOLDUR]` |

### Ampirik karmaşıklık doğrulaması

Benchmark uç noktasının çıktısı — teorik O(nm) beklentisiyle karşılaştırma:

| Dizi uzunluğu | NW süre (ms) | Hücre sayısı | ms / 10⁶ hücre |
|---|---|---|---|
| 100 | `[DOLDUR]` | 10 000 | `[DOLDUR]` |
| 200 | `[DOLDUR]` | 40 000 | `[DOLDUR]` |
| 400 | `[DOLDUR]` | 160 000 | `[DOLDUR]` |
| 800 | `[DOLDUR]` | 640 000 | `[DOLDUR]` |

> **Beklenen:** Uzunluk iki katına çıktığında süre ~4 katına çıkmalı
> (karesel büyüme). Son sütun yaklaşık sabit kalmalı — bu, uygulamanın
> gerçekten O(nm) olduğunun ampirik kanıtıdır.
>
> **Gözlenen:** `[DOLDUR]`

### PRD kabul ölçütleriyle karşılaştırma

| Ölçüm | Sonuç | PRD kabul ölçütü | Durum |
|---|---|---|---|
| 1000×1000 protein çifti, global (Needleman-Wunsch) | yaklaşık 0,4 s | 10 s altında | Karşılandı |
| 1000×1000 protein çifti, global afin (Gotoh) | yaklaşık 1,1 s | 10 s altında | Karşılandı |
| 2000×2000 çift, heuristik modun tam DP'ye göre hücre tasarrufu | 60,9 kat daha az | En az 5 kat | Karşılandı |

### Heuristik hız/duyarlılık ödünleşimi

Ölçüm koşulları: BLOSUM62, doğrusal boşluk cezası -8, `k=3`, `band_width=16`.
Her satır 5 sabit tohumun ortalamasıdır. İkinci dizi, birincinin %10 ikame ve
%1 küçük indel içeren kopyasıdır.

| Uzunluk | Tam DP hücre | Seed-extend hücre | Hızlanma | Skor oranı (heuristik/optimal) | Süre (tam → heuristik) |
|---|---|---|---|---|---|
| 500 | 250 500 | 16 239 | 15,4× | 1,000 | 97 → 8 ms |
| 1000 | 999 400 | 32 714 | 30,5× | 1,000 | 412 → 18 ms |
| 2000 | 4 003 600 | 65 753 | 60,9× | 1,000 | 1637 → 37 ms |

Skor oranının (heuristik/optimal) senaryoya göre değişimi:

| Senaryo | 500 | 1000 | 2000 |
|---|---|---|---|
| Yalnızca %10 ikame | 1,000 | 1,000 | 1,000 |
| %10 ikame + ortada 50 kalıntılık ekleme | 0,612 | 0,549 | 0,524 |
| İlgisiz rastgele diziler | 0,773 | 0,683 | 0,689 |

Birinci tablo tek başına yanıltıcıdır: yalnızca ikame ve küçük, dengeli indel
içeren dizilerde heuristik optimali birebir bulur, çünkü optimal hizalama
seçilen köşegenin şeridi içinde kalır. Ortada 50 kalıntılık bir ekleme olduğunda
optimal hizalama 50 birim uzaktaki ikinci bir köşegene kayar; `band_width = 16`
bu köşegene erişemez ve eklemenin yalnızca bir yanındaki bölge hizalanır. Skor
oranının yaklaşık 0,5 çıkması rastgele bir bozulma değil, bu mekanizmanın
doğrudan sonucudur; ölçümün tahmin edilen davranışla örtüşmesi uygulamanın
tasarlandığı gibi çalıştığını gösterir. Üçüncü satır (ilgisiz diziler) sınırlı
bilgi taşır, çünkü orada hem optimal hem heuristik skor gürültü seviyesindedir
ve oran anlamlı bir duyarlılık ölçüsü değildir.

## Bilinen Kısıtlar

| # | Kısıt | Etki | Planlanan çözüm |
|---|---|---|---|
| 1 | Dizi uzunluğu 5000 ile sınırlı | Tam kromozom analizi yapılamaz | Hirschberg + akışlı işleme (v2) |
| 2 | DP matrisi yalnızca ≤200×200 görselleştirilir | Uzun dizilerde görsel yok | Matris örnekleme / yakınlaştırma (v2) |
| 3 | Seed-extend tek köşegen bandı seçer (`band_width = 16`) | Bant genişliğini aşan bir indel bant dışına çıkar; ortadaki 50 kalıntılık eklemede skorun yaklaşık yarısı kaybedilir (ölçülen oran 0,52–0,61). Çoklu domain içeren dizilerde ikincil hizalamalar kaçırılır | Çoklu bant + HSP birleştirme (v2) |
| 4 | Tarayıcı otomasyon testi yok | Arayüz regresyonları elle yakalanır | Playwright (v2) |
| 5 | Ücretsiz barındırma uyku modu | İlk istek 30–60 sn sürer | Ücretli katman veya uyanık tutma işi |
| 6 | Yerel hizalamada yalnızca tek bir optimal hizalama raporlanır; eşitlikler satır sırasına göre çözülür | Diğer eşdeğer veya ikincil bölgeler görünmez; gerçek BLAST birden çok HSP döndürür | Çoklu HSP raporlama (v2) |
| 7 | Tür tespiti yalnızca A, C, G içeren kısa peptitleri nükleotit dizisi olarak sınıflandırır | Yanlış alfabe ve skorlama matrisi seçilebilir | Kullanıcının türü elle seçebilmesi |
| 8 | Protein alfabesinde U (selenosistein), O (pirrolizin) ve J kabul edilmez | Bu kalıntıları içeren diziler reddedilir; BLOSUM62 ve PAM250'de karşılıkları yoktur | Girdide X ile değiştirme |
| 9 | Heuristik modda tohum bulunamazsa boş hizalama döner | `speedup_ratio` tanımsızdır (`None`); tam DP sıfırdan büyük skor bulabilir | Tam DP'ye geri düşme (v2) |
| 10 | Analiz bağlantısını elde eden herkes içeriğini görebilir (ADR-09) | Paylaşım geri alınamaz; dizilere bağlantıyı bilen herkes erişir | İptal edilebilir paylaşım belirteci (v2) |
| 11 | Afin modlarda pratik üst sınır yaklaşık 3160 × 3160'tır (ADR-10) | Daha uzun afin istekler `413` alır | Doğrusal moda geçme; bellek ve süre açısından daha verimli uygulama (v2) |
| 12 | Büyük hizalama ve benchmark koşumları toplamda aynı anda ikiyle sınırlıdır (süreç içi) | Fazla istek `429` alır; yalnızca tek işçiyle geçerlidir | İş kuyruğu (v2) |
| 13 | `[DOLDUR: geliştirme sırasında bulduklarınız]` | | |
