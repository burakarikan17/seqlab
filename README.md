# SeqLab — Biyolojik Dizi Hizalama ve Analiz Platformu

> Hesaplamalı Biyoloji ve Algoritma Tasarımı dersi dönem projesi

Dizi hizalama algoritmalarını sıfırdan uygulayan, dinamik programlama
matrisini görselleştiren ve algoritmaların ampirik karmaşıklığını ölçen
bir web platformu.

## Proje Özeti

SeqLab iki DNA, RNA veya protein dizisini dört farklı algoritmayla hizalar
ve hesabın her adımını görünür kılar: DP matrisi ısı haritası olarak çizilir,
geri izleme yolu üzerinde işaretlenir, skorun nasıl oluştuğu adım adım
izlenebilir. Ayrıca algoritmaların artan dizi uzunluğundaki çalışma süresini
ölçerek teorik O(nm) karmaşıklığı ampirik olarak doğrular.

### Uygulanan algoritmalar

| Algoritma | Tür | Boşluk modeli | Karmaşıklık |
|---|---|---|---|
| **Needleman-Wunsch** (1970) | Global | Doğrusal | O(nm) zaman, O(nm) bellek |
| **Smith-Waterman** (1981) | Yerel | Doğrusal | O(nm) zaman, O(nm) bellek |
| **Gotoh** (1982) | Global + Yerel | Afin | O(nm) zaman, 3×O(nm) bellek |
| **k-mer seed-and-extend** | Yerel (heuristik) | Doğrusal | O(n + m + b·w) beklenen |

Hiçbir hazır hizalama kütüphanesi kullanılmamıştır. Doğruluk, Biopython
`PairwiseAligner` referans alınarak testlerle kanıtlanmıştır (bkz. ADR-03).

## Canlı Erişim

- **Canlı uygulama:** `[DOLDUR: https://seqlab-xxxx.onrender.com]`
- **Sağlık kontrolü:** `[DOLDUR: https://seqlab-xxxx.onrender.com/health]`
- **API dokümantasyonu:** `[DOLDUR: .../docs]`

> Ücretsiz barındırma katmanı kullanıldığı için uygulama bir süre
> kullanılmazsa uyku moduna geçer; ilk istek 30–60 saniye sürebilir.

## Kurulum ve Çalıştırma

### Docker ile (önerilen)

```bash
git clone https://github.com/[DOLDUR]/seqlab.git
cd seqlab
cp .env.example .env
docker compose up --build
```

Uygulama `http://localhost:8000` adresinde açılır.

### Yerel geliştirme

Python 3.12 veya üzeri gerekir.

```bash
# Backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn seqlab.api.app:app --reload --app-dir src

# Frontend (ayrı terminal)
cd web && npm install && npm run dev
```

### Testler

```bash
pytest --cov=src/seqlab --cov-report=term-missing
ruff check src tests
```

## Dokümantasyon

| Dosya | İçerik |
|---|---|
| [`docs/01_PRD.md`](docs/01_PRD.md) | Problem, hedef kitle, kullanıcı hikâyeleri, MVP ve kapsam dışı |
| [`docs/02_ARCHITECTURE.md`](docs/02_ARCHITECTURE.md) | Sistem mimarisi, ERD, API özeti, 6 mimari karar kaydı |
| [`docs/03_AI_WORKFLOW.md`](docs/03_AI_WORKFLOW.md) | YZ araçlarının kullanımı, başarılı istemler, hata vakaları |
| [`docs/04_TEST_REPORT.md`](docs/04_TEST_REPORT.md) | Test stratejisi, kapsam, ampirik karmaşıklık doğrulaması |
| [`AGENTS.md`](AGENTS.md) | YZ kodlama asistanı kuralları |

## Teknoloji Yığını

FastAPI · React 18 + TypeScript · PostgreSQL · SQLAlchemy · Docker ·
GitHub Actions · Render

## Lisans

MIT
