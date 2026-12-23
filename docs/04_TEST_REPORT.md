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
| `test_needleman.py` | Ders kitabı örnekleri, özdeş diziler, boş dizi, tek karakter, geri izleme yolu sürekliliği | Temel algoritma |
| `test_smith.py` | Kanonik örnek (`GGTTGACTA`/`TGTTACGG` → 13), skorun asla negatif olmaması, alt dizi konum doğruluğu | Yerel hizalamanın sıfır tabanı ve başlangıç indeksi klasik hata kaynağı |
| `test_gotoh.py` | Afin ceza aritmetiği (uzun tek boşluk < çok kısa boşluk), `gap_open == gap_extend` iken doğrusal modelle aynı sonuç | Afin modelin tanımlayıcı davranışı |
| `test_seed_extend.py` | k-mer indeksi doğruluğu, tohum bulma, köşegen zincirleme, ortak k-mer yokken boş sonuç | Heuristiğin duyarlılık sınırı |
| `test_alignment_correctness.py` | **Biopython oracle karşılaştırması** — 50 rastgele dizi çifti, sabit tohum | Sıfırdan yazılan algoritmaların doğruluk kanıtı (ADR-03) |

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

# Tüm test paketi
pytest

# Kapsam raporuyla
pytest --cov=src/seqlab --cov-report=term-missing --cov-report=html

# Yalnızca hızlı birim testleri (veritabanısız)
pytest tests/unit -q

# Yalnızca oracle karşılaştırması
pytest tests/unit/test_alignment_correctness.py -v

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

### Heuristik hız/duyarlılık ödünleşimi

| Uzunluk | Tam DP hücre | Seed-extend hücre | Hızlanma | Skor oranı (heuristik/optimal) |
|---|---|---|---|---|
| 500 | 250 000 | `[DOLDUR]` | `[DOLDUR]` | `[DOLDUR]` |
| 1000 | 1 000 000 | `[DOLDUR]` | `[DOLDUR]` | `[DOLDUR]` |
| 2000 | 4 000 000 | `[DOLDUR]` | `[DOLDUR]` | `[DOLDUR]` |

## Bilinen Kısıtlar

| # | Kısıt | Etki | Planlanan çözüm |
|---|---|---|---|
| 1 | Dizi uzunluğu 5000 ile sınırlı | Tam kromozom analizi yapılamaz | Hirschberg + akışlı işleme (v2) |
| 2 | DP matrisi yalnızca ≤200×200 görselleştirilir | Uzun dizilerde görsel yok | Matris örnekleme / yakınlaştırma (v2) |
| 3 | Seed-extend tek köşegen bandı seçer | Çoklu domain içeren dizilerde ikincil hizalamalar kaçırılır | Çoklu bant + HSP birleştirme (v2) |
| 4 | Tarayıcı otomasyon testi yok | Arayüz regresyonları elle yakalanır | Playwright (v2) |
| 5 | Ücretsiz barındırma uyku modu | İlk istek 30–60 sn sürer | Ücretli katman veya uyanık tutma işi |
| 6 | `[DOLDUR: geliştirme sırasında bulduklarınız]` | | |
