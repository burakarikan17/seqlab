# Ürün Gereksinim Dokümanı (PRD) — SeqLab

| | |
|---|---|
| **Proje** | SeqLab — Biyolojik Dizi Hizalama ve Analiz Platformu |
| **Ders** | Hesaplamalı Biyoloji ve Algoritma Tasarımı |
| **Sürüm** | 1.0 (MVP) |
| **Durum** | Geliştirme |

---

## Problem

Dizi hizalama (sequence alignment), hesaplamalı biyolojinin temel işlemidir:
iki DNA/RNA/protein dizisinin evrimsel akrabalığını, ortak işlevsel
bölgelerini ve mutasyon noktalarını ortaya çıkarır. Ancak alandaki mevcut
araçlar iki uçta toplanmıştır:

1. **Üretim araçları** (EMBOSS Needle, BLAST, Clustal Omega) doğru ve hızlıdır,
   fakat *kara kutudur*. Kullanıcı yalnızca nihai hizalamayı görür; skorun
   nasıl oluştuğunu, dinamik programlama matrisinin nasıl dolduğunu veya
   geri izleme yolunun neden o köşegeni seçtiğini göremez.
2. **Eğitim amaçlı demolar** matrisi gösterir, ancak genellikle tek algoritma
   içerir, afin boşluk cezasını desteklemez, tarayıcıda 50 karakterden uzun
   diziyi kaldıramaz ve algoritmaların birbirine göre maliyetini ölçmez.

Bunun sonucunda, dizi hizalamayı *öğrenen* bir öğrenci ile onu *kullanan* bir
araştırmacı arasında bir araç boşluğu vardır. Bir öğrenci "Smith-Waterman
neden yerel hizalama bulur?" sorusunu matris üzerinde göremez; bir araştırmacı
ise "bu iki dizide afin boşluk cezası doğrusal cezadan farklı bir sonuç verir
mi?" sorusunu tek ekranda karşılaştıramaz.

**SeqLab bu boşluğu kapatır:** üretim kalitesinde doğru hizalama üretirken,
hesabın her adımını görünür kılar ve algoritmaların ampirik maliyetini ölçer.

## Hedef Kitle

| Kullanıcı | İhtiyaç | SeqLab'in karşılığı |
|---|---|---|
| **Lisans öğrencisi** (birincil) | DP matrisini ve geri izlemeyi görerek algoritmayı anlamak | Animasyonlu matris, adım adım geri izleme, parametre değiştirip sonucun nasıl değiştiğini görme |
| **Araştırmacı / lisansüstü** | İki diziyi hızlıca, farklı skorlama şemalarıyla karşılaştırmak | Dört algoritma, BLOSUM62/PAM250/EDNAFULL desteği, FASTA girdisi, indirilebilir sonuç |
| **Öğretim elemanı** | Derste canlı örnek göstermek | Paylaşılabilir analiz bağlantısı, hazır örnek dizi kütüphanesi |
| **Yazılım geliştirici** | Hizalamayı kendi hattına entegre etmek | OpenAPI şemalı REST uç noktaları |

## Kullanıcı Hikâyeleri

### Çekirdek (MVP'de olmak zorunda)

- **US-01** — Bir öğrenci olarak, iki diziyi FASTA veya düz metin olarak
  yapıştırmak istiyorum; böylece dosya hazırlamakla uğraşmadan analiz
  başlatabilirim.
- **US-02** — Bir öğrenci olarak, hizalama algoritmasını (global, yerel, afin,
  heuristik) seçmek istiyorum; böylece aynı dizi çifti üzerinde
  algoritmaların farkını görebilirim.
- **US-03** — Bir öğrenci olarak, skorlama matrisini ve boşluk cezalarını
  değiştirmek istiyorum; böylece parametrelerin sonuca etkisini
  gözlemleyebilirim.
- **US-04** — Bir öğrenci olarak, dinamik programlama matrisini ısı haritası
  olarak ve geri izleme yolunu üzerinde işaretlenmiş görmek istiyorum;
  böylece algoritmanın hangi kararları verdiğini anlayabilirim.
- **US-05** — Bir araştırmacı olarak, hizalama istatistiklerini (özdeşlik %,
  benzerlik %, boşluk %, kapsam) görmek istiyorum; böylece sonucun
  biyolojik anlamlılığını değerlendirebilirim.
- **US-06** — Bir araştırmacı olarak, sistemin ayakta olup olmadığını
  programatik olarak kontrol etmek istiyorum; böylece otomasyon
  hattıma güvenle bağlayabilirim.

### Ayırt edici (MVP'de olmak zorunda — projenin özgün değeri)

- **US-07** — Bir öğrenci olarak, algoritmaların artan dizi uzunluğundaki
  çalışma süresini ölçen bir karşılaştırma çalıştırmak istiyorum; böylece
  teorik O(nm) karmaşıklığını ampirik olarak doğrulayabilirim.
- **US-08** — Bir öğrenci olarak, heuristik hizalamanın tam DP'ye göre kaç
  kat daha az hücre hesapladığını ve bunun karşılığında hangi duyarlılığı
  kaybettiğini görmek istiyorum; böylece hız/doğruluk ödünleşimini
  somut olarak kavrayabilirim.

### Destekleyici

- **US-09** — Bir kullanıcı olarak, önceki analizlerimi listeleyip tekrar
  açmak istiyorum; böylece sonuçları kaybetmeden karşılaştırma yapabilirim.
- **US-10** — Bir kullanıcı olarak, hazır örnek dizilerden (insan/fare
  hemoglobin, p53 vb.) birini tek tıkla yüklemek istiyorum; böylece
  aracı denemek için dizi aramak zorunda kalmam.

- **US-11** — Bir öğretim elemanı olarak, bir analizin bağlantısını paylaşmak
  istiyorum; böylece derste öğrenciler aynı sonucu kendi tarayıcılarında
  açabilir.

## MVP Kapsamı

4–5 haftada (bu projede 7 günde) canlıya alınacak özellikler:

| # | Özellik | Hikâye |
|---|---|---|
| 1 | FASTA + düz metin girdi ayrıştırma, alfabe otomatik tespiti, doğrulama | US-01 |
| 2 | Needleman-Wunsch global hizalama (doğrusal boşluk) | US-02 |
| 3 | Smith-Waterman yerel hizalama (doğrusal boşluk) | US-02 |
| 4 | Gotoh afin boşluk cezalı hizalama (global + yerel) | US-02 |
| 5 | k-mer tohumlamalı heuristik hizalama | US-02, US-08 |
| 6 | BLOSUM62 / PAM250 / EDNAFULL skorlama matrisleri + özel match/mismatch | US-03 |
| 7 | DP matrisi ısı haritası + geri izleme yolu görselleştirmesi | US-04 |
| 8 | Hizalama istatistikleri paneli | US-05 |
| 9 | `/health` uç noktası + yapısal loglama | US-06 |
| 10 | Karmaşıklık benchmark sayfası (süre vs. uzunluk grafiği) | US-07, US-08 |
| 11 | Analiz geçmişi (PostgreSQL'de kalıcı) | US-09 |
| 12 | Örnek dizi kütüphanesi | US-10 |
| 13 | OpenAPI şemalı REST API | Geliştirici |
| 14 | Bağlantıyla analiz paylaşımı | US-11 |

### Kabul ölçütleri (MVP "bitti" tanımı)

- Needleman-Wunsch ve Smith-Waterman, Biopython `PairwiseAligner` ile aynı
  skoru üretir (testlerde doğrulanır).
- 1000×1000 karakterlik dizi çifti global modda 10 saniyenin altında döner.
- Heuristik mod, 2000×2000 dizi çiftinde tam DP'ye göre en az 5× daha az
  hücre hesaplar.
- Canlı URL ve `/health` uç noktası dış ağdan erişilebilir.
- CI hattı (lint + test) yeşil geçer.

## Kapsam Dışı

Bu sürümde **bilinçli olarak** yapılmayacaklar ve gerekçeleri:

| Özellik | Neden kapsam dışı |
|---|---|
| Çoklu dizi hizalama (MSA, Clustal/MUSCLE) | İkili hizalamadan farklı bir problem sınıfı (NP-zor, ilerleyici heuristik gerekir). Tek başına bir dönem projesi. |
| Veritabanı araması (gerçek BLAST) | Milyonlarca dizilik indeks ve altyapı gerektirir; ücretsiz barındırma katmanında mümkün değil. |
| Filogenetik ağaç çıkarımı (UPGMA/NJ) | MSA'ya bağımlı; MSA kapsam dışı olduğu için o da dışarıda. |
| Kullanıcı hesapları / kimlik doğrulama | MVP'de kimliksiz oturum belirteci yeterli; auth ürün değerine katkı sağlamaz, risk ve süre ekler. |
| Protein 3B yapı görselleştirme | Hizalama probleminden bağımsız bir alan (PyMOL/NGL dünyası). |
| 5000 karakterden uzun diziler | Tam DP matrisi 25M hücreye çıkar; tarayıcıya gönderilemez. Sınır bilinçli olarak konmuştur. |
| Mobil uygulama | Hedef kullanım masaüstü tarayıcı; responsive web yeterli. |
| Gerçek zamanlı iş birliği | Kullanıcı ihtiyacı doğrulanmamış. |

## Riskler ve Azaltımlar

| Risk | Etki | Azaltım |
|---|---|---|
| DP matrisi büyük dizilerde tarayıcıyı kilitler | Yüksek | 200×200 üzerinde matris gönderilmez, yalnızca hizalama döner; arayüz uyarı gösterir |
| Ücretsiz barındırma uyku moduna geçer | Orta | `/health` uç noktası + README'de 30–60 sn uyanma notu; demo videosunda önceden ısıtılır |
| Afin boşluk geri izlemesi hatalı kurulursa sessizce yanlış sonuç verir | Yüksek | Biopython oracle karşılaştırması zorunlu test; sınır durumları (boş dizi, tek karakter) ayrıca test edilir |
| Tek kişilik ekip, 7 gün | Orta | Günlük kapsam dilimlenmiş, her gün çalışan bir artımla biter; ayırt edici özellikler (benchmark) 5. günde |
