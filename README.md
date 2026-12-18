# Hüseyin Çayırlı — Portfolyo ve Blog

Saf HTML, CSS ve JavaScript ile hazırlanmış, Türkçe (`/tr/`) ve İngilizce (`/en/`) iki dilli kişisel portfolyo ve teknik blog sitesi. Derleme adımı veya harici bağımlılık yoktur.

Canlı adres: `https://hcayirli.github.io`

## Yerelde çalıştırma

Blog ve proje listeleri `data/posts.json` ve `data/projects.json` dosyalarını `fetch` ile okuduğu için site `file://` yerine yerel bir HTTP sunucusu üzerinden açılmalıdır:

```bash
python -m http.server 8000
```

Tarayıcıda açılacak adresler:

- Dil yönlendirmesi: `http://localhost:8000/`
- Türkçe ana sayfa: `http://localhost:8000/tr/`
- İngilizce ana sayfa: `http://localhost:8000/en/`
- Tasarım sistemi önizlemesi: `http://localhost:8000/styleguide.html`

## Yeni yazı ekleme adımları

1. `_template/post.html` dosyasını `tr/blog/<slug>/index.html` konumuna kopyalayın (İngilizce çevirisi varsa `en/blog/<slug>/index.html` olarak da oluşturun).
2. Sayfa başlığı (`<title>`), `meta[name="description"]`, `canonical`, `hreflang`, Open Graph (`og:*`), Twitter Card (`twitter:*`) ve JSON-LD (`BlogPosting`) alanlarını yazıya göre doldurun.
3. Yazı gövdesini, tarihi, okuma süresini, etiketleri, içindekiler listesini ve kaynak bağlantısını güncelleyin.
4. `data/posts.json` dizisine yazının kaydını ekleyin (`slug`, `lang`, `title`, `summary`, `date`, `readingTime`, `tags`, `translation`, `status`). `status` değeri `yayında` olmayan yazı sitede, feed'lerde ve sitemap'te görünmez.
5. Feed ve site haritasını güncelleyin:
   ```bash
   python tools/build_feeds.py
   ```
6. Tüm doğrulama kontrollerini çalıştırın:
   ```bash
   python tools/check.py
   ```
7. Değişiklikleri commit edip `main` dalına gönderin.

## Doğrulama ve feed komutları

Python betikleri yalnızca Python 3 standart kütüphanesini kullanır:

- `python tools/check.py`: Tüm HTML, JSON, XML, CSS ve JS dosyalarını tarar; iç bağlantıları, `hreflang` karşılıklılığını, `canonical` / `og:url` / `og:image` / JSON-LD metadata alanlarını, RSS ve `sitemap.xml` tutarlılığını, `robots.txt` kurallarını, satır içi stil yasağını ve `assets/css/tokens.css` dışı sabit renk kullanımını denetler.
- `python tools/build_feeds.py`: `data/posts.json` ve mevcut `/tr/` ile `/en/` HTML sayfalarından `tr/feed.xml`, `en/feed.xml` ve `sitemap.xml` dosyalarını üretir.

## Yayın (GitHub Pages)

Site, `.github/workflows/pages.yml` iş akışı üzerinden GitHub Actions ile GitHub Pages'e yayınlanır. İş akışı `main` dalına her gönderimde `python3 tools/check.py` doğrulamasını çalıştırır ve yalnızca yayınlanacak genel site dosyalarını (`index.html`, `404.html`, `robots.txt`, `sitemap.xml`, `tr/`, `en/`, `assets/`, `data/`) paketleyip yayınlar; `_template/`, `tools/`, `.agents/`, `AGENTS.md`, `styleguide.html`, `README.md` ve `assets/css/styleguide.css` canlı sitede sunulmaz.
