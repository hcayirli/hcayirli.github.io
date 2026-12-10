# Proje kuralları: Hüseyin Çayırlı portfolyo sitesi

## Kaynaklar
- Plan: _work/PLAN.md. Bir istek planla çelişiyorsa dur ve sor.
- İçerik kaynakları: _work/source/ (CV metni, örnek blog yazısı).
- Yeteneklerin kaynağı: _work/source/skills.md.
- Kaynaklarda olmayan bilgiyi uydurma. Eksik içerik için TODO(icerik) yorumu bırak ve özetinde listele.

## Teknoloji
- Saf HTML, CSS ve JavaScript; yerel dosya olarak yalnızca Bootstrap 5 (`bootstrap.min.css`, `bootstrap.bundle.min.js`) ve Bootstrap Icons (`bootstrap-icons.css`, `woff2`/`woff`) serbesttir. Başka kütüphane, jQuery, framework, paketleyici, npm bağımlılığı ve dış CDN betiği/bağlantısı/iframe yoktur.
- Site derleme adımı olmadan çalışır. tools/ altındaki Python betikleri yalnızca yardımcıdır ve standart kütüphane dışında paket kullanmaz.
- Yazı tipleri (Montserrat ve Open Sans) assets/fonts/ altından yüklenir; sayfalar dış servise istek atmaz.

## Yapı
- Her sayfanın /tr/ ve /en/ karşılığı vardır. Biri değişince diğeri de aynı komutta güncellenir.
- Üst menü ve alt bilgi her HTML dosyasında düz HTML'dir. Değişirse tüm sayfalarda aynı değişiklik yapılır.
- Renk, yazı tipi, boşluk ve köşe değerleri yalnızca assets/css/tokens.css içindeki değişkenlerden gelir. Başka dosyada sabit renk kodu yazılmaz.
- Sayfa içi <style> bloğu ve style="" özniteliği kullanılmaz.
- Blog ve proje listeleri data/posts.json ve data/projects.json dosyalarından çizilir.
- Yeni bir yetenek etiketi eklenirken data/skill-icons.json eşlemesi, marka ise assets/img/skills/ altındaki SVG dosyası ile assets/img/skills/KAYNAKLAR.md kaydı ve /tr/ ile /en/ sayfalarındaki ikon işaretlemesi de aynı komutta eklenir.

## Tasarım
- TemplateMo 590 Topic Listing teması temel alınır: büyük yuvarlak köşeler (100px / 20px / 10px), gölgeli beyaz kartlar, yumuşatılmış mavi palet (`#4C6FBF`, `#A9BCE6`, `#F3F6FC`, `#D3DCF0`, `#1E2433`) ve gradyanlı giriş/üst bölümler.
- Başlıklarda Montserrat, gövde metninde Open Sans kullanılır; kod bloklarında sistem monospace yazı tipi kullanılır.
- Mobil öncelikli. 360px genişlikte yatay kaydırma olmaz; mobil menü açılıp kapanır ve sekmeler klavyeyle gezilebilir.
- Metin kontrastı butonlar ve gradyan üzerindeki metinler dahil WCAG AA düzeyindedir; her etkileşimli öğede görünür klavye odağı vardır.
- Yeni bir bölüm başlığı eklendiğinde solunda yer alan ve yetenek etiketleri ile Deneyim zaman çizgisindeki simgelerle çakışmayan benzersiz bir Bootstrap Icons simgesiyle (`aria-hidden="true"`) birlikte eklenir; üst menüye simge eklenmez.
- Yeni bileşen gerekiyorsa önce styleguide.html içine eklenir.

## İçerik ve gizlilik
- Telefon numarası siteye ve depoya girmez.
- İş deneyimi metinlerine CV'de olmayan müşteri, ürün ya da rakam eklenmez.
- Blog yazıları taşınırken metin değiştirilmez; yalnızca işaretleme değişir.
- Her blog yazısının TR ve EN sürümü vardır; EN sürüm TR metninin tam çevirisidir.
- Başlık ve etiket yazımı: bölüm ve kart başlıkları, sekme adları, etiketler, düğme ve bağlantı adları, menü ve alt bilgi öğelerinde her kelimenin ilk harfi büyük yazılır. TR'de `ve, ile, veya, ya da, de, da, ki`, EN'de `a, an, the, and, or, but, of, in, on, to, for, with, at, by` küçük kalır (ilk kelime her zaman büyüktür). Değişiklik metnin kendisinde yapılır; CSS `text-transform: capitalize` kullanılmaz. Cümleler, blog yazılarının başlığı ve metni, tarih/süreler, e-posta/adresler ve özel kısaltmalar (CI/CD, MLOps, PyTorch, FastAPI vb.) kapsam dışıdır.

## Çalışma biçimi
- Bir komut yalnızca kendi kapsamındaki dosyalara dokunur. Kapsam dışı bir sorun görürsen düzeltme, özetinde bildir.
- İş bitmeden önce python tools/check.py çalıştırılır. Hata varken iş bitmiş sayılmaz.
- Aynı kontrol iki kez başarısız olursa aynı düzeltmeyi üçüncü kez deneme; nedeni yeniden değerlendir.
- Her komutun sonunda tek commit atılır (İngilizce, kısa mesaj). git push yapılmaz.
- Kod, dosya adları ve yorumlar İngilizce; site metinleri sayfanın dilinde yazılır.
- Bitişte kısa özet ver: değişen dosyalar, kontrol çıktısı, açık TODO'lar.
