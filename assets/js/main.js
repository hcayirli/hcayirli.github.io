(function () {
  'use strict';

  var STORAGE_KEY = 'preferredLang';
  var SUPPORTED_LANGS = ['tr', 'en'];
  var HOME_SECTION_ANCHORS = [
    ['giris', 'intro'],
    ['hakkimda', 'about'],
    ['yetenekler', 'skills'],
    ['deneyim', 'experience'],
    ['projeler', 'projects'],
    ['yazilar', 'posts'],
    ['egitim', 'education'],
    ['iletisim', 'contact']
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

    var navLinks = collapseEl.querySelectorAll('.nav-link');
    for (var i = 0; i < navLinks.length; i += 1) {
      navLinks[i].addEventListener('click', function () {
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
  }

  function initSmoothScrollAndScrollSpy() {
    var navbar = document.querySelector('.navbar');
    var navLinks = document.querySelectorAll('.navbar-nav .nav-link[href^="#"]');
    var sections = [];

    for (var i = 0; i < navLinks.length; i += 1) {
      var href = navLinks[i].getAttribute('href') || '';
      var targetId = href.slice(1);
      if (!targetId) {
        continue;
      }
      var targetEl = document.getElementById(targetId);
      if (targetEl) {
        sections.push({ id: targetId, link: navLinks[i], section: targetEl });
      }
    }

    var allHashLinks = document.querySelectorAll('a[href^="#"]');
    for (var j = 0; j < allHashLinks.length; j += 1) {
      allHashLinks[j].addEventListener('click', function (event) {
        var linkHref = event.currentTarget.getAttribute('href') || '';
        if (linkHref === '#' || linkHref.length < 2) {
          return;
        }
        var target = document.getElementById(linkHref.slice(1));
        if (!target) {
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
    }

    if (sections.length === 0) {
      return;
    }

    function updateActiveSection() {
      var navHeight = navbar ? navbar.offsetHeight : 72;
      var scrollPos = window.scrollY + navHeight + 36;
      var activeIndex = 0;

      for (var k = 0; k < sections.length; k += 1) {
        if (scrollPos >= sections[k].section.offsetTop) {
          activeIndex = k;
        }
      }

      for (var m = 0; m < sections.length; m += 1) {
        if (m === activeIndex) {
          sections[m].link.classList.add('active');
        } else {
          sections[m].link.classList.remove('active');
        }
      }
    }

    updateActiveSection();
    window.addEventListener('scroll', updateActiveSection, { passive: true });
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

  function initAccessibleTabs() {
    var tabLists = document.querySelectorAll('[role="tablist"]');
    for (var i = 0; i < tabLists.length; i += 1) {
      (function (tabList) {
        var tabs = Array.prototype.slice.call(tabList.querySelectorAll('[role="tab"]'));
        if (tabs.length === 0) {
          return;
        }
        tabList.addEventListener('keydown', function (event) {
          var currentIndex = tabs.indexOf(document.activeElement);
          if (currentIndex === -1) {
            return;
          }
          var nextIndex = null;
          if (event.key === 'ArrowRight') {
            nextIndex = (currentIndex + 1) % tabs.length;
          } else if (event.key === 'ArrowLeft') {
            nextIndex = (currentIndex - 1 + tabs.length) % tabs.length;
          } else if (event.key === 'Home') {
            nextIndex = 0;
          } else if (event.key === 'End') {
            nextIndex = tabs.length - 1;
          }
          if (nextIndex === null) {
            return;
          }
          event.preventDefault();
          var targetTab = tabs[nextIndex];
          targetTab.focus();
          if (window.bootstrap && window.bootstrap.Tab) {
            window.bootstrap.Tab.getOrCreateInstance(targetTab).show();
          } else {
            targetTab.click();
          }
        });
      }(tabLists[i]));
    }
  }

  function init() {
    initLanguageSwitcher();
    initStickyNavbar();
    initMobileMenuClose();
    initSmoothScrollAndScrollSpy();
    initTimelineProgress();
    initAccessibleTabs();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
}());
