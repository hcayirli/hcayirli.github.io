(function () {
  'use strict';

  var STORAGE_KEY = 'preferredLang';
  var MONTHS_TR = ['Oca', 'Şub', 'Mar', 'Nis', 'May', 'Haz', 'Tem', 'Ağu', 'Eyl', 'Eki', 'Kas', 'Ara'];
  var MONTHS_EN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var SUPPORTED_LANGS = ['tr', 'en'];
  var HOME_SECTION_ANCHORS = [
    ['giris', 'intro'],
    ['hakkimda', 'about'],
    ['projeler', 'projects'],
    ['deneyim', 'experience'],
    ['yazilar', 'posts'],
    ['yetenekler', 'skills']
  ];
  var CASE_SECTION_ANCHORS = [
    ['yaklasim', 'approach'],
    ['sonuc', 'results'],
    ['teknolojiler', 'technologies']
  ];
  var CASE_PATH_RE = /^\/(tr\/projeler|en\/projects)\/[^/]+\//;

  function prefersReducedMotion() {
    return Boolean(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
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

  function mapSectionAnchor(hashId, targetLang, pairs) {
    var decoded = hashId;
    try {
      decoded = decodeURIComponent(hashId);
    } catch (err) {
      // Keep original hashId if decoding fails.
    }
    if (pairs) {
      var normalized = decoded.toLowerCase();
      for (var i = 0; i < pairs.length; i += 1) {
        var pair = pairs[i];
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
      var onCase = CASE_PATH_RE.test(window.location.pathname);

      for (var j = 0; j < entries.length; j += 1) {
        var entry = entries[j];
        if (!rawId) {
          entry.el.setAttribute('href', entry.baseHref);
        } else {
          var pairs = null;
          if (onHome && isHomePath(entry.baseHref)) {
            pairs = HOME_SECTION_ANCHORS;
          } else if (onCase && CASE_PATH_RE.test(entry.baseHref)) {
            pairs = CASE_SECTION_ANCHORS;
          }
          var mapped = mapSectionAnchor(rawId, entry.lang, pairs);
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

  function initStickyNavbar() {
    var navbar = document.querySelector('.navbar[data-sticky-nav="true"]');
    if (!navbar) {
      return;
    }

    function updateSticky() {
      if (window.scrollY > 24) {
        navbar.classList.add('is-sticky');
      } else {
        navbar.classList.remove('is-sticky');
      }
    }

    updateSticky();
    window.addEventListener('scroll', updateSticky, { passive: true });
  }

  function initSmoothScrollAndScrollSpy() {
    var navbar = document.querySelector('.navbar');
    var activeObserver = null;
    var heroObserver = null;
    var currentSections = [];
    var intersectingIds = Object.create(null);
    var heroInView = true;

    document.addEventListener('click', function (event) {
      var anchor = event.target && event.target.closest ? event.target.closest('a[href^="#"]') : null;
      if (!anchor) {
        return;
      }
      var linkHref = anchor.getAttribute('href') || '';
      if (linkHref === '#' || linkHref.length < 2) {
        return;
      }
      if (linkHref === '#top') {
        event.preventDefault();
        window.scrollTo({
          top: 0,
          behavior: prefersReducedMotion() ? 'auto' : 'smooth'
        });
        if (window.history && typeof window.history.replaceState === 'function') {
          window.history.replaceState(null, '', window.location.pathname + window.location.search);
          window.dispatchEvent(new Event('hashchange'));
        }
        return;
      }
      var target = document.getElementById(linkHref.slice(1));
      if (!target || target.hasAttribute('hidden')) {
        return;
      }
      event.preventDefault();
      var navHeight = navbar ? navbar.offsetHeight : 0;
      var top = target.getBoundingClientRect().top + window.scrollY - navHeight - 8;
      window.scrollTo({
        top: Math.max(0, top),
        behavior: prefersReducedMotion() ? 'auto' : 'smooth'
      });
      if (anchor.classList.contains('skip-link') || anchor.closest('.toc')) {
        if (!target.hasAttribute('tabindex')) {
          target.setAttribute('tabindex', '-1');
        }
        target.focus({ preventScroll: true });
      }
      if (window.history && typeof window.history.replaceState === 'function') {
        window.history.replaceState(null, '', linkHref);
        window.dispatchEvent(new Event('hashchange'));
      }
    });

    function clearAllActive() {
      var allLinks = document.querySelectorAll('.navbar-nav .nav-link[href^="#"]');
      for (var i = 0; i < allLinks.length; i += 1) {
        allLinks[i].classList.remove('active');
        allLinks[i].removeAttribute('aria-current');
      }
    }

    function applyActiveSection() {
      if (currentSections.length === 0) {
        return;
      }
      if (window.scrollY < 100 || (heroInView && Object.keys(intersectingIds).length === 0)) {
        clearAllActive();
        return;
      }
      var activeId = null;
      for (var i = 0; i < currentSections.length; i += 1) {
        var entry = currentSections[i];
        if (!entry.section.hasAttribute('hidden') && intersectingIds[entry.id]) {
          activeId = entry.id;
          break;
        }
      }
      if (!activeId && window.scrollY < 160) {
        clearAllActive();
        return;
      }
      if (!activeId) {
        return;
      }
      for (var j = 0; j < currentSections.length; j += 1) {
        var item = currentSections[j];
        if (item.id === activeId) {
          item.link.classList.add('active');
          item.link.setAttribute('aria-current', 'location');
        } else {
          item.link.classList.remove('active');
          item.link.removeAttribute('aria-current');
        }
      }
    }

    function rebuildScrollSpy() {
      if (activeObserver) {
        activeObserver.disconnect();
        activeObserver = null;
      }
      if (heroObserver) {
        heroObserver.disconnect();
        heroObserver = null;
      }
      currentSections = [];
      intersectingIds = Object.create(null);

      var navLinks = document.querySelectorAll('.navbar-nav .nav-link[href^="#"]');
      for (var i = 0; i < navLinks.length; i += 1) {
        var href = navLinks[i].getAttribute('href') || '';
        var targetId = href.slice(1);
        if (!targetId) {
          continue;
        }
        var targetEl = document.getElementById(targetId);
        if (targetEl && !targetEl.hasAttribute('hidden')) {
          currentSections.push({ id: targetId, link: navLinks[i], section: targetEl });
        }
      }

      if (currentSections.length === 0) {
        return;
      }

      clearAllActive();

      if (typeof window.IntersectionObserver !== 'function') {
        return;
      }

      var heroEl = document.getElementById('giris') || document.getElementById('intro');
      if (heroEl) {
        heroObserver = new window.IntersectionObserver(
          function (entries) {
            for (var h = 0; h < entries.length; h += 1) {
              heroInView = entries[h].isIntersecting;
            }
            applyActiveSection();
          },
          { threshold: 0.45 }
        );
        heroObserver.observe(heroEl);
      }

      activeObserver = new window.IntersectionObserver(
        function (entries) {
          for (var e = 0; e < entries.length; e += 1) {
            var entry = entries[e];
            var secId = entry.target.getAttribute('id');
            if (!secId) {
              continue;
            }
            if (entry.isIntersecting) {
              intersectingIds[secId] = true;
            } else {
              delete intersectingIds[secId];
            }
          }
          applyActiveSection();
        },
        {
          rootMargin: '-25% 0px -55% 0px',
          threshold: 0
        }
      );

      for (var k = 0; k < currentSections.length; k += 1) {
        activeObserver.observe(currentSections[k].section);
      }
    }

    rebuildScrollSpy();
    window.addEventListener('scroll', function () {
      if (window.scrollY < 80) {
        clearAllActive();
      }
    }, { passive: true });
    document.addEventListener('projects:updated', rebuildScrollSpy);
  }

  function getPageLang() {
    var htmlLang = (document.documentElement.getAttribute('lang') || '').toLowerCase();
    return htmlLang.indexOf('en') === 0 ? 'en' : 'tr';
  }

  function formatDate(isoDate, lang) {
    var trimmed = String(isoDate || '').trim();
    var targetLang = lang === 'en' ? 'en' : 'tr';
    var months = targetLang === 'en' ? MONTHS_EN : MONTHS_TR;

    var fullMatch = /^(\d{4})-(\d{2})-(\d{2})$/.exec(trimmed);
    if (fullMatch) {
      var year = fullMatch[1];
      var monthIndex = parseInt(fullMatch[2], 10) - 1;
      var day = parseInt(fullMatch[3], 10);
      if (monthIndex < 0 || monthIndex > 11) {
        return trimmed;
      }
      return targetLang === 'en'
        ? months[monthIndex] + ' ' + day + ', ' + year
        : day + ' ' + months[monthIndex] + ' ' + year;
    }

    var monthMatch = /^(\d{4})-(\d{2})$/.exec(trimmed);
    if (monthMatch) {
      var mYear = monthMatch[1];
      var mIndex = parseInt(monthMatch[2], 10) - 1;
      if (mIndex < 0 || mIndex > 11) {
        return trimmed;
      }
      return months[mIndex] + ' ' + mYear;
    }

    return trimmed;
  }

  function initFormattedDates() {
    var pageLang = getPageLang();
    var els = document.querySelectorAll('time[data-format-date][datetime]');
    for (var i = 0; i < els.length; i += 1) {
      var el = els[i];
      var raw = el.getAttribute('datetime') || '';
      if (!raw) {
        continue;
      }
      var formatted = formatDate(raw, pageLang);
      var suffix = el.getAttribute('data-date-suffix') || '';
      el.textContent = formatted + suffix;
    }
  }

  window.PortfolioDates = {
    formatDate: formatDate
  };

  function initEmailLinks() {
    var targets = document.querySelectorAll('[data-email-link]');
    var scheme = ['mail', 'to'].join('') + ':';
    for (var i = 0; i < targets.length; i += 1) {
      var el = targets[i];
      var u = el.getAttribute('data-u') || '';
      var d = el.getAttribute('data-d') || '';
      var t = el.getAttribute('data-t') || '';
      if (!u || !d || !t) {
        continue;
      }
      var addr = u + '@' + d + '.' + t;
      var mode = el.getAttribute('data-email-mode') || 'address';
      if (mode === 'label') {
        el.setAttribute('href', scheme + addr);
      } else if (el.tagName && el.tagName.toLowerCase() === 'a') {
        el.setAttribute('href', scheme + addr);
        el.removeAttribute('target');
        el.removeAttribute('rel');
        el.textContent = addr;
      } else {
        var anchor = document.createElement('a');
        anchor.className = el.className || 'site-footer-link';
        anchor.setAttribute('href', scheme + addr);
        anchor.textContent = addr;
        if (el.parentNode) {
          el.parentNode.replaceChild(anchor, el);
        }
      }
    }
  }

  var THEMES = ['system', 'light', 'dark'];
  var THEME_TEXT = {
    tr: { prefix: 'Tema: ', system: 'Sistem', light: 'Açık', dark: 'Koyu' },
    en: { prefix: 'Theme: ', system: 'System', light: 'Light', dark: 'Dark' }
  };
  var LIGHTBOX_TEXT = { tr: { close: 'Görseli Kapat' }, en: { close: 'Close Image' } };

  function spriteIcon(symbolId, extraClass) {
    var ns = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(ns, 'svg');
    var use = document.createElementNS(ns, 'use');
    svg.setAttribute('class', 'icon' + (extraClass ? ' ' + extraClass : ''));
    svg.setAttribute('aria-hidden', 'true');
    use.setAttribute('href', '/assets/img/icons.svg#' + symbolId);
    svg.appendChild(use);
    return svg;
  }

  function initThemeToggle() {
    var root = document.documentElement;
    var btn = document.querySelector('[data-theme-toggle]');
    if (!btn) { return; }
    var text = THEME_TEXT[getPageLang()] || THEME_TEXT.tr;
    var metas = Array.prototype.slice.call(document.querySelectorAll('meta[name="theme-color"]'));
    var originals = metas.map(function (meta) { return meta.getAttribute('content'); });

    function current() { return root.getAttribute('data-theme-choice') || 'system'; }

    function sync() {
      var choice = current();
      var bg = choice === 'system' ? '' : window.getComputedStyle(document.body).backgroundColor;
      metas.forEach(function (meta, index) { meta.setAttribute('content', bg || originals[index]); });
      btn.setAttribute('aria-label', text.prefix + text[choice]);
    }

    var target = '';
    var transition = null;

    function apply(choice) {
      root.setAttribute('data-theme-choice', choice);
      if (choice === 'system') { root.removeAttribute('data-theme'); } else { root.setAttribute('data-theme', choice); }
      try { window.localStorage.setItem('theme', choice); } catch (error) { /* depolama kapalı */ }
      sync();
    }

    // Yeni görünümü düğmenin merkezinden daire olarak açar.
    function reveal() {
      var rect = btn.getBoundingClientRect();
      var x = rect.left + rect.width / 2;
      var y = rect.top + rect.height / 2;
      var radius = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y));
      var at = ' at ' + x + 'px ' + y + 'px)';
      root.animate(
        { clipPath: ['circle(0px' + at, 'circle(' + radius + 'px' + at] },
        { duration: 320, easing: 'cubic-bezier(.2, .8, .2, 1)', pseudoElement: '::view-transition-new(root)' }
      );
    }

    function finish() {
      root.classList.remove('is-theme-vt');
      transition = null;
      target = '';
    }

    btn.addEventListener('click', function () {
      // target: henüz uygulanmamış olabilecek son seçim (hızlı ardışık tıklama).
      target = THEMES[(THEMES.indexOf(target || current()) + 1) % THEMES.length];
      if (transition) {
        apply(target);
        transition.skipTransition();
        return;
      }
      if (prefersReducedMotion() || typeof document.startViewTransition !== 'function') {
        apply(target);
        target = '';
        return;
      }
      root.classList.add('is-theme-vt');
      transition = document.startViewTransition(function () { apply(target); });
      transition.ready.then(reveal).catch(function () { /* geçiş atlandı */ });
      transition.finished.then(finish, finish);
    });
    sync();
  }

  function initMobileMenu() {
    var btn = document.querySelector('.navbar-toggler');
    var menu = document.getElementById('navbarNav');
    if (!btn || !menu) { return; }
    var navbar = btn.closest('.navbar');
    var desktop = window.matchMedia('(min-width: 992px)');

    function isOpen() { return btn.getAttribute('aria-expanded') === 'true'; }
    function setOpen(open, returnFocus) {
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      menu.setAttribute('data-open', open ? 'true' : 'false');
      if (!open && returnFocus) { btn.focus(); }
    }

    setOpen(false, false);
    btn.addEventListener('click', function () { setOpen(!isOpen(), false); });
    menu.addEventListener('click', function (event) {
      if (event.target.closest('a')) { setOpen(false, false); }
    });
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && isOpen()) { setOpen(false, true); }
    });
    document.addEventListener('click', function (event) {
      if (isOpen() && !navbar.contains(event.target)) { setOpen(false, false); }
    });
    navbar.addEventListener('focusout', function (event) {
      if (isOpen() && event.relatedTarget && !navbar.contains(event.relatedTarget)) { setOpen(false, false); }
    });
    desktop.addEventListener('change', function () { setOpen(false, false); });
  }

  function initLightbox() {
    var links = document.querySelectorAll('a.project-media-link');
    if (!links.length || typeof window.HTMLDialogElement !== 'function') { return; }
    var dialog = document.createElement('dialog');
    var close = document.createElement('button');
    var img = document.createElement('img');
    dialog.className = 'lightbox';
    close.type = 'button';
    close.className = 'icon-button lightbox__close';
    close.setAttribute('aria-label', (LIGHTBOX_TEXT[getPageLang()] || LIGHTBOX_TEXT.tr).close);
    close.appendChild(spriteIcon('bi-x-lg'));
    img.className = 'lightbox__image';
    img.alt = '';
    dialog.appendChild(close);
    dialog.appendChild(img);
    document.body.appendChild(dialog);
    close.addEventListener('click', function () { dialog.close(); });
    dialog.addEventListener('click', function (event) { if (event.target === dialog) { dialog.close(); } });
    Array.prototype.forEach.call(links, function (link) {
      link.addEventListener('click', function (event) {
        if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) { return; }
        var source = link.querySelector('img');
        if (!source) { return; }
        event.preventDefault();
        // Kapanışta silinmez (solarken görünür kalır); eski görsel burada temizlenir.
        img.removeAttribute('src');
        img.src = link.href;
        img.alt = source.alt;
        dialog.setAttribute('aria-label', source.alt);
        dialog.showModal();
      });
    });
  }

  function initCodeCopy() {
    var lang = getPageLang() === 'en' ? 'en' : 'tr';
    var text = { tr: { copy: 'Kodu Kopyala', done: 'Kopyalandı' }, en: { copy: 'Copy Code', done: 'Copied' } }[lang];
    var blocks = document.querySelectorAll('.post-detail-shell pre > code');
    if (!blocks.length || !navigator.clipboard) { return; }
    var status = document.createElement('p');
    status.className = 'visually-hidden';
    status.setAttribute('aria-live', 'polite');
    document.body.appendChild(status);
    Array.prototype.forEach.call(blocks, function (code) {
      var pre = code.parentNode;
      var frame = document.createElement('div');
      var btn = document.createElement('button');
      frame.className = 'code-frame';
      pre.parentNode.insertBefore(frame, pre);
      frame.appendChild(pre);
      btn.type = 'button';
      btn.className = 'icon-button code-frame__copy';
      btn.setAttribute('aria-label', text.copy);
      btn.appendChild(spriteIcon('bi-copy'));
      frame.appendChild(btn);
      var timer = 0;
      btn.addEventListener('click', function () {
        navigator.clipboard.writeText(code.textContent).then(function () {
          window.clearTimeout(timer);
          btn.classList.remove('is-copied');
          void btn.offsetWidth; // animasyonu her kopyalamada baştan başlatır
          btn.classList.add('is-copied');
          btn.replaceChildren(spriteIcon('bi-check2'));
          status.textContent = text.done;
          timer = window.setTimeout(function () {
            btn.classList.remove('is-copied');
            btn.replaceChildren(spriteIcon('bi-copy'));
            status.textContent = '';
          }, 2000);
        }).catch(function () { status.textContent = ''; });
      });
    });
  }

  var LOGO_URL = '/assets/img/logo.svg';
  var LOGO_CACHE_KEY = 'hcLogoSvg:v2';
  var LOGO_FALLBACK_EASE = 'cubic-bezier(.2, .8, .2, 1)';
  var LOGO_MERGE_MS = 800;
  var LOGO_MERGE_DELAY = 150;
  var LOGO_SHIFT = 32;
  var logoCount = 0;

  function readLogoCache() {
    var stored = '';
    try { stored = window.sessionStorage.getItem(LOGO_CACHE_KEY) || ''; } catch (error) { return ''; }
    // Eski veya bozuk kayıt (H/C grupları yok) kullanılmaz.
    return stored.indexOf('hc-logo__h') !== -1 && stored.indexOf('hc-logo__c') !== -1 ? stored : '';
  }

  function writeLogoCache(markup) {
    try { window.sessionStorage.setItem(LOGO_CACHE_KEY, markup); } catch (error) { /* depolama kapalı */ }
  }

  // Yalnızca ilk girişte ve yenilemede oynar; iç gezinmede sayfa geçişi zaten sürer.
  function shouldPlayLogoIntro() {
    var entries = window.performance && window.performance.getEntriesByType ? window.performance.getEntriesByType('navigation') : [];
    var type = entries && entries[0] && entries[0].type ? entries[0].type : 'navigate';
    var internal = Boolean(document.referrer) && document.referrer.indexOf(window.location.origin) === 0;
    return type === 'reload' || (type === 'navigate' && !internal);
  }

  function buildLogo(markup) {
    var doc = new window.DOMParser().parseFromString(markup, 'image/svg+xml');
    var source = doc.documentElement;
    if (!source || source.nodeName.toLowerCase() !== 'svg' || doc.getElementsByTagName('parsererror').length) { return null; }
    var svg = document.importNode(source, true);
    var mask = svg.querySelector('mask');
    var masked = svg.querySelectorAll('[mask]');
    var paths = svg.querySelectorAll('path');
    var i;
    logoCount += 1;
    if (mask) {
      // Aynı sayfada birden çok logo olabilir; maske kimliği benzersiz olmalı.
      mask.setAttribute('id', 'hc-cut-' + logoCount);
      for (i = 0; i < masked.length; i += 1) { masked[i].setAttribute('mask', 'url(#hc-cut-' + logoCount + ')'); }
    }
    for (i = 0; i < paths.length; i += 1) {
      // Maskenin içindeki kesim yoluna dokunulmaz; görünür yollar temayı izler.
      if (!paths[i].closest('mask')) { paths[i].setAttribute('stroke', 'currentColor'); }
    }
    svg.removeAttribute('role');
    svg.removeAttribute('aria-label');
    svg.setAttribute('class', 'hc-logo');
    svg.setAttribute('width', '34');
    svg.setAttribute('height', '34');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('focusable', 'false');
    return svg;
  }

  function animateLogoPart(part, from) {
    var runs = [];
    var ease = window.getComputedStyle(document.documentElement).getPropertyValue('--ease-snap').trim() || LOGO_FALLBACK_EASE;
    var frames = [{ transform: 'translateX(' + from + 'px)' }, { transform: 'none' }];
    var timing = { duration: LOGO_MERGE_MS, delay: LOGO_MERGE_DELAY, fill: 'backwards', easing: ease };
    try {
      runs.push(part.animate(frames, timing));
    } catch (error) {
      timing.easing = LOGO_FALLBACK_EASE;
      runs.push(part.animate(frames, timing));
    }
    runs.push(part.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 300, delay: LOGO_MERGE_DELAY, fill: 'backwards', easing: 'ease-out' }));
    return runs;
  }

  // H soldan, C sağdan gelir; maske sabit kaldığı için çentik bozulmaz.
  function playLogoMerge(svg) {
    var h = svg.querySelector('.hc-logo__h');
    var c = svg.querySelector('.hc-logo__c');
    if (prefersReducedMotion() || !h || !c || typeof h.animate !== 'function') { return; }
    if (svg.hcRuns) { svg.hcRuns.forEach(function (run) { run.cancel(); }); }
    svg.hcRuns = animateLogoPart(h, -LOGO_SHIFT).concat(animateLogoPart(c, LOGO_SHIFT));
  }

  // Ana sayfa: hero ekrandayken başlıkta yalnızca HÇ logosu durur; hero tamamen geçilince isim açılır.
  function initBrandReveal() {
    var navbar = document.querySelector('.navbar[data-brand-reveal]');
    if (!navbar) { return; }
    var hero = document.getElementById(navbar.getAttribute('data-brand-reveal'));
    function setShown(shown) { navbar.classList.toggle('is-brand-shown', shown); }
    if (!hero) { setShown(true); return; }
    var navHeight = Math.round(navbar.getBoundingClientRect().height);
    if (typeof window.IntersectionObserver === 'function') {
      new window.IntersectionObserver(function (entries) {
        var entry = entries[entries.length - 1];
        setShown(!entry.isIntersecting && entry.boundingClientRect.top < 0);
      }, { rootMargin: '-' + navHeight + 'px 0px 0px 0px', threshold: 0 }).observe(hero);
      return;
    }
    function update() { setShown(hero.getBoundingClientRect().bottom <= navHeight); }
    update();
    window.addEventListener('scroll', update, { passive: true });
  }

  function initLogoAssembly() {
    var targets = Array.prototype.slice.call(document.querySelectorAll('.navbar .navbar-brand, [data-hc-logo-demo]'));
    var intro = shouldPlayLogoIntro();
    var cached = readLogoCache();
    var replay = document.querySelector('[data-logo-replay]');
    var demoSvg = null;
    var pending = intro && !prefersReducedMotion();
    if (!targets.length) { return; }

    function releasePending() {
      targets.forEach(function (target) { target.classList.remove('is-logo-pending'); });
    }

    function upgrade(markup) {
      targets.forEach(function (target) {
        var imgs = target.querySelectorAll('img');
        var svg = imgs.length ? buildLogo(markup) : null;
        var isBrand = target.classList.contains('navbar-brand');
        if (!svg) { target.classList.remove('is-logo-pending'); return; }
        target.insertBefore(svg, imgs[0]);
        Array.prototype.forEach.call(imgs, function (img) { img.remove(); });
        if (!isBrand) { demoSvg = svg; return; }
        if (intro) { playLogoMerge(svg); }
        target.addEventListener('click', function () {
          if (target.getAttribute('href') === '#top' && window.scrollY < 24) { playLogoMerge(svg); }
        });
      });
    }

    if (replay) {
      replay.addEventListener('click', function () { if (demoSvg) { playLogoMerge(demoSvg); } });
    }
    if (cached) { upgrade(cached); return; }
    if (typeof window.fetch !== 'function') { return; }
    if (pending) {
      targets.forEach(function (target) { if (target.classList.contains('navbar-brand')) { target.classList.add('is-logo-pending'); } });
      window.setTimeout(releasePending, 2000);
    }
    window.fetch(LOGO_URL, { cache: 'no-cache' }).then(function (response) {
      if (!response.ok) { throw new Error('logo'); }
      return response.text();
    }).then(function (markup) {
      if (markup.indexOf('hc-logo__h') !== -1) { writeLogoCache(markup); }
      upgrade(markup);
    }).catch(function () { releasePending(); /* <img> yedeği kalır */ });
  }

  // Hero yörüngesi: üzerine gelince dönüş akıcı hızlanır. CSS süresi değiştirilmez (ikonlar sıçrar);
  // bunun yerine Web Animations updatePlaybackRate ile hız aşamalı değişir, konum kesintisiz kalır.
  var ORBIT_FAST_RATE = 2.5;
  var ORBIT_UP_MS = 350;
  var ORBIT_DOWN_MS = 450;

  function initHeroOrbit() {
    var orbit = document.querySelector('.hero-orbit');
    if (!orbit || typeof orbit.getAnimations !== 'function' || !window.matchMedia) { return; }
    var finePointer = window.matchMedia('(hover: hover) and (pointer: fine)');
    var rate = 1;
    var frame = 0;
    var animations = [];

    function collect() {
      animations = [];
      Array.prototype.forEach.call(orbit.querySelectorAll('[data-orbit-motion]'), function (node) {
        node.getAnimations().forEach(function (animation) { animations.push(animation); });
      });
    }

    function applyRate(value) {
      animations.forEach(function (animation) {
        if (typeof animation.updatePlaybackRate === 'function') { animation.updatePlaybackRate(value); }
        else { animation.playbackRate = value; }
      });
    }

    function rampTo(target, duration) {
      window.cancelAnimationFrame(frame);
      var from = rate;
      var start = null;
      function step(now) {
        if (start === null) { start = now; }
        var progress = Math.min(1, (now - start) / duration);
        var eased = 1 - Math.pow(1 - progress, 3);
        rate = from + (target - from) * eased;
        applyRate(rate);
        if (progress < 1) { frame = window.requestAnimationFrame(step); }
      }
      frame = window.requestAnimationFrame(step);
    }

    orbit.addEventListener('pointerenter', function (event) {
      if (event.pointerType === 'touch' || !finePointer.matches || prefersReducedMotion()) { return; }
      collect();
      if (!animations.length) { return; }
      orbit.setAttribute('data-orbit-speed', 'fast');
      rampTo(ORBIT_FAST_RATE, ORBIT_UP_MS);
    });
    orbit.addEventListener('pointerleave', function () {
      if (rate === 1 && !orbit.hasAttribute('data-orbit-speed')) { return; }
      orbit.removeAttribute('data-orbit-speed');
      if (!animations.length) { collect(); }
      rampTo(1, ORBIT_DOWN_MS);
    });
  }

  function initTocSpy() {
    var links = Array.prototype.slice.call(document.querySelectorAll('.toc a[href^="#"]'));
    if (!links.length || typeof window.IntersectionObserver !== 'function') { return; }
    // Metin, CSS'in iki satıra kısaltabilmesi için sarılır; tam başlık ipucunda kalır.
    links.forEach(function (link) {
      var label = document.createElement('span');
      while (link.firstChild) { label.appendChild(link.firstChild); }
      link.appendChild(label);
      link.title = label.textContent.trim();
    });
    var sections = links.map(function (link) { return document.getElementById(link.getAttribute('href').slice(1)); });
    var visible = sections.map(function () { return false; });
    var observer = new window.IntersectionObserver(function (entries) {
      entries.forEach(function (entry) { visible[sections.indexOf(entry.target)] = entry.isIntersecting; });
      var active = visible.lastIndexOf(true);
      if (active < 0) { return; }
      links.forEach(function (link, index) {
        if (index === active) { link.setAttribute('aria-current', 'true'); } else { link.removeAttribute('aria-current'); }
      });
      var list = links[active].closest('.toc');
      if (list && list.scrollHeight > list.clientHeight) {
        var offset = links[active].getBoundingClientRect().top - list.getBoundingClientRect().top;
        list.scrollTop += offset - (list.clientHeight - links[active].offsetHeight) / 2;
      }
    }, { rootMargin: '0px 0px -50% 0px', threshold: 0 });
    sections.forEach(function (section) { if (section) { observer.observe(section); } });
  }

  function init() {
    initLanguageSwitcher();
    initStickyNavbar();
    initBrandReveal();
    initLogoAssembly();
    initThemeToggle();
    initMobileMenu();
    initLightbox();
    initCodeCopy();
    initHeroOrbit();
    initTocSpy();
    initSmoothScrollAndScrollSpy();
    initFormattedDates();
    initEmailLinks();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
}());
