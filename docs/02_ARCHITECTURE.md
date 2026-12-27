# Sistem Mimarisi ve Tasarım — SeqLab

## Sistem Mimarisi

SeqLab, tek bir Docker imajı olarak dağıtılan **modüler monolit**tir. FastAPI
hem REST API'yi sunar hem de derlenmiş React varlıklarını statik dosya olarak
servis eder; böylece tek canlı URL ve CORS'suz bir dağıtım elde edilir.

```mermaid
graph TB
    subgraph client["İstemci (Tarayıcı)"]
        UI[React + TypeScript SPA]
        VIZ[DP Matris Görselleştirici<br/>Canvas]
    end

    subgraph container["Docker Konteyneri — Render Web Service"]
        subgraph api["FastAPI Uygulaması"]
            ROUTES[HTTP Yönlendirme Katmanı<br/>api/routes]
            SCHEMA[Pydantic Şemaları<br/>doğrulama + serileştirme]
            SERVICE[Servis Katmanı<br/>alignment_service<br/>benchmark_service]
            STATIC[Statik Dosya Sunucu<br/>React build çıktısı]
        end

        subgraph domain["Alan Çekirdeği — saf Python, framework'süz"]
            CORE[core/<br/>types · sequence · matrices]
            ALGO[algorithms/<br/>needleman · smith<br/>gotoh · seed_extend]
        end

        subgraph data["Veri Erişim Katmanı"]
            ORM[SQLAlchemy Modelleri]
            REPO[Repository]
        end
    end

    DB[(PostgreSQL<br/>Render Managed)]

    UI -->|REST / JSON| ROUTES
    VIZ -.-> UI
    UI -->|ilk yükleme| STATIC
    ROUTES --> SCHEMA
    SCHEMA --> SERVICE
    SERVICE --> ALGO
    ALGO --> CORE
    SERVICE --> REPO
    REPO --> ORM
    ORM -->|SQL| DB

    style domain fill:#e8f4ea,stroke:#2d6a4f
    style data fill:#eef2f7,stroke:#34558b
    style api fill:#fdf2e3,stroke:#b07d2b
```

### Katman sorumlulukları

| Katman | Sorumluluk | Bağımlılık yönü |
|---|---|---|
| **core/** | Alan tipleri, dizi ayrıştırma, skorlama matrisleri | Hiçbir şeye bağımlı değil |
| **algorithms/** | Hizalama algoritmaları | Yalnızca `core`'a |
| **servis** | İş akışı düzenleme, kalıcılık kararı, benchmark koşumu | `algorithms` + `repository` |
| **api/** | HTTP sözleşmesi, doğrulama, hata haritalama | `servis` |
| **db/** | Kalıcılık | `core` tiplerinden bağımsız ORM modelleri |

Bağımlılık okları **her zaman içe doğrudur**: alan çekirdeği FastAPI'yi,
SQLAlchemy'yi veya HTTP'yi bilmez. Bu, algoritmaların bir CLI aracında ya da
Jupyter defterinde değişiklik olmadan kullanılabilmesini sağlar (ADR-02).

### İstek akışı — bir hizalama analizi

```mermaid
sequenceDiagram
    participant U as Kullanıcı
    participant R as React SPA
    participant A as FastAPI /api/v1/align
    participant S as AlignmentService
    participant G as algorithms.registry
    participant D as PostgreSQL

    U->>R: İki dizi + mod + skorlama seçer
    R->>A: POST /api/v1/align
    A->>A: Pydantic doğrulama
    A->>S: align_request(dto)
    S->>S: parse_fasta + validate_sequence
    S->>G: align(mode, seq1, seq2, scheme)
    G-->>S: AlignmentResult (+DP matrisi)
    S->>D: INSERT analysis, alignment_result
    D-->>S: analysis_id
    S-->>A: AlignmentResponse
    A-->>R: 200 JSON (matris ≤200×200 ise dahil)
    R->>R: Isı haritası + geri izleme çizimi
    R-->>U: Hizalama, istatistikler, matris
```

## Veritabanı Şeması (ERD)

```mermaid
erDiagram
    SESSIONS ||--o{ ANALYSES : "başlatır"
    ANALYSES ||--|| ALIGNMENT_RESULTS : "üretir"
    ANALYSES }o--|| SCORING_SCHEMES : "kullanır"
    ANALYSES ||--o{ BENCHMARK_RUNS : "tetikler"
    SAMPLE_SEQUENCES ||--o{ ANALYSES : "kaynak olur"

    SESSIONS {
        uuid id PK
        string token UK "kimliksiz oturum belirteci"
        timestamp created_at
        timestamp last_seen_at
    }

    ANALYSES {
        uuid id PK
        uuid session_id FK
        uuid scoring_scheme_id FK
        uuid sample_sequence_id FK "nullable"
        string mode "global|local|global_affine|local_affine|seed_extend"
        string seq1_label
        string seq2_label
        text seq1_residues
        text seq2_residues
        string sequence_type "dna|rna|protein"
        int seq1_length
        int seq2_length
        timestamp created_at
    }

    SCORING_SCHEMES {
        uuid id PK
        string matrix_name "BLOSUM62|PAM250|EDNAFULL|simple"
        boolean use_matrix
        int match_score
        int mismatch_score
        int gap_open
        int gap_extend
    }

    ALIGNMENT_RESULTS {
        uuid id PK
        uuid analysis_id FK UK
        float score
        float identity_pct
        float similarity_pct
        float gap_pct
        float seq1_coverage_pct
        float seq2_coverage_pct
        int match_count
        int mismatch_count
        int gap_count
        int alignment_length
        text aligned_seq1
        text aligned_seq2
        text match_line
        int seq1_start
        int seq1_end
        int seq2_start
        int seq2_end
        float elapsed_ms
        bigint cells_computed
        jsonb metadata "algoritmaya özgü alanlar"
    }

    BENCHMARK_RUNS {
        uuid id PK
        uuid analysis_id FK "nullable"
        string mode
        int sequence_length
        int repetitions
        float mean_elapsed_ms
        float stddev_ms
        bigint cells_computed
        float cells_per_ms
        timestamp created_at
    }

    SAMPLE_SEQUENCES {
        uuid id PK
        string name UK
        string accession
        string organism
        string sequence_type
        text residues
        string description
    }
```

### Tasarım notları

- **`metadata` JSONB**: her algoritmanın kendine özgü çıktısı vardır
  (seed-extend için `k`, `seed_count`, `speedup_ratio`; Gotoh için matris
  listesi). Bunlar için ayrı sütun açmak tabloyu seyrekleştirirdi;
  şemasız alan daha uygundur.
- **DP matrisi saklanmaz**: 1000×1000 bir matris ~8 MB'tır ve yeniden
  hesaplanabilir. Yalnızca hizalama çıktısı ve istatistikler kalıcıdır.
- **`SCORING_SCHEMES` ayrı tablo**: aynı şema birçok analizde tekrarlanır;
  normalleştirme hem yeri hem de "bu parametrelerle kaç analiz yapıldı"
  sorgusunu kolaylaştırır.
- **Oturumlar kimliksiz**: `token` tarayıcıda `localStorage`'da tutulan rastgele
  UUID'dir. Kişisel veri toplanmaz.

## API Özeti

Tüm uç noktalar `/api/v1` önekiyle sunulur. OpenAPI şeması `/docs` adresinde
etkileşimli olarak erişilebilirdir.

| Yöntem | Yol | Açıklama | Başarı |
|---|---|---|---|
| `GET` | `/health` | Sağlık kontrolü: uygulama sürümü, veritabanı bağlantısı, çalışma süresi | `200` |
| `POST` | `/api/v1/align` | İki diziyi hizalar, sonucu kalıcılaştırır | `200` |
| `GET` | `/api/v1/analyses` | Oturumun analiz geçmişi (sayfalı) | `200` |
| `GET` | `/api/v1/analyses/{id}` | Tek analizin tam sonucu | `200` |
| `DELETE` | `/api/v1/analyses/{id}` | Analizi siler | `204` |
| `POST` | `/api/v1/benchmark` | Seçilen modlar için artan uzunlukta süre ölçümü | `200` |
| `GET` | `/api/v1/sequences/samples` | Hazır örnek dizi kütüphanesi | `200` |
| `POST` | `/api/v1/sequences/analyze` | Tek dizi için kompozisyon, GC%, uzunluk | `200` |
| `GET` | `/api/v1/matrices` | Kullanılabilir skorlama matrisleri ve alfabeleri | `200` |

### Hata sözleşmesi

Tüm hatalar `application/problem+json` benzeri tek biçimde döner:

```json
{
  "error": "validation_error",
  "message": "dna alfabesinde geçersiz karakter(ler): X, Z",
  "field": "seq1",
  "request_id": "7f3c1a2e-..."
}
```

| Durum | Anlam |
|---|---|
| `400` | Geçersiz dizi, bilinmeyen matris, tutarsız parametre |
| `404` | Analiz bulunamadı |
| `413` | Dizi uzunluk sınırını (>5000) veya etkin hücre tavanını aşıyor (ADR-10) |
| `429` | Ağır istek havuzu dolu veya başka bir benchmark çalışıyor; `Retry-After` başlığı döner |
| `422` | Pydantic şema ihlali |
| `500` | Beklenmeyen hata (`request_id` ile loglanır) |

### Örnek istek/yanıt

```http
POST /api/v1/align
Content-Type: application/json

{
  "seq1": ">human_HBA\nMVLSPADKTNVKAAWGKVGAHAGEYGAEALERMFLSFPTTKTYFPHF",
  "seq2": ">mouse_HBA\nMVLSGEDKSNIKAAWGKIGGHGAEYGAEALERMFASFPTTKTYFPHF",
  "mode": "global_affine",
  "scoring": {
    "matrix_name": "BLOSUM62",
    "use_matrix": true,
    "gap_open": -11,
    "gap_extend": -1
  },
  "include_matrix": true
}
```

```json
{
  "analysis_id": "3e9c...",
  "mode": "global_affine",
  "alignment": {
    "aligned_seq1": "MVLSPADKTNVKAAWGKVGAHAGEYGAEALERMFLSFPTTKTYFPHF",
    "aligned_seq2": "MVLSGEDKSNIKAAWGKIGGHGAEYGAEALERMFASFPTTKTYFPHF",
    "match_line":   "||||...||.|||||||:|.|:|||||||||||||.||||||||||||"
  },
  "statistics": {
    "score": 201.0, "identity": 78.72, "similarity": 89.36,
    "gap_count": 0, "alignment_length": 47
  },
  "performance": { "elapsed_ms": 12.4, "cells_computed": 6627 },
  "matrix": { "included": true, "rows": 48, "cols": 48, "values": [[...]] },
  "traceback_path": [[0,0],[1,1],"..."]
}
```

### Sözleşme ayrıntıları

- **Oturum:** istemci `X-Session-Token` başlığını gönderir; yoksa sunucu üretir ve
  yanıt başlığında döndürür. Listeleme ve silme bu belirteçle sınırlanır; başka
  oturumun analizini silme isteği `404` döner. Tek analiz okuma belirteç
  istemez (ADR-09).
- **Benchmark:** istek `{"modes": [...], "lengths": [...], "repetitions": 3,
  "seed": 42}`; yanıt `{lengths, repetitions, seed, series: [{mode, points:
  [{length, mean_elapsed_ms, stddev_ms, cells_computed, cells_per_ms}]}]}`.
  Sınırlar `BENCHMARK_MAX_*` değişkenleriyle ayarlanır (aşım `400`); toplam etkin
  hücre tavanı `MAX_EFFECTIVE_CELLS`'tir (aşım `413`). Her koşum, büyük
  hizalamalarla ortak `MAX_CONCURRENT_HEAVY_REQUESTS` havuzundan bir yer alır.
  Aynı anda tek benchmark çalışır. Havuz doluysa veya benchmark sürüyorsa `429`.
- **İstek kimliği:** her yanıt `X-Request-ID` başlığı taşır.
- **İsteğe bağlı istek alanları:** `sequence_type` (verilmezse iki diziden tek tür
  tespit edilir), `scoring.match_score`, `scoring.mismatch_score`.
- **Örnekte gösterilmeyen yanıt alanları:** `sequence_type`, `scoring`, `metadata`;
  `alignment.seq1_start/end`, `seq2_start/end`; `statistics.gap_percentage`,
  `match_count`, `mismatch_count`, `seq1_coverage`, `seq2_coverage`;
  `matrix.reason`.
- **Boyut sınırı:** dizilerden biri `MAX_MATRIX_DIMENSION` (200) karakterden
  uzunsa `matrix.included` `false` ve `traceback_path` `null` döner.
- **Kayıtlı analiz:** DP matrisi ve geri izleme yolu saklanmadığından
  `GET /api/v1/analyses/{id}` yanıtında bulunmaz.

## Mimari Kararlar (ADR)

### ADR-01: Veritabanı olarak PostgreSQL (SQLite yerine)

- **Durum:** Kabul edildi
- **Bağlam:** Uygulama analiz geçmişini ve benchmark sonuçlarını kalıcılaştırır.
  Render'ın ücretsiz katmanında hem yönetilen PostgreSQL hem de kalıcı disk
  üzerinde SQLite seçeneği vardır. SQLite tek dosyadır, kurulumu sıfırdır.
- **Karar:** PostgreSQL kullanılacaktır.
- **Gerekçe:**
  1. **Konteyner diski geçicidir.** Render'ın ücretsiz web servisleri her
     dağıtımda ve uyku sonrası yeniden başlatmada dosya sistemini sıfırlar.
     SQLite dosyası kaybolur, analiz geçmişi özelliği (US-09) anlamını yitirir.
     Kalıcı disk eklentisi ücretsiz katmanda yoktur.
  2. **JSONB desteği.** `alignment_results.metadata` alanı algoritmaya göre
     değişen yapıda veri tutar. PostgreSQL'de bu alan indekslenebilir ve
     sorgulanabilir; SQLite'ta metin olarak saklanıp uygulamada ayrıştırılması
     gerekir.
  3. **Eşzamanlılık.** SQLite yazma işlemlerinde dosya düzeyinde kilit kullanır.
     Benchmark uç noktası uzun süren bir işlemdir; bu sırada gelen hizalama
     istekleri bloke olurdu.
- **Sonuçlar:** Yerel geliştirmede `docker compose` ile bir PostgreSQL
  konteyneri gerekir. Testlerde hız için SQLite'a düşülür (ADR-05).
- **Değerlendirilen alternatifler:** SQLite (yukarıdaki üç nedenle elendi),
  bellek içi sözlük (kalıcılık yok, US-09 karşılanmaz).

---

### ADR-02: Alan çekirdeği framework'ten bağımsız tutulacak

- **Durum:** Kabul edildi
- **Bağlam:** Algoritmalar FastAPI yönlendirme fonksiyonlarının içine
  yazılabilir ya da Pydantic modellerini doğrudan kullanabilirdi. Bu, daha az
  kod ve daha az dönüşüm katmanı anlamına gelirdi.
- **Karar:** `core/` ve `algorithms/` paketleri yalnızca Python standart
  kütüphanesine bağımlı olacaktır. Veri taşıma için Pydantic değil,
  `dataclass` kullanılacaktır.
- **Gerekçe:**
  1. **Test hızı ve yalıtımı.** Algoritma testleri HTTP istemcisi, veritabanı
     ya da uygulama bağlamı kurmadan çalışır. 40+ algoritma testi saniyenin
     altında biter; bu, geliştirme sırasında sürekli test koşmayı mümkün kılar.
  2. **Yeniden kullanılabilirlik.** Aynı kod bir CLI aracında, bir Jupyter
     defterinde ya da benchmark betiğinde değişmeden kullanılır. Benchmark
     servisi gerçekten bunu yapar.
  3. **Değişim yalıtımı.** Pydantic v1→v2 gibi bir kırıcı güncelleme yalnızca
     `api/` katmanını etkiler, algoritmalara dokunmaz.
- **Sonuçlar:** API katmanında dataclass ↔ Pydantic dönüşümü için açık
  eşleme kodu yazılması gerekir. Bu maliyet kabul edilmiştir.
- **Değerlendirilen alternatifler:** Pydantic modellerini her katmanda
  kullanmak (katman sızıntısı), algoritmaları route içine yazmak (test edilemez).

---

### ADR-03: Biopython yalnızca test bağımlılığı olacak

- **Durum:** Kabul edildi
- **Bağlam:** Biopython olgun bir `PairwiseAligner` sunar. Onu doğrudan
  kullanmak hizalama kodunu tamamen gereksiz kılardı.
- **Karar:** Hizalama algoritmaları sıfırdan yazılacak; Biopython yalnızca
  `requirements-dev.txt` içinde yer alacak ve testlerde **referans gerçeklik
  (oracle)** olarak kullanılacaktır.
- **Gerekçe:**
  1. **Dersin amacı.** Bu bir algoritma tasarımı projesidir; hazır kütüphane
     çağırmak öğrenme hedefini ortadan kaldırır.
  2. **Görselleştirme zorunluluğu.** US-04, DP matrisinin ve geri izleme
     yolunun dışarı verilmesini gerektirir. Biopython bu iç yapıları
     dışarıya açmaz; matrisi elde etmek için zaten kendi uygulamamız gerekir.
  3. **Doğruluk güvencesi.** Sıfırdan yazmanın riski hatalı uygulamadır.
     Biopython'ı oracle olarak kullanmak bu riski ortadan kaldırır: kendi
     skorumuz referansla birebir eşleşmek zorundadır.
- **Sonuçlar:** Üretim imajı Biopython içermez (daha küçük imaj). Test
  paketi ağırdır ama yalnızca CI'da ve yerelde kurulur.
- **Değerlendirilen alternatifler:** Biopython'ı üretimde kullanmak
  (ders hedefine aykırı), oracle kullanmamak (doğruluk kanıtlanamaz).

---

### ADR-04: Tam DP matrisi bellekte tutulacak, Hirschberg uygulanmayacak

- **Durum:** Kabul edildi
- **Bağlam:** Needleman-Wunsch'un bellek karmaşıklığı O(nm)'dir. Hirschberg
  algoritması böl-ve-yönet ile bunu O(min(n,m))'e indirir ve zaman
  karmaşıklığını yalnızca iki kat artırır. 5000×5000 bir matris Python'da
  ~1 GB tutar.
- **Karar:** Tam matris tutulacak, dizi uzunluğu 5000 ile sınırlanacak ve
  matris yalnızca 200×200'e kadar istemciye gönderilecektir.
- **Gerekçe:**
  1. **Ürünün temel değeri matrisin kendisidir.** US-04 matrisin
     görselleştirilmesini ister. Hirschberg tam matrisi hiçbir zaman
     oluşturmaz — onu kullanmak ürünün ayırt edici özelliğini yok ederdi.
  2. **Sınır zaten var.** 5000 karakterlik üst sınır (PRD kapsam dışı
     bölümü) bellek kullanımını ~200 MB ile sınırlar; bu, Render'ın 512 MB'lık
     ücretsiz katmanında yönetilebilirdir.
  3. **Karmaşıklık maliyeti.** Hirschberg'in doğru uygulanması ve test
     edilmesi 7 günlük bütçede en az bir tam gün alır; karşılığında
     kullanıcıya görünen bir fayda sağlamaz.
- **Sonuçlar:** 5000 karakter üstü girdi `413` ile reddedilir. 200×200 üstü
  hizalamalarda matris alanı `"included": false` döner ve arayüz
  "matris görselleştirme bu boyutta devre dışı" uyarısı gösterir. Bellek tahmini ADR-10'da ölçümle
  doğrulanmıştır; hesaplama yükü orada ayrıca sınırlanmıştır.
- **Değerlendirilen alternatifler:** Hirschberg (ürün değerini yok eder),
  matrisi diske yazmak (G/Ç darboğazı, kalıcılık sorunu).

---

### ADR-05: Testlerde SQLite, üretimde PostgreSQL

- **Durum:** Kabul edildi
- **Bağlam:** ADR-01 üretim için PostgreSQL'i seçti. Testlerin de aynı
  motorda koşması ideal olurdu (dev/prod eşitliği), ancak CI'da PostgreSQL
  servis konteyneri başlatmak her koşuma ~20 saniye ekler.
- **Karar:** Test paketi varsayılan olarak bellek içi SQLite kullanacak;
  CI'da ayrıca bir PostgreSQL işi (job) ile aynı testler tekrar koşulacaktır.
- **Gerekçe:** Hızlı geri bildirim döngüsü (saniyeler) geliştirme sırasında
  kritiktir; dev/prod eşitliği ise yalnızca birleştirme öncesi gereklidir.
  İki katmanlı yaklaşım ikisini de verir.
- **Sonuçlar:** JSONB'ye özgü sorgular SQLite'ta çalışmaz; repository katmanı
  bu sorguları motordan bağımsız yazmak zorundadır.
- **Değerlendirilen alternatifler:** Yalnızca SQLite (üretim hataları
  kaçar), yalnızca PostgreSQL (yavaş döngü).

---

### ADR-06: Tek konteyner — React, FastAPI tarafından servis edilecek

- **Durum:** Kabul edildi
- **Bağlam:** Frontend Vercel'e, backend Render'a ayrı dağıtılabilirdi.
- **Karar:** Çok aşamalı (multi-stage) tek Dockerfile; Node aşaması React'i
  derler, Python aşaması hem API'yi sunar hem `dist/` çıktısını statik
  olarak servis eder.
- **Gerekçe:**
  1. **Tek canlı URL.** Ödev tek bir `live_url` ister; iki servis iki URL
     ve karışık bir demo anlamına gelirdi.
  2. **CORS yok.** Aynı köken, tarayıcı tarafında yapılandırma gerektirmez.
  3. **Atomik dağıtım.** Frontend ve backend sürümleri asla uyumsuz olmaz.
- **Sonuçlar:** Frontend'de yapılan küçük bir değişiklik tüm imajın yeniden
  derlenmesini gerektirir (~2 dk). Katman önbelleklemesi ile hafifletilir.
- **Değerlendirilen alternatifler:** Vercel + Render (iki URL, CORS),
  nginx ters vekil (gereksiz üçüncü bileşen).

---

### ADR-07: Varsayılan boşluk cezaları matris ve boşluk modeline göre belirlenir

- **Durum:** Kabul edildi
- **Bağlam:** Tek bir varsayılan hem basit match/mismatch kipine (eşleşme +2)
  hem BLOSUM62'ye hizmet edemez; aralarında bir büyüklük mertebesi fark vardır.
  BLOSUM62'de köşegen dışı skorlar -4 ile +3 arasında değişir; kimyasal olarak
  benzer kalıntı çiftleri (Y/F, R/K, N/D) sıfır veya pozitif skorlanır.
  Doğrusal modda -1'lik bir boşluk cezası, ikame skorlarının büyük bölümünden
  ucuzdur.
  Hizalayıcı bu durumda -1 ödeyip ileride yüksek skorlu bir eşleşme (ör.
  W-W = 11) yakalamayı her zaman kârlı bulur ve delik deşik ama yüksek skorlu
  hizalamalar üretir. Bu sessiz bir hatadır: skor makul görünür, testler geçer,
  çıktı yanlıştır.
- **Karar:** `DEFAULT_GAP_PENALTIES` tablosu üzerinden matris ve moda göre
  çözümleme.
- **Gerekçe:** Değerler BLAST (BLOSUM62 için 11/1, bu projenin sözleşmesinde
  -12/-1) ve EMBOSS (EDNAFULL için -10/-1) varsayılanlarından alınmıştır.
  Doğrusal cezalar kabaca eşleşme ödülü büyüklüğünde seçilmiştir; böylece
  boşluk açıp bir eşleşme kovalamanın net getirisi şema ailesine göre değişir.
  Nükleotit ve basit şemalarda doğrusal ceza bilinçli olarak eşleşme ödülüne
  eşitlenmiştir (EDNAFULL: -5'e karşı +5, basit kip: -2'ye karşı +2),
  dolayısıyla boşluk açıp bir eşleşme kovalamanın net getirisi tam sıfırdır;
  boşluk ne teşvik edilir ne cezalandırılır, yalnızca gerçekten gerekli
  olduğunda açılır. İkame matrislerinde ise getiri tipik eşleşme için
  negatiftir: BLOSUM62'de köşegen ortalaması +5,8 iken doğrusal ceza -8'dir.
  Yüksek skorlu nadir kalıntılar (W = 11, C = 9) istisnadır; orada tek bir
  boşluk net pozitif getirebilir. Bu kabul edilebilir, hatta istenen
  davranıştır: gerçekten korunmuş bir triptofan bir boşluğa değer.
- **Sonuçlar:** Kullanıcı arayüzden her zaman geçersiz kılabilir, varsayılanlar
  yalnızca ön değerdir. Tamsayı kısıtı nedeniyle EMBOSS'un 0.5'lik uzatma
  cezası 1'e yuvarlanmıştır.
- **Değerlendirilen alternatifler:** Tek sabit varsayılan (yukarıdaki nedenle
  elendi), varsayılan vermemek ve kullanıcının her zaman girmesi
  (kullanılabilirlik kaybı; acemi kullanıcı makul değeri bilemez).

#### Boşluk maliyeti sözleşmesi

İki araç ailesi boşluk maliyetini farklı hesaplar. BLAST: `open + extend * L`.
Bu projede kullanılan Gotoh biçimi: `open + extend * (L-1)`. Aynı sayısal
parametreler iki sistemde farklı maliyet üretir; tek karakterlik bir boşluk
BLAST'ta 12 iken bizim formülde 11 olurdu. Bu nedenle BLOSUM62 için BLAST'ın
11/1 değerleri tabloya 12/1 olarak alınmıştır. Literatürden parametre
aktarırken sözleşmenin kontrol edilmesi gerekir; aksi halde aynı isimli
parametreler sessizce farklı davranır.

---

### ADR-08: Afin modelde karşıt yönlü bitişik boşluklara izin verilir

- **Durum:** Kabul edildi
- **Bağlam:** Durbin ve ark. (*Biological Sequence Analysis*, 1998, bölüm 2.4)
  afin hizalamayı üç durumlu biçimde sunar; bu standart biçim `Ix` ile `Iy`
  arasındaki doğrudan geçişleri dışarıda bırakır. Kitabın bu kısıtı hangi koşul
  altında güvenli saydığı bu çalışmada birincil kaynaktan doğrulanamamıştır;
  aşağıdaki koşul doğrudan skorlama modelinden türetilmiştir. Uygulama ilk
  olarak bu sade biçimde yazıldı.
- **Bulgu:** Bu sadeleştirmenin geçerliliği skorlama parametrelerine bağlıdır
  ve koşul tam olarak türetilebilir. Karşıt yönlü iki bitişik boşluğun birer
  kalıntısı yerine köşegen adımı (`a_i` ile `b_j`'yi hizalamak, skor `s(a,b)`)
  koymak, her boşluğu bir birim kısaltır. Birim uzunluktaki bir boşluk bu işlemle
  `gap_open`, daha uzun bir boşluk `gap_extend` kazandırır. İki birim boşluk
  `2 * gap_open > s(a,b)` olduğunda, iki uzun boşluk ise
  `2 * gap_extend > s(a,b)` olduğunda köşegen adımını kesinlikle yener.
  `gap_open <= gap_extend` iken ikinci koşul daha kolay sağlanır. Dolayısıyla
  kısıtlı biçim her dizi çifti için ancak ve ancak tüm kalıntı çiftlerinde
  `min s(a,b) >= 2 * gap_extend` ise yeterlidir.

  Bu koşul projenin BLOSUM62 ve EDNAFULL varsayılanlarında sağlanmaz:
  `min s(a,b) = -4` iken `2 * gap_extend = -2`'dir. Örneğin BLOSUM62 (-12/-1)
  ile 20 `G` ve 20 `I` hizalandığında kısıtlı biçim -64, genel biçim ve
  Biopython -62 verir. Kullanıcı boşluk cezalarını arayüzden serbestçe
  seçebildiği için koşul zaten garanti edilemez; bu nedenle genel biçim
  uygulanmıştır.
- **Kanıt:** Kısıtlı biçimle test paketinde 27 başarısızlık gözlendi. 13'ü
  doğrusala indirgenme değişmezi (`gap_open == gap_extend` iken afin skorun
  Needleman-Wunsch skoruna eşit olması gerekir), 13'ü Biopython
  `PairwiseAligner` karşılaştırması, 1'i elle kurulmuş bir örnek.
- **Karar:** Boşluk matrislerine karşıt durumdan geçiş terimleri eklendi:

  ```
  Ix(i,j) = max( M(i-1,j) + open, Ix(i-1,j) + extend, Iy(i-1,j) + open )
  Iy(i,j) = max( M(i,j-1) + open, Iy(i,j-1) + extend, Ix(i,j-1) + open )
  ```

- **Gerekçe:**
  1. **Afin modelin tanımına uygunluk.** Model, bir dizideki her maksimal boşluk
     dizisinin kendi açma cezasını ödemesini öngörür. Karşıt yönlü bitişik iki
     boşluk iki ayrı boşluktur; genişletilmiş biçim tam olarak bunu hesaplar.
  2. **Değişmez korunur.** `gap_open == gap_extend` olduğunda afin maliyet
     `g * L`'ye indirgenir ve doğrusal modelle çakışmak zorundadır. Bu eşitlik
     yalnızca genişletilmiş biçimde her skorlama şemasında sağlanır.
  3. **Referans uygulamayla uyum.** Biopython `PairwiseAligner` da bu geçişlere
     izin verir; oracle karşılaştırması yalnızca genişletilmiş biçimde geçer.
  4. **Sözleşme tutarlılığı.** Durbin'in boşluk maliyeti gösterimi
     `γ(g) = -d - (g-1)e` olup bu projenin sözleşmesiyle
     (`gap_open + gap_extend * (L-1)`) aynıdır. ADR-07'de belirtildiği gibi BLAST
     farklı bir sözleşme kullanır; parametre aktarımında bu fark gözetilmiştir.
- **Sonuçlar:** `Ix` ve `Iy`'nin her biri iki yerine üç geçiş değerlendirir; iki
  boşluk matrisi toplamda dört yerine altı geçiş değerlendirir. Zaman
  karmaşıklığı O(nm) olarak kalır, sabit çarpan ihmal edilebilir ölçüde artar.
  Ders kitabındaki sade sunumdan ayrılındığı için `gotoh.py` docstring'inde bu
  fark açıkça belirtilmiştir.
- **Değerlendirilen alternatifler:** Kısıtlı biçimi korumak (yanlış sonuç
  ürettiği için elendi). Kısıtlı biçimle hizalayıp sonradan bitişik boşlukları
  birleştirmek (ek karmaşıklık, doğruluk kazancı yok).

---

### ADR-09: Analizlerde okuma herkese açık, yazma ve listeleme oturuma bağlı

- **Durum:** Kabul edildi
- **Bağlam:** Analizler kimliksiz oturum belirteçlerine bağlanır. PRD hem
  kullanıcının kendi geçmişini görmesini (US-09) hem bir analizin bağlantısının
  paylaşılabilmesini (US-11) ister. Bu iki istek aynı erişim kuralıyla
  karşılanamaz: tam sahiplik denetimi paylaşımı imkânsız kılar, denetimsiz
  erişim ise kullanıcının geçmişini herkese açar.
- **Karar:** Tek bir analizin okunması yalnızca kimliğini (UUID) bilmeyi
  gerektirir. Listeleme ve silme oturum belirteci ister.
- **Gerekçe:** UUID tahmin edilemez olduğundan kimlik fiilen bir paylaşım
  anahtarıdır; bu, bağlantı tabanlı paylaşımın yaygın kalıbıdır. Listeleme
  oturuma bağlı kaldığı için bir kullanıcının geçmişi bütün olarak başkasına
  açılmaz. Silmenin sahibe bağlı kalması, bağlantıyı ele geçirenin veri yok
  etmesini engeller.
- **Sonuçlar:** Bağlantıyı elde eden herkes o analizdeki dizileri görebilir.
  Kullanıcıların gizli veri yapıştırmaması gerektiği arayüzde belirtilmelidir.
  Kimlik doğrulama MVP kapsamı dışındadır, dolayısıyla paylaşımı geri alma
  (bağlantıyı iptal etme) özelliği yoktur.
- **Değerlendirilen alternatifler:** Tam sahiplik denetimi (US-11
  karşılanmazdı). Ayrı bir paylaşım belirteci üretmek (iptal edilebilirlik
  kazandırırdı, ancak MVP için ek tablo ve arayüz gerektirir; v2'ye bırakıldı).

---

### ADR-10: Herkese açık hesaplama uç noktaları kaynak sınırlıdır

- **Durum:** Kabul edildi
- **Bağlam:** `/api/v1/align` ve `/api/v1/benchmark` kimlik doğrulaması olmadan
  O(nm) iş yapar. Uygulama 512 MB bellekli ücretsiz bir barındırma katmanında
  tek süreç olarak çalışır. Ölçüm (5000 x 5000, `keep_matrix=False`, geliştirme
  makinesi): Needleman-Wunsch 8,7 saniye ve 26 MB ek bellek; Gotoh 21,1 saniye
  ve 76 MB ek bellek. Boş FastAPI uygulaması tek başına 76 MB kullanmaktadır.
  Skor matrisleri satır bazlı tutulduğundan belleği belirleyen etken geri izleme
  yön matrisleridir: Needleman-Wunsch'ta hücre başına 1 bayt, Gotoh'ta 3 bayt.
  Üretim ortamının işlemcisi geliştirme makinesinden zayıf olduğundan süreler
  orada daha uzundur.
- **Karar:** Tek bir etkin hücre tavanı (30 milyon) her iki uç noktaya da
  uygulanır. Etkin hücre, afin modlarda `3 * n * m`, diğerlerinde `n * m`'dir.
  Tavanı aşan istekler hesaplama başlamadan `413` ile reddedilir. Ayrıca
  4 milyon etkin hücreyi aşan hizalamalar "büyük" sayılır; büyük hizalamalar ve
  benchmark koşumları ortak bir havuzdan yer alır, aynı anda toplam en fazla
  ikisi çalışır; fazlası `429` alır. Benchmark uç noktası ayrıca tekli çalışır;
  bunun gerekçesi kaynak koruması değil, ölçümlerin karşılaştırılabilir
  kalmasıdır.
- **Gerekçe:**
  1. **Bağlayıcı kısıt bellek değil süredir.** 76 MB'lık ek, 512 MB içinde
     birkaç eşzamanlı isteğe yeter; ancak 21 saniyelik bir istek üretim
     ortamında belirgin biçimde uzar ve ara katman zaman aşımı riski doğar.
  2. **Tutarlılık.** İki hesaplama uç noktasına farklı kaynak politikası
     uygulamak savunulamaz; tek kural her ikisini de yönetir.
  3. **Erken reddetme.** Tavan kontrolü hesaplama başlamadan yapılır, böylece
     reddedilen istek kaynak tüketmez.
  4. **Süreç içi sınır.** Eşzamanlılık sınırı süreç içinde geçerlidir ve
     dağıtımın tek süreçli olmasına dayanır. Dockerfile henüz yazılmamıştır;
     yazıldığında uygulama tek işçi (worker) ile başlatılmalıdır.
- **Sonuçlar:** Dizi başına 5000 karakter sınırı korunur, ancak afin modlarda
  pratik üst sınır yaklaşık 3160 x 3160'tır (`3nm <= 30 milyon`). Kullanıcı daha
  uzun diziyi afin modda hizalamak isterse `413` alır ve doğrusal moda geçmesi
  önerilir. ADR-04'teki bellek gerekçesi bu ölçümlerle doğrulanmıştır; ADR-04'e
  bu ADR'ye çapraz atıf eklenmiştir.
- **Değerlendirilen alternatifler:** Yalnızca eşzamanlılık sınırı koymak (tek
  isteğin süresini kısaltmaz, benchmark ile tutarsız kalır). Afin modlarda dizi
  uzunluğu sınırını düşürmek (kullanıcıya daha az anlaşılır; hücre tavanı aynı
  korumayı mod farkını açıklayarak sağlar).
