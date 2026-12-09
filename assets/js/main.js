(function () {
  'use strict';

  var STORAGE_KEY = 'preferredLang';
  var SUPPORTED_LANGS = ['tr', 'en'];
  var HOME_SECTION_ANCHORS = [
    ['giris', 'intro'],
    ['hakkimda', 'about'],
    ['deneyim', 'experience'],
    ['yetenekler', 'skills'],
    ['projeler', 'projects'],
    ['yazilar', 'posts'],
    ['egitim', 'education'],
    ['iletisim', 'contact']
  ];

  var UI_TEXT = {
    tr: {
      emptyProjects: 'Henüz öne çıkan proje eklenmedi. Yakında burada yer alacak.',
      emptyPosts: 'Henüz yayımlanmış yazı bulunmuyor. Yakında burada yer alacak.',
      detail: 'Detay',
      github: 'GitHub',
      demo: 'Demo',
      source: 'Kaynak',
      readUnit: 'dk',
      blogBase: '/tr/blog/',
      projectBase: '/tr/projeler/'
    },
    en: {
      emptyProjects: 'No featured projects yet. Coming soon.',
      emptyPosts: 'No published posts yet. Coming soon.',
      detail: 'Details',
      github: 'GitHub',
      demo: 'Demo',
      source: 'Source',
      readUnit: 'min',
      blogBase: '/en/blog/',
      projectBase: '/en/projects/'
    }
  };

  function getPageLang() {
    var htmlLang = (document.documentElement.getAttribute('lang') || '').toLowerCase();
    return htmlLang.indexOf('en') === 0 ? 'en' : 'tr';
  }

  function resolveText(value, lang) {
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      return value[lang] || value.tr || value.en || '';
    }
    return typeof value === 'string' ? value : '';
  }

  function clearElement(el) {
    while (el.firstChild) {
      el.removeChild(el.firstChild);
    }
  }

  function renderEmptyState(container, message) {
    clearElement(container);
    var p = document.createElement('p');
    p.className = 'empty-state';
    p.textContent = message;
    container.appendChild(p);
  }

  function createExternalLink(href, label) {
    var a = document.createElement('a');
    a.href = href;
    a.textContent = label;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    return a;
  }

  function renderFeaturedProjects(container, items, lang, strings) {
    var featured = [];
    for (var i = 0; i < items.length; i += 1) {
      if (items[i] && items[i].featured === true) {
        featured.push(items[i]);
      }
    }
    if (featured.length === 0) {
      for (var j = 0; j < items.length; j += 1) {
        if (items[j]) {
          featured.push(items[j]);
        }
      }
    }
    featured = featured.slice(0, 3);

    if (featured.length === 0) {
      renderEmptyState(container, strings.emptyProjects);
      return;
    }

    clearElement(container);
    var grid = document.createElement('div');
    grid.className = 'project-grid';

    for (var k = 0; k < featured.length; k += 1) {
      var item = featured[k];
      var card = document.createElement('article');
      card.className = 'project-card';

      var header = document.createElement('div');
      header.className = 'project-card__header';

      var title = document.createElement('h3');
      title.className = 'project-card__title';
      title.textContent = resolveText(item.title || item.name, lang);
      header.appendChild(title);

      if (item.date) {
        var date = document.createElement('span');
        date.className = 'project-card__date';
        date.textContent = String(item.date);
        header.appendChild(date);
      }
      card.appendChild(header);

      var summaryText = resolveText(item.summary, lang);
      if (summaryText) {
        var summary = document.createElement('p');
        summary.className = 'project-card__summary';
        summary.textContent = summaryText;
        card.appendChild(summary);
      }

      var footer = document.createElement('div');
      footer.className = 'project-card__footer';

      var tags = Array.isArray(item.tags) ? item.tags : (Array.isArray(item.technologies) ? item.technologies : []);
      if (tags.length > 0) {
        var tagList = document.createElement('ul');
        tagList.className = 'tag-list';
        for (var t = 0; t < tags.length; t += 1) {
          var tagItem = document.createElement('li');
          tagItem.className = 'tag';
          tagItem.textContent = resolveText(tags[t], lang) || String(tags[t]);
          tagList.appendChild(tagItem);
        }
        footer.appendChild(tagList);
      }

      var links = item.links && typeof item.links === 'object' ? item.links : {};
      var detailHref = item.detailUrl || links.detail || (item.hasDetail && item.slug ? strings.projectBase + item.slug + '/' : '');
      var githubHref = item.github || links.github || '';
      var demoHref = item.demo || links.demo || '';

      if (detailHref || githubHref || demoHref) {
        var linksWrap = document.createElement('div');
        linksWrap.className = 'project-card__links';
        if (detailHref) {
          var detailLink = document.createElement('a');
          detailLink.href = detailHref;
          detailLink.textContent = strings.detail;
          linksWrap.appendChild(detailLink);
        }
        if (githubHref) {
          linksWrap.appendChild(createExternalLink(githubHref, strings.github));
        }
        if (demoHref) {
          linksWrap.appendChild(createExternalLink(demoHref, strings.demo));
        }
        footer.appendChild(linksWrap);
      }

      card.appendChild(footer);
      grid.appendChild(card);
    }

    container.appendChild(grid);
  }

  function renderLatestPosts(container, items, lang, strings) {
    var filtered = [];
    for (var i = 0; i < items.length; i += 1) {
      var post = items[i];
      if (!post) {
        continue;
      }
      if (!post.lang || post.lang === lang || (lang === 'en' && post.lang === 'tr')) {
        filtered.push(post);
      }
    }

    filtered.sort(function (a, b) {
      var da = a.date || '';
      var db = b.date || '';
      if (da < db) {
        return 1;
      }
      if (da > db) {
        return -1;
      }
      return 0;
    });

    filtered = filtered.slice(0, 3);
    if (filtered.length === 0) {
      renderEmptyState(container, strings.emptyPosts);
      return;
    }

    clearElement(container);
    var list = document.createElement('ul');
    list.className = 'post-list';

    for (var j = 0; j < filtered.length; j += 1) {
      var entry = filtered[j];
      var row = document.createElement('li');
      row.className = 'post-row';

      var link = document.createElement('a');
      link.className = 'post-row__link';
      var postBase = entry.lang === 'en' ? '/en/blog/' : '/tr/blog/';
      link.href = entry.url || (entry.slug ? postBase + entry.slug + '/' : strings.blogBase);

      var metaParts = [];
      if (entry.date) {
        metaParts.push(String(entry.date));
      }
      if (entry.readingTime !== undefined && entry.readingTime !== null && entry.readingTime !== '') {
        var rt = typeof entry.readingTime === 'number'
          ? entry.readingTime + ' ' + strings.readUnit
          : resolveText(entry.readingTime, lang);
        if (rt) {
          metaParts.push(rt);
        }
      }
      if (metaParts.length > 0) {
        var meta = document.createElement('span');
        meta.className = 'post-row__meta';
        meta.textContent = metaParts.join(' · ');
        link.appendChild(meta);
      }

      var body = document.createElement('div');
      body.className = 'post-row__body';

      var title = document.createElement('h3');
      title.className = 'post-row__title';
      title.textContent = resolveText(entry.title, lang);
      body.appendChild(title);

      var summaryText = resolveText(entry.summary, lang);
      if (summaryText) {
        var summary = document.createElement('p');
        summary.className = 'post-row__summary';
        summary.textContent = summaryText;
        body.appendChild(summary);
      }

      link.appendChild(body);
      row.appendChild(link);
      list.appendChild(row);
    }

    container.appendChild(list);
  }

  function loadJsonArray(url, onSuccess, onEmpty) {
    if (typeof window.fetch !== 'function') {
      onEmpty();
      return;
    }
    window.fetch(url, { cache: 'no-cache' })
      .then(function (response) {
        if (!response.ok) {
          throw new Error('HTTP ' + response.status);
        }
        return response.json();
      })
      .then(function (data) {
        if (!Array.isArray(data) || data.length === 0) {
          onEmpty();
          return;
        }
        onSuccess(data);
      })
      .catch(function () {
        onEmpty();
      });
  }

  function initHomeLists() {
    var lang = getPageLang();
    var strings = UI_TEXT[lang];

    var projectsEl = document.getElementById('featured-projects');
    if (projectsEl) {
      loadJsonArray(
        '/data/projects.json',
        function (items) {
          renderFeaturedProjects(projectsEl, items, lang, strings);
        },
        function () {
          renderEmptyState(projectsEl, strings.emptyProjects);
        }
      );
    }

    var postsEl = document.getElementById('latest-posts');
    if (postsEl) {
      loadJsonArray(
        '/data/posts.json',
        function (items) {
          renderLatestPosts(postsEl, items, lang, strings);
        },
        function () {
          renderEmptyState(postsEl, strings.emptyPosts);
        }
      );
    }
  }

  function savePreferredLanguage(lang) {
    if (SUPPORTED_LANGS.indexOf(lang) === -1) {
      return;
    }
    try {
      window.localStorage.setItem(STORAGE_KEY, lang);
    } catch (err) {
      // Ignore storage errors in restricted browsing contexts.
    }
  }

  function isHomePath(path) {
    return path === '/tr/' || path === '/en/' || path === '/tr/index.html' || path === '/en/index.html';
  }

  function mapSectionAnchor(hashId, targetLang, shouldMapHome) {
    var decoded = hashId;
    try {
      decoded = decodeURIComponent(hashId);
    } catch (err) {
      // Keep original hashId if decoding fails.
    }
    if (shouldMapHome) {
      var normalized = decoded.toLowerCase();
      for (var i = 0; i < HOME_SECTION_ANCHORS.length; i += 1) {
        var pair = HOME_SECTION_ANCHORS[i];
        if (pair[0] === normalized || pair[1] === normalized) {
          return targetLang === 'en' ? pair[1] : pair[0];
        }
      }
    }
    return hashId;
  }

  function initLanguageSwitcher() {
    var links = document.querySelectorAll('[data-lang-switch]');
    var entries = [];

    for (var i = 0; i < links.length; i += 1) {
      var el = links[i];
      var rawHref = el.getAttribute('href') || '';
      var hashIndex = rawHref.indexOf('#');
      var baseHref = hashIndex === -1 ? rawHref : rawHref.slice(0, hashIndex);
      var targetLang = el.getAttribute('data-lang-switch') || '';
      entries.push({
        el: el,
        baseHref: baseHref,
        lang: targetLang
      });
    }

    function syncSwitcherAnchors() {
      var currentHash = window.location.hash || '';
      var rawId = currentHash.charAt(0) === '#' ? currentHash.slice(1) : currentHash;
      var onHome = isHomePath(window.location.pathname);

      for (var j = 0; j < entries.length; j += 1) {
        var entry = entries[j];
        if (!rawId) {
          entry.el.setAttribute('href', entry.baseHref);
        } else {
          var mapped = mapSectionAnchor(rawId, entry.lang, onHome && isHomePath(entry.baseHref));
          entry.el.setAttribute('href', entry.baseHref + '#' + mapped);
        }
      }
    }

    syncSwitcherAnchors();
    window.addEventListener('hashchange', syncSwitcherAnchors);

    for (var k = 0; k < entries.length; k += 1) {
      entries[k].el.addEventListener('click', function (event) {
        syncSwitcherAnchors();
        var lang = event.currentTarget.getAttribute('data-lang-switch');
        savePreferredLanguage(lang);
      });
    }
  }

  function init() {
    initLanguageSwitcher();
    initHomeLists();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
}());
