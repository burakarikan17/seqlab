# AGENTS.md — SeqLab Projesi YZ Asistanı Kuralları

Bu dosya, projede çalışan tüm YZ kodlama asistanları (Claude Code, Cursor,
Copilot) için bağlayıcı kurallardır. Her oturumda okunur.

## Proje özeti

SeqLab, biyolojik dizi hizalama algoritmalarını (Needleman-Wunsch,
Smith-Waterman, Gotoh afin, k-mer heuristik) sıfırdan uygulayan ve dinamik
programlama matrisini görselleştiren bir web platformudur.
Ders: Hesaplamalı Biyoloji ve Algoritma Tasarımı.

## Mutlak kurallar

1. **Hazır hizalama kütüphanesi kullanma.** Biopython, `parasail`, `edlib`
   veya benzeri bir kütüphanenin hizalama fonksiyonu **üretim kodunda**
   çağrılamaz. Biopython yalnızca `requirements-dev.txt` içindedir ve
   yalnızca testlerde referans (oracle) olarak kullanılır. Gerekçe: ADR-03.

2. **Katman bağımlılıkları tek yönlüdür.**
   ```
   api/  →  servis  →  algorithms/  →  core/
   api/  →  servis  →  db/
   ```
   `core/` ve `algorithms/` paketleri **yalnızca Python standart
   kütüphanesine** bağımlıdır. Bu paketlerin içine `fastapi`, `pydantic`,
   `sqlalchemy` import'u **yasaktır**. Gerekçe: ADR-02.

3. **Her yeni uç nokta ve her yeni algoritma için test zorunludur.**
   `tests/unit/` veya `tests/integration/` altında en az bir test olmadan
   özellik tamamlanmış sayılmaz.

4. **Gizli bilgi koda girmez.** Veritabanı bağlantısı, anahtarlar ve
   yapılandırma yalnızca ortam değişkeninden okunur. `.env` dosyası
   asla commit edilmez; her yeni değişken `.env.example`'a eklenir.

5. **Değişiklikten sonra doğrulama koş:**
   ```bash
   ruff check src tests && ruff format --check src tests && pytest -q
   ```

## Kod standartları

### Python

- Python 3.12+, `from __future__ import annotations` her modülde
- Docker imajı `python:3.12-slim` tabanlı olacak (Dockerfile Gün 6'da yazılacak);
  daha eski bir sürüm PEP 695 jenerik sözdizimini ayrıştıramaz
- Tip ipucu zorunlu (public fonksiyonlarda dönüş tipi dahil)
- Satır uzunluğu 100
- Biçimlendirme ve lint: `ruff` (başka araç eklenmez)
- Veri taşıma: `core/` ve `algorithms/` içinde `dataclass`, `api/` içinde Pydantic
- Docstring **Türkçe**, Google stili; algoritma modüllerinde yineleme
  bağıntısı ve karmaşıklık analizi docstring'de yer alır
- İstisna mesajları Türkçe (kullanıcıya gösterilir)
- Sıcak döngülerde (DP doldurma) enum/property erişimi yerine yerel
  değişken ve tamsayı sabit kullan

### TypeScript / React

- Vite + React 18 + TypeScript (strict)
- Fonksiyon bileşeni ve hook'lar; sınıf bileşeni yok
- API tipleri `web/src/lib/api-types.ts` içinde tek yerde tanımlı
- Durum yönetimi: yerel `useState` + `useReducer`; Redux eklenmez
- Stil: CSS Modules; UI kütüphanesi eklenmez
- Matris çizimi `<canvas>` ile yapılır (DOM'da 40 000 hücre render edilmez)

### Dizin yerleşimi

```
src/seqlab/
  core/         # types, sequence, matrices — bağımlılıksız
  algorithms/   # needleman, smith, gotoh, seed_extend, registry, scoring
  db/           # models, session, repository
  api/          # app, routes/, schemas/, dependencies
  services/     # alignment_service, benchmark_service
web/src/
  components/   # bileşenler
  lib/          # api istemcisi, tipler, yardımcılar
tests/
  unit/         # veritabanısız, hızlı
  integration/  # TestClient + SQLite
```

Yeni bir kaynak dosya **her zaman** `src/` altına, yeni bir test
**her zaman** `tests/` altına. Kök dizine Python dosyası eklenmez.

## Git kuralları

- `main` korumalı kabul edilir; doğrudan commit atılmaz
- Dal adları: `feature/...`, `fix/...`, `docs/...`, `ci/...`, `test/...`
- Commit mesajları **Conventional Commits**, Türkçe açıklama:
  ```
  feat(align): Gotoh afin boşluk cezalı hizalama eklendi
  fix(smith): yerel hizalamada başlangıç indeksi bir fazla hesaplanıyordu
  test(gotoh): afin ceza aritmetiği için sınır durumu testleri
  docs(adr): ADR-05 test veritabanı kararı eklendi
  ci: PostgreSQL servisli ikinci test işi eklendi
  ```
- Her mantıksal birim ayrı commit; "wip" veya "fix" tek kelimelik mesaj yok
- Özellik dalı PR ile `main`'e birleştirilir

## Algoritma uygularken

- Yineleme bağıntısını docstring'in başına matematiksel olarak yaz
- Zaman ve bellek karmaşıklığını açıkça belirt
- Boşluk cezası kuralı: doğrusal modlar (`global`, `local`, `seed_extend`)
  yalnızca `gap_extend` kullanır, `gap_open` yok sayılır
  (L uzunluğundaki boşluk = `gap_extend * L`). Afin modlar (`global_affine`,
  `local_affine`) ikisini de kullanır:
  L uzunluğundaki boşluk = `gap_open + gap_extend * (L - 1)`
- Geri izleme yolunu `AlignmentResult.traceback_path` içinde döndür
  (arayüz görselleştirmesi buna bağlı)
- DP matrisini `score_matrix` içinde döndür; `keep_matrix=False`
  parametresi matrisi atlamaya izin vermeli (benchmark bunu kullanır)
- Yeni bir mod eklendiğinde `algorithms/registry.py` ve
  `core/types.AlignmentMode` birlikte güncellenir

## Yapma

- Kapsam dışı özellik ekleme (MSA, filogenetik ağaç, kimlik doğrulama) —
  bkz. `docs/01_PRD.md` "Kapsam Dışı"
- Yeni bağımlılık eklerken gerekçesini commit mesajına yazmadan ekleme
- `requirements.txt` içine test/geliştirme bağımlılığı koyma
- Testleri geçirmek için assert gevşetme; bunun yerine hatayı düzelt
- Büyük dosyaları tek seferde yeniden yazma; hedefli düzenleme yap
- İngilizce docstring yazma (proje dili Türkçe)

## Kabul kontrol listesi (her PR öncesi)

- [ ] `ruff check` ve `ruff format --check` temiz
- [ ] `pytest` tamamen yeşil
- [ ] Yeni kod için test var
- [ ] `core/` ve `algorithms/` içine framework import'u girmedi
- [ ] Yeni ortam değişkeni varsa `.env.example` güncellendi
- [ ] Davranış değiştiyse ilgili `docs/` dosyası güncellendi
