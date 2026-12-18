# Proje kuralları: Hüseyin Çayırlı portfolyo sitesi

## Kaynaklar
- Plan: _work/PLAN.md. Bir istek planla çelişiyorsa dur ve sor.
- İçerik kaynakları: _work/source/ (CV metni, örnek blog yazısı).
- Yeteneklerin kaynağı: _work/source/skills.md.
- Kaynaklarda olmayan bilgiyi uydurma. Eksik içerik için TODO(icerik) yorumu bırak ve özetinde listele.

## Teknoloji
- Saf HTML, CSS ve JavaScript; CSS veya JavaScript kütüphanesi yoktur. Düzen `assets/css/layout.css` içindeki CSS Grid ile kurulur. Simgeler yalnızca kullanılan Bootstrap Icons (MIT) simgelerini içeren tek bir SVG dosyasından (`assets/img/icons.svg`) yüklenir; `bootstrap-icons.css` veya ikon yazı tipi kullanılmaz. jQuery, framework, paketleyici, npm bağımlılığı ve dış CDN betiği/bağlantısı/iframe yoktur.
- Site derleme adımı olmadan çalışır. tools/ altındaki Python betikleri yalnızca yardımcıdır ve standart kütüphane dışında paket kullanmaz.
- Yazı tipleri Schibsted Grotesk (başlık), IBM Plex Sans (gövde) ve JetBrains Mono'dur (kod ve veri); `assets/fonts/` altında yerel `woff2` dosyalarından yüklenir, sayfalar dış servise istek atmaz.
- Her sayfanın `<head>` bölümünde stillerden önce `/assets/js/theme-init.js` bulunur. Satır içi script yasağı sürer.

## Yapı
- Her sayfanın /tr/ ve /en/ karşılığı vardır. Biri değişince diğeri de aynı komutta güncellenir.
- Ana sayfa bölüm ve üst menü sırası: Giriş (menüde yok), Hakkımda, (yayında proje varsa) Öne Çıkan Projeler, Deneyim, Son Yazılar, Yetenekler. Menüde "Ana Sayfa"/"Home" öğesi bulunmaz; TR'de görünen her yerde "Yazılar" kullanılır.
- Üst menü ve alt bilgi her HTML dosyasında düz HTML'dir. Değişirse tüm sayfalarda aynı değişiklik yapılır.
- Renk, yazı tipi, boşluk ve köşe değerleri yalnızca assets/css/tokens.css içindeki değişkenlerden gelir. Başka dosyada sabit renk kodu yazılmaz.
- Sayfa içi <style> bloğu ve style="" özniteliği kullanılmaz.
- Blog ve proje listeleri data/posts.json ve data/projects.json dosyalarından çizilir. data/projects.json içindeki her kayıtta `status` (`taslak` / `yayında`) ve `category` (`ai` / `side`) bulunur; yayında proje yokken Projeler bölümü, menü öğesi ve alt bilgi bağlantısı gizlenir, proje sayfaları `noindex` olur ve sitemap'te yer almaz. `data/posts.json` içindeki her kayıtta da `status` (`taslak` / `yayında`) bulunur; yalnızca `yayında` yazılar listelenir, feed ve sitemap'e girer.
- Öne çıkan projeler: Ana sayfadaki Öne Çıkan Projeler `status` değeri `yayında` ve `featured` değeri `true` olan en çok 3 projeyi gösterir (`ai` projeleri `side` projelerinden önce sıralanır); Tüm Projeler sayfası `Yapay zeka projeleri` ve `Yan projeler` gruplarını korur.
- Kart metni = ne + en çok 1 etki rakamı: Proje kartında 1 cümle "ne" (kim için, hangi sorunu çözdüğü; birinci tekil şahıs ve etken çatı) ile en çok 1 etki rakamı bulunur; uygun etki rakamı yoksa kartta rakam konmaz.
- Süreç ölçütleri detay sayfasında: Dosya boyutu, test sayısı, kapatılan inceleme bulgusu sayısı gibi süreç ölçütleri karta konmaz; detay sayfasının Yaklaşım veya Sonuç bölümüne taşınır. Detay sayfasında geçen kısaltma ve teknik terimler ilk geçtiği yerde açıklanır.
- E-posta düz metin olarak yazılmaz: hiçbir HTML, JSON, XML, JS veya CSS dosyasında düz metin e-posta adresi veya statik `mailto:` yer almaz; `data-*` parçaları JS ile birleştirilir (JS kapalıysa LinkedIn bağlantısı görünür).
- Geliştirme araçları teknoloji etiketi değildir: Claude Code, Cursor, Copilot, Antigravity gibi kodlama araçları teknoloji veya yetenek etiketi olarak gösterilmez.
- Tarihler tek yardımcıdan geçer: bütün tarihler `<time datetime="...">` ile yazılır ve ortak JS yardımcısından (`window.PortfolioDates.formatDate`) geçer; zaman çizelgesinde `Nis 2025 – Günümüz` / `Apr 2025 – Present`, yazılarda `2 Ara 2026` / `Dec 2, 2026` biçimi kullanılır.
- Yeni bir yetenek etiketi eklenirken data/skill-icons.json eşlemesi, marka ise assets/img/skills/ altındaki SVG dosyası ile assets/img/skills/KAYNAKLAR.md kaydı ve /tr/ ile /en/ sayfalarındaki ikon işaretlemesi de aynı komutta eklenir. Simge maske kuralı `assets/css/components.css` içine yazılır.

## Tasarım
- Teknik editoryal dil: ince çizgiler, 6px ve 12px köşe, asimetrik grid; gradyan ve gölge yoktur. Renk yalnızca `tokens.css` içindeki semantik tokenlardan, açık ve koyu çift olarak gelir.
- Başlıklarda Schibsted Grotesk, gövde metni, menü, düğme ve formlarda IBM Plex Sans, yalnızca kod ve gerçek teknik değerlerde JetBrains Mono kullanılır. Yazı boyutları `tokens.css` içindeki `clamp()` ölçeğinden (`--step-*`) gelir.
- Mobil öncelikli. 360px genişlikte yatay kaydırma olmaz; mobil menü açılıp kapanır ve Yetenekler üç grup halinde, her grupta Çekirdek ve Destek listesiyle tıklamadan görünür.
- Metin kontrastı açık ve koyu temada, butonlar dahil WCAG AA düzeyindedir; her etkileşimli öğede görünür klavye odağı vardır.
- Dokunma hedefi en az 44x44px'tir.
- `transition: all`, kart içinde kart ve büyük harfe çeviren `text-transform` yasaktır.
- Hero vitrini yalnızca `yayında` olan bir projeye bağlanır ve sayısal iddia taşımaz.
- Ana sayfadaki tüm bölüm başlıkları `h2` düzeyinde, sola yaslı, kartın dışında ve içeriğin üstündedir; solunda yer alan ve yetenek etiketleri ile Deneyim zaman çizgisindeki simgelerle çakışmayan benzersiz bir `assets/img/icons.svg` simgesi (`aria-hidden="true"`) taşır; `.navbar-nav` listesinde simge yoktur; menü ve tema düğmesi bu listenin dışındadır ve simgelidir. Hakkımda metni sola yaslıdır ve satırlar en çok 70ch genişliğindedir.
- Animasyonlar içeriği gizlemez: varsayılan durum görünürdür; CSS tek başına içerik gizlemez, yazdırma ve `prefers-reduced-motion` ortamlarında her şey son haliyle görünür.
- Yeni bileşen gerekiyorsa önce styleguide.html içine eklenir.

## İçerik ve gizlilik
- Telefon numarası siteye ve depoya girmez.
- İş deneyimi metinlerine CV'de olmayan müşteri, ürün ya da rakam eklenmez.
- Blog yazıları taşınırken metin değiştirilmez; yalnızca işaretleme değişir. Kart ve yazı sayfalarında tarih TR'de `2 Ara 2026`, EN'de `Dec 2, 2026` biçiminde görünür (`<time datetime="YYYY-MM-DD">` korunur).
- Yerleşik teknik terimler iki dilde özgün yazımıyla kullanılır: `LLM`, `RAG`, `embedding`, `fine-tuning`, `prompt` ("büyük dil modeli", "gömme", "ince ayar" yazılmaz; blog yazıları kapsam dışıdır). Türkçesi yerleşik olanlar kalır: yapay zeka ajanı, çok ajanlı sistem, vektör veritabanı, uç cihaz, bilgisayarlı görü.
- Her `yayında` blog yazısının TR ve EN sürümü vardır; EN sürüm TR metninin tam çevirisidir. Taslak kayıtların sayfası olmayabilir.
- Başlık ve etiket yazımı: bölüm ve kart başlıkları, sekme adları, etiketler, düğme ve bağlantı adları, menü ve alt bilgi öğelerinde her kelimenin ilk harfi büyük yazılır. TR'de `ve, ile, veya, ya da, de, da, ki`, EN'de `a, an, the, and, or, but, of, in, on, to, for, with, at, by` küçük kalır (ilk kelime her zaman büyüktür). Değişiklik metnin kendisinde yapılır; CSS `text-transform: capitalize` kullanılmaz. Cümleler, blog yazılarının başlığı ve metni, tarih/süreler, e-posta/adresler ve özel kısaltmalar (CI/CD, MLOps, PyTorch, FastAPI vb.) kapsam dışıdır.

## Çalışma biçimi
- Bir komut yalnızca kendi kapsamındaki dosyalara dokunur. Kapsam dışı bir sorun görürsen düzeltme, özetinde bildir.
- İş bitmeden önce python tools/check.py çalıştırılır. Hata varken iş bitmiş sayılmaz.
- Aynı kontrol iki kez başarısız olursa aynı düzeltmeyi üçüncü kez deneme; nedeni yeniden değerlendir.
- Her komutun sonunda tek commit atılır (İngilizce, kısa mesaj). git push yapılmaz.
- Kod, dosya adları ve yorumlar İngilizce; site metinleri sayfanın dilinde yazılır.
- Bitişte kısa özet ver: değişen dosyalar, kontrol çıktısı, açık TODO'lar.

## Yeni proje ekleme
- Yeni bir proje ekleneceğinde proje klasörü (`manifest.md`, `project-draft.md` ve görseller) `_work/projects/<slug>/` altına konur ve bu komut yeniden çalıştırılır.
- Kapak görseli dile göre seçilir: varsa TR sayfada ve kartta `<slug>-cover-tr.webp`, EN'de `<slug>-cover-en.webp` kullanılır; dil sürümü yoksa `<slug>-cover.webp` kullanılır.
- `data/projects.json` içinde daha önce eklenmiş projelere dokunulmaz; yalnızca yeni eklenen proje klasörleri işlenir.
