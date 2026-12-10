(function () {
  'use strict';

  var STORAGE_KEY = 'preferredLang';
  var SUPPORTED_LANGS = ['tr', 'en'];
  var HOME_SECTION_ANCHORS = [
    ['giris', 'intro'],
    ['hakkimda', 'about'],
    ['projeler', 'projects'],
    ['deneyim', 'experience'],
    ['yazilar', 'posts'],
    ['yetenekler', 'skills']
  ];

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

  function initMobileMenuClose() {
    var collapseEl = document.getElementById('navbarNav');
    if (!collapseEl) {
      return;
    }

    collapseEl.addEventListener('click', function (event) {
      var target = event.target;
      if (!target || !target.closest || !target.closest('.nav-link')) {
        return;
      }
      if (!collapseEl.classList.contains('show')) {
        return;
      }
      if (window.bootstrap && window.bootstrap.Collapse) {
        var instance = window.bootstrap.Collapse.getOrCreateInstance(collapseEl);
        instance.hide();
      } else {
        collapseEl.classList.remove('show');
      }
    });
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

  function initTimelineProgress() {
    var timeline = document.getElementById('vertical-scrollable-timeline');
    if (!timeline) {
      return;
    }

    var items = timeline.querySelectorAll(':scope > li');
    var progressInner = timeline.querySelector('.list-progress .inner');

    function updateTimeline() {
      var viewTop = window.scrollY;
      var viewBottom = viewTop + window.innerHeight;
      var midOffset = window.innerHeight * 0.5;

      for (var i = 0; i < items.length; i += 1) {
        var item = items[i];
        var rect = item.getBoundingClientRect();
        var itemTop = rect.top + viewTop;
        var itemMid = itemTop + midOffset;

        if (itemMid <= viewBottom && itemTop >= viewTop - rect.height * 0.5) {
          item.classList.add('active');
        } else if (!(itemMid <= viewBottom)) {
          item.classList.remove('active');
        }
      }

      if (progressInner) {
        var containerRect = timeline.getBoundingClientRect();
        var innerHeight = Math.max(0, containerRect.bottom - midOffset);
        progressInner.style.height = innerHeight + 'px';
      }
    }

    updateTimeline();
    window.addEventListener('scroll', updateTimeline, { passive: true });
  }

  function initEmailLinks() {
    var targets = document.querySelectorAll('[data-email-link]');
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
        el.setAttribute('href', 'mailto:' + addr);
      } else {
        var anchor = document.createElement('a');
        anchor.className = el.className || 'site-footer-link';
        anchor.setAttribute('href', 'mailto:' + addr);
        anchor.textContent = addr;
        if (el.parentNode) {
          el.parentNode.replaceChild(anchor, el);
        }
      }
    }
  }

  function init() {
    initLanguageSwitcher();
    initStickyNavbar();
    initMobileMenuClose();
    initSmoothScrollAndScrollSpy();
    initTimelineProgress();
    initEmailLinks();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
}());
