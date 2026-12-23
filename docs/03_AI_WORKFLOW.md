# Yapay Zekâ Kullanım ve Hata Günlüğü — SeqLab

> **Bu dosya geliştirme sırasında doldurulur, sonradan değil.**
> Her gün çalışmayı bitirmeden önce o günün gözlemlerini buraya yazın.
> Aşağıdaki `[DOLDUR]` işaretli yerler sizin gerçek deneyiminizle
> değiştirilmelidir — uydurulmuş örnekler değerlendirmede fark edilir.

## Kullanılan YZ Araçları

| Araç | Sürüm / Model | Kullanım amacı | Süreçteki payı |
|---|---|---|---|
| Claude Code | `[DOLDUR: örn. Opus 4.5]` | Algoritma uygulaması, test yazımı, refaktör | `[DOLDUR: ~%X]` |
| `[DOLDUR: varsa Copilot/Cursor]` | | Satır içi tamamlama | |

### Çalışma biçimi

Proje boyunca izlenen döngü:

1. **Bağlam verme** — `AGENTS.md` kök dizinde tutuldu; her oturumda proje
   kuralları (katman bağımlılıkları, test zorunluluğu, Türkçe docstring)
   otomatik olarak bağlama girdi.
2. **Küçük dilimler** — Her istem tek bir algoritma ya da tek bir uç nokta
   kapsadı. "Tüm backend'i yaz" türü geniş istemlerden kaçınıldı.
3. **Önce test, sonra kod** — Kritik algoritmalarda beklenen çıktı
   (ders kitabı örnekleri) önce teste yazıldı, sonra uygulama istendi.
4. **Oracle doğrulaması** — Üretilen her hizalama algoritması Biopython
   `PairwiseAligner` ile karşılaştırıldı (ADR-03).

## Başarılı Prompt Örnekleri

### Prompt 1 — Algoritma uygulaması (spesifikasyonla)

```
src/seqlab/algorithms/gotoh.py dosyasına Gotoh (1982) afin boşluk cezalı
hizalamayı yaz.

Zorunluluklar:
- Üç matris kullan: M (eşleşme), Ix (seq2'de boşluk), Iy (seq1'de boşluk)
- Toplam boşluk maliyeti = gap_open + gap_extend * (uzunluk - 1)
- local=True parametresi Smith-Waterman tarzı sıfır tabanı uygulasın
- Geri izleme hangi matriste olduğumuzu takip etmeli
- Dönüş tipi core.types.AlignmentResult olmalı; başka hiçbir modüle bağımlı olma
- Docstring'de yineleme bağıntısını matematiksel olarak yaz

Henüz test yazma, sadece uygulamayı ver.
```

**Neden işe yaradı:** Algoritma adı + yıl verildi (belirsizlik yok), veri
yapıları açıkça sayıldı, dönüş tipi sabitlendi, kapsam daraltıldı
("henüz test yazma").

**Sonuç:** `[DOLDUR: ilk denemede çalıştı mı, kaç düzeltme gerekti]`

---

### Prompt 2 — Test üretimi (oracle ile)

```
tests/unit/test_alignment_correctness.py yaz.

Her algoritma için Biopython PairwiseAligner'ı referans alarak
parametrik test yaz:
- 30 rastgele DNA çifti (uzunluk 20-200, tohum sabit: random.seed(42))
- 20 rastgele protein çifti, BLOSUM62
- Bizim skorumuz Biopython skoruna eşit olmalı (hizalama dizilişi
  farklı olabilir, eşit skorlu birden çok optimal hizalama olabilir;
  bunu teste yansıt)

Ayrıca sınır durumları: boş dizi, tek karakter, tamamen özdeş diziler,
hiç ortak karakteri olmayan diziler.
```

**Neden işe yaradı:** Rastgelelik tohumlandı (yinelenebilir), "birden çok
optimal hizalama olabilir" uyarısı yanlış-negatif testleri önledi.

**Sonuç:** `[DOLDUR]`

---

### Prompt 3 — `[DOLDUR: kendi en iyi prompt'unuz]`

```
[DOLDUR]
```

**Neden işe yaradı:** `[DOLDUR]`

## YZ Hataları ve İnsan Müdahalesi

> En az bir somut vaka zorunludur. Aşağıdaki şablonu kullanın.
> Gerçekten yaşadığınız olayları yazın — commit geçmişiniz bunları
> zaten gösterecektir.

### Vaka 1 — `[DOLDUR: kısa başlık]`

| | |
|---|---|
| **Ne zaman** | `[DOLDUR: tarih / hangi commit]` |
| **Hangi araç** | `[DOLDUR]` |
| **Ne istendi** | `[DOLDUR]` |

**YZ'nin ürettiği hatalı çıktı:**

```python
[DOLDUR: hatalı kod parçası]
```

**Hata nasıl fark edildi:** `[DOLDUR: hangi test patladı / hangi çıktı yanlıştı]`

**Kök neden:** `[DOLDUR]`

**İnsan müdahalesi:**

```python
[DOLDUR: düzeltilmiş kod]
```

**Alınan ders:** `[DOLDUR]`

---

### Vaka 2 — `[DOLDUR]`

`[Vaka 1 ile aynı şablon]`

---

### Beklenen hata türleri (karşılaşırsanız buraya yazın)

Bu projede YZ araçlarının tipik olarak zorlandığı noktalar — geliştirme
sırasında bunlara özellikle dikkat edin:

- **Afin boşluk geri izlemesi.** Üç matrisli Gotoh'ta durum geçişleri
  kolayca karıştırılır; skor doğru çıkarken hizalama dizilişi yanlış olabilir.
  *Kontrol:* boşluk içeren bir çiftte elle doğrulayın.
- **Yerel hizalamada başlangıç indeksi.** Geri izleme durduğunda `i` ve `j`
  bir fazla/eksik kalabilir; `seq1_start` yanlış raporlanır.
  *Kontrol:* `seq1[start:end]` hizalanmış diziyle (boşluklar çıkarılmış) eşleşmeli.
- **Matris simetrisi.** Elle girilen BLOSUM/PAM satırlarında tek bir
  kaydırma tüm skorları bozar. *Kontrol:* `matrix[(a,b)] == matrix[(b,a)]`
  ve bilinen değerler (BLOSUM62 W/W = 11, PAM250 C/C = 12).
- **Boşluk cezası işareti.** Bazı literatürde ceza pozitif yazılıp çıkarılır,
  bizde negatif yazılıp eklenir. Karıştırılırsa skorlar ters döner.
- **`float('-inf')` ile aritmetik.** Gotoh'un ilk satır/sütununda
  `-inf + sayı` beklenen davranışı verir, ancak `max()` karşılaştırmalarında
  sessiz hatalara yol açabilir.

## Süreç Değerlendirmesi

### Nerede hız kazanıldı

`[DOLDUR: örn. kalıp kod (Pydantic şemaları, SQLAlchemy modelleri),
test parametrizasyonu, Docker yapılandırması]`

### Nerede insan müdahalesi vazgeçilmezdi

`[DOLDUR: örn. mimari kararlar, ADR gerekçeleri, hangi özelliğin kapsam
dışı bırakılacağı, algoritma doğruluğunun gözle kontrolü]`

### Ölçülebilir gözlemler

| Metrik | Değer |
|---|---|
| Toplam commit sayısı | `[DOLDUR]` |
| YZ tarafından üretilip değişmeden kabul edilen kod oranı | `[DOLDUR: ~%X]` |
| YZ çıktısının düzeltme gerektirdiği vaka sayısı | `[DOLDUR]` |
| Testlerin yakaladığı YZ kaynaklı hata sayısı | `[DOLDUR]` |
