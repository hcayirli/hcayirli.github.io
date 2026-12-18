(function () {
  'use strict';

  var HAS_TURKISH_CHARS_RE = /[çğıİöşüÇĞÖŞÜ]/;
  var SVG_NS = 'http://www.w3.org/2000/svg';
  var cachedProjectsPromise = null;
  var cachedSkillIconsPromise = null;

  var UI_TEXT = {
    tr: {
      allTags: 'Tümü',
      aiGroupTitle: 'Yapay zeka projeleri',
      sideGroupTitle: 'Yan projeler',
      tagParam: 'etiket',
      altTagParams: ['tag', 'teknoloji'],
      projectsBase: '/tr/projeler/',
      homeBase: '/tr/',
      navLabel: 'Projeler',
      allProjectsLabel: 'Tüm Projeler',
      tagsLabel: 'Teknolojiler',
      linksLabel: 'Proje bağlantıları',
      detail: 'Detay',
      detailSrSuffix: ' projesinin ayrıntıları',
      typeLabels: {
        personal: 'Kişisel proje',
        client: 'Müşteri projesi',
        work: 'İş projesi (isimsiz)'
      },
      github: 'GitHub',
      demo: 'Demo',
      blog: 'Yazı',
      emptyFeatured: 'Henüz öne çıkan proje yok.',
      emptyAll: 'Henüz yayımlanmış proje yok.',
      emptyFiltered: 'Bu etikete uygun proje bulunamadı.',
      clearFilters: 'Filtreyi Temizle',
      statusCount: function (shown, total) {
        if (shown === 0) {
          return 'Sonuç bulunamadı.';
        }
        if (shown === total) {
          return total + ' proje';
        }
        return shown + ' / ' + total + ' proje gösteriliyor';
      }
    },
    en: {
      allTags: 'All',
      aiGroupTitle: 'AI projects',
      sideGroupTitle: 'Side projects',
      tagParam: 'tag',
      altTagParams: ['etiket', 'tech'],
      projectsBase: '/en/projects/',
      homeBase: '/en/',
      navLabel: 'Projects',
      allProjectsLabel: 'All Projects',
      tagsLabel: 'Technologies',
      linksLabel: 'Project links',
      detail: 'Details',
      detailSrSuffix: ' project details',
      typeLabels: {
        personal: 'Personal project',
        client: 'Client project',
        work: 'Work case study'
      },
      github: 'GitHub',
      demo: 'Demo',
      blog: 'Post',
      emptyFeatured: 'No featured projects yet.',
      emptyAll: 'No published projects yet.',
      emptyFiltered: 'No projects match this tag.',
      clearFilters: 'Clear Filter',
      statusCount: function (shown, total) {
        if (shown === 0) {
          return 'No results found.';
        }
        if (shown === total) {
          return total + (total === 1 ? ' project' : ' projects');
        }
        return 'Showing ' + shown + ' of ' + total + ' projects';
      }
    }
  };

  function getPageLang() {
    var htmlLang = (document.documentElement.getAttribute('lang') || '').toLowerCase();
    return htmlLang.indexOf('en') === 0 ? 'en' : 'tr';
  }

  function isHomePath(path) {
    return path === '/tr/' || path === '/en/' || path === '/tr/index.html' || path === '/en/index.html';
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

  function normalizeTurkish(text) {
    return String(text || '')
      .replace(/\u0130/g, 'i')
      .replace(/I/g, '\u0131')
      .toLocaleLowerCase('tr-TR')
      .replace(/\u0307/g, '')
      .normalize('NFC');
  }

  function normalizeDefault(text) {
    return String(text || '')
      .replace(/\u0130/g, 'i')
      .toLocaleLowerCase('en-US')
      .replace(/\u0307/g, '')
      .normalize('NFC');
  }

  function tagsEqual(a, b) {
    var strA = String(a || '').trim();
    var strB = String(b || '').trim();
    if (!strA || !strB) {
      return strA === strB;
    }
    if (normalizeTurkish(strA) === normalizeTurkish(strB)) {
      return true;
    }
    if (!HAS_TURKISH_CHARS_RE.test(strA) && !HAS_TURKISH_CHARS_RE.test(strB)) {
      return normalizeDefault(strA) === normalizeDefault(strB);
    }
    return false;
  }

  function tagToUrlValue(tag) {
    var trimmed = String(tag || '').trim();
    if (!HAS_TURKISH_CHARS_RE.test(trimmed)) {
      return trimmed.toLowerCase();
    }
    return normalizeTurkish(trimmed);
  }

  function normalizeTags(rawTags, lang) {
    var result = [];
    if (!Array.isArray(rawTags)) {
      return result;
    }
    for (var i = 0; i < rawTags.length; i += 1) {
      var label = resolveText(rawTags[i], lang) || (typeof rawTags[i] === 'string' ? rawTags[i] : '');
      label = String(label || '').trim();
      if (label) {
        result.push(label);
      }
    }
    return result;
  }

  function normalizeImage(rawImage, lang, fallbackAlt) {
    if (!rawImage) {
      return null;
    }
    if (typeof rawImage === 'string') {
      var trimmed = rawImage.trim();
      return trimmed ? { src: trimmed, alt: fallbackAlt || '', width: 0, height: 0 } : null;
    }
    if (typeof rawImage === 'object' && !Array.isArray(rawImage)) {
      var src = typeof rawImage.src === 'object' && rawImage.src !== null
        ? resolveText(rawImage.src, lang)
        : String(rawImage.src || '').trim();
      src = String(src || '').trim();
      if (!src) {
        return null;
      }
      var alt = resolveText(rawImage.alt, lang) || fallbackAlt || '';
      return {
        src: src,
        alt: String(alt).trim(),
        width: parseInt(rawImage.width, 10) || 0,
        height: parseInt(rawImage.height, 10) || 0
      };
    }
    return null;
  }

  function resolveLinkValue(value, lang) {
    return String(resolveText(value, lang) || '').trim();
  }

  function isPublishedStatus(status) {
    var s = String(status || '').trim().toLowerCase();
    return s === 'yay\u0131nda' || s === 'published';
  }

  function prepareProjects(items, lang, strings) {
    if (!Array.isArray(items)) {
      return [];
    }

    var prepared = [];
    for (var i = 0; i < items.length; i += 1) {
      var item = items[i];
      if (!item || typeof item !== 'object' || Array.isArray(item)) {
        continue;
      }
      if (!isPublishedStatus(item.status)) {
        continue;
      }

      var slug = String(item.slug || '').trim();
      var category = String(item.category || '').trim().toLowerCase();
      var title = String(resolveText(item.title || item.name, lang) || '').trim();
      var resultSummary = String(resolveText(item.resultSummary || item.summary, lang) || '').trim();
      var sector = String(resolveText(item.sector, lang) || '').trim();
      var type = String(item.type || 'project').trim();
      var role = String(resolveText(item.role, lang) || '').trim();
      var rawTech = Array.isArray(item.technologies)
        ? item.technologies
        : (Array.isArray(item.tags) ? item.tags : []);
      var technologies = normalizeTags(rawTech, lang);
      var rawLinks = item.links && typeof item.links === 'object' && !Array.isArray(item.links) ? item.links : {};

      var detailHref = resolveLinkValue(item.detailUrl || rawLinks.detail, lang);
      if (!detailHref && item.hasDetail === true && slug) {
        detailHref = strings.projectsBase + slug + '/';
      }
      var githubHref = resolveLinkValue(item.github || rawLinks.github, lang);
      var demoHref = resolveLinkValue(item.demo || rawLinks.demo, lang);
      var blogHref = resolveLinkValue(item.blog || rawLinks.blog, lang);

      prepared.push({
        slug: slug,
        category: category,
        type: type,
        sector: sector,
        title: title,
        resultSummary: resultSummary,
        technologies: technologies,
        role: role,
        image: normalizeImage(item.image, lang, title),
        links: {
          detail: detailHref,
          github: githubHref,
          demo: demoHref,
          blog: blogHref
        },
        featured: item.featured === true,
        featuredOrder: typeof item.featuredOrder === 'number' ? item.featuredOrder : i + 1,
        originalIndex: i
      });
    }

    return prepared;
  }

  function isExternalUrl(href) {
    return /^https?:\/\//i.test(String(href || '').trim());
  }

  function getLinkIconId(kind) {
    if (kind === 'github') {
      return 'bi-github';
    }
    if (kind === 'demo') {
      return 'bi-box-arrow-up-right';
    }
    if (kind === 'blog') {
      return 'bi-journal-text';
    }
    return 'bi-arrow-right';
  }

  function createSvgIcon(symbolId, extraClass) {
    var svg = document.createElementNS(SVG_NS, 'svg');
    svg.setAttribute('class', extraClass ? 'icon ' + extraClass : 'icon');
    svg.setAttribute('aria-hidden', 'true');
    var use = document.createElementNS(SVG_NS, 'use');
    use.setAttribute('href', '/assets/img/icons.svg#' + symbolId);
    svg.appendChild(use);
    return svg;
  }

  function createSkillIconElement(label, iconMap) {
    if (!iconMap || typeof iconMap !== 'object') {
      return null;
    }
    var entry = iconMap[label];
    if (!entry || typeof entry !== 'object') {
      return null;
    }
    if (entry.type === 'svg' && entry.slug) {
      var span = document.createElement('span');
      span.className = 'tag__icon tag__icon--svg';
      span.setAttribute('data-skill-icon', String(entry.slug));
      span.setAttribute('aria-hidden', 'true');
      return span;
    }
    if (entry.type === 'bi' && entry.icon) {
      return createSvgIcon(String(entry.icon), 'tag__icon');
    }
    return null;
  }

  function resolveTypeLabel(rawType, strings) {
    var key = String(rawType || '').trim().toLowerCase();
    if (key === 'personal' || key === 'project') {
      return strings.typeLabels.personal;
    }
    if (key === 'client') {
      return strings.typeLabels.client;
    }
    if (key === 'work' || key === 'case-study') {
      return strings.typeLabels.work;
    }
    return '';
  }

  function createProjectLink(href, label, kind, srSuffix) {
    var a = document.createElement('a');
    a.href = href;
    if (kind === 'detail') {
      a.className = 'project-card__detail-link';
    }
    if (isExternalUrl(href)) {
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
    }
    a.appendChild(createSvgIcon(getLinkIconId(kind)));

    var text = document.createElement('span');
    text.textContent = label;
    a.appendChild(text);

    if (srSuffix) {
      var sr = document.createElement('span');
      sr.className = 'sr-only';
      sr.textContent = srSuffix;
      a.appendChild(sr);
    }
    return a;
  }

  function createProjectCard(project, options) {
    var strings = options.strings;
    var skillIcons = options.skillIcons || {};
    var detailHref = project.links && project.links.detail ? project.links.detail : '';
    var card = document.createElement('article');
    card.className = options.lead ? 'project-card project-card--lead' : 'project-card';

    if (project.image && project.image.src) {
      var media = document.createElement('div');
      media.className = 'project-card__media';
      media.setAttribute('data-project-cover', project.slug);
      var img = document.createElement('img');
      img.className = 'project-card__cover';
      img.src = project.image.src;
      img.alt = project.image.alt || project.title || '';
      if (project.image.width > 0) {
        img.width = project.image.width;
      }
      if (project.image.height > 0) {
        img.height = project.image.height;
      }
      img.loading = 'lazy';
      img.decoding = 'async';
      img.addEventListener('error', function () {
        if (media.parentNode) {
          media.parentNode.removeChild(media);
        }
      });
      media.appendChild(img);
      card.appendChild(media);
    }

    var body = document.createElement('div');
    body.className = 'project-card__body';
    card.appendChild(body);

    var typeLabel = resolveTypeLabel(project.type, strings);
    if (typeLabel) {
      var badge = document.createElement('span');
      badge.className = 'badge-theme project-card__badge';
      badge.textContent = typeLabel;
      body.appendChild(badge);
    }

    var title = document.createElement(options.headingTag || 'h3');
    title.className = 'project-card__title';
    if (project.slug === 'budgify') {
      title.setAttribute('translate', 'no');
    }
    if (detailHref) {
      var titleLink = document.createElement('a');
      titleLink.className = 'card-title-link project-card__stretched-link';
      titleLink.href = detailHref;
      titleLink.textContent = project.title;
      title.appendChild(titleLink);
    } else {
      title.textContent = project.title;
    }
    body.appendChild(title);

    if (project.resultSummary) {
      var summary = document.createElement('p');
      summary.className = 'project-card__summary';
      summary.textContent = project.resultSummary;
      body.appendChild(summary);
    }

    var cardTechs = project.technologies.slice(0, 5);
    var hasTags = cardTechs.length > 0;
    var links = project.links;
    var hasLinks = Boolean(links.detail || links.github || links.demo || links.blog);

    if (hasTags || hasLinks) {
      var footer = document.createElement('div');
      footer.className = 'project-card__footer';

      if (hasTags) {
        var tagList = document.createElement('ul');
        tagList.className = 'tag-list';
        tagList.setAttribute('translate', 'no');
        tagList.setAttribute('aria-label', strings.tagsLabel);

        for (var t = 0; t < cardTechs.length; t += 1) {
          var tagLabel = cardTechs[t];
          var tagItem = document.createElement('li');
          var tagIcon = createSkillIconElement(tagLabel, skillIcons);

          if (options.interactiveTags) {
            var isSelected = Boolean(options.activeTag) && tagsEqual(tagLabel, options.activeTag);
            var btn = document.createElement('button');
            btn.type = 'button';
            btn.className = isSelected ? 'tag tag--active' : 'tag';
            if (tagIcon) {
              btn.appendChild(tagIcon);
            }
            btn.appendChild(document.createTextNode(tagLabel));
            btn.setAttribute('data-tag', tagLabel);
            btn.setAttribute('aria-pressed', isSelected ? 'true' : 'false');
            btn.addEventListener('click', (function (chosenTag) {
              return function () {
                options.onTagClick(chosenTag, 'card');
              };
            }(tagLabel)));
            tagItem.appendChild(btn);
          } else {
            var tagLink = document.createElement('a');
            tagLink.className = 'tag';
            if (tagIcon) {
              tagLink.appendChild(tagIcon);
            }
            tagLink.appendChild(document.createTextNode(tagLabel));
            tagLink.href = strings.projectsBase + '?' + strings.tagParam + '=' + encodeURIComponent(tagToUrlValue(tagLabel));
            tagItem.appendChild(tagLink);
          }

          tagList.appendChild(tagItem);
        }

        footer.appendChild(tagList);
      }

      if (hasLinks) {
        var linksWrap = document.createElement('div');
        linksWrap.className = 'card-links';
        linksWrap.setAttribute('aria-label', strings.linksLabel);

        if (links.detail) {
          linksWrap.appendChild(createProjectLink(links.detail, strings.detail, 'detail', ' \u2014 ' + project.title + strings.detailSrSuffix));
        }
        if (links.github) {
          linksWrap.appendChild(createProjectLink(links.github, strings.github, 'github'));
        }
        if (links.demo) {
          linksWrap.appendChild(createProjectLink(links.demo, strings.demo, 'demo'));
        }
        if (links.blog) {
          linksWrap.appendChild(createProjectLink(links.blog, strings.blog, 'blog'));
        }

        footer.appendChild(linksWrap);
      }

      body.appendChild(footer);
    }

    return card;
  }

  function renderSimpleEmptyState(container, message) {
    clearElement(container);
    var p = document.createElement('p');
    p.className = 'empty-state';
    p.textContent = message;
    container.appendChild(p);
  }

  function fetchProjectsData() {
    if (cachedProjectsPromise) {
      return cachedProjectsPromise;
    }
    if (typeof window.fetch !== 'function') {
      cachedProjectsPromise = Promise.resolve([]);
      return cachedProjectsPromise;
    }
    cachedProjectsPromise = window.fetch('/data/projects.json', { cache: 'no-cache' })
      .then(function (response) {
        if (!response.ok) {
          throw new Error('HTTP ' + response.status);
        }
        return response.json();
      })
      .then(function (data) {
        return Array.isArray(data) ? data : [];
      })
      .catch(function () {
        return [];
      });
    return cachedProjectsPromise;
  }

  function fetchSkillIconsData() {
    if (cachedSkillIconsPromise) {
      return cachedSkillIconsPromise;
    }
    if (typeof window.fetch !== 'function') {
      cachedSkillIconsPromise = Promise.resolve({});
      return cachedSkillIconsPromise;
    }
    cachedSkillIconsPromise = window.fetch('/data/skill-icons.json', { cache: 'no-cache' })
      .then(function (response) {
        if (!response.ok) {
          throw new Error('HTTP ' + response.status);
        }
        return response.json();
      })
      .then(function (data) {
        return data && typeof data === 'object' && !Array.isArray(data) ? data : {};
      })
      .catch(function () {
        return {};
      });
    return cachedSkillIconsPromise;
  }

  function collectUniqueTags(projects, pageLang) {
    var tags = [];
    for (var i = 0; i < projects.length; i += 1) {
      var tech = projects[i].technologies;
      for (var j = 0; j < tech.length; j += 1) {
        var candidate = tech[j];
        var exists = false;
        for (var k = 0; k < tags.length; k += 1) {
          if (tagsEqual(tags[k], candidate)) {
            exists = true;
            break;
          }
        }
        if (!exists) {
          tags.push(candidate);
        }
      }
    }
    var locale = pageLang === 'tr' ? 'tr-TR' : 'en-US';
    tags.sort(function (a, b) {
      return a.localeCompare(b, locale);
    });
    return tags;
  }

  function injectProjectsNavigation(pageLang, strings) {
    var onHome = isHomePath(window.location.pathname);
    var sectionAnchor = pageLang === 'en' ? '#projects' : '#projeler';
    var navHref = onHome ? sectionAnchor : strings.projectsBase;

    var navList = document.querySelector('.navbar-nav');
    if (navList && !navList.querySelector('a[href="' + sectionAnchor + '"], a[href="' + strings.projectsBase + '"]')) {
      var li = document.createElement('li');
      li.className = 'nav-item';
      li.setAttribute('data-projects-nav', 'true');
      var a = document.createElement('a');
      a.className = 'nav-link';
      a.href = navHref;
      a.textContent = strings.navLabel;
      li.appendChild(a);

      var aboutLink = navList.querySelector('a[href="#hakkimda"], a[href="/tr/#hakkimda"], a[href="#about"], a[href="/en/#about"]');
      var aboutItem = aboutLink ? aboutLink.closest('.nav-item') : null;
      if (aboutItem && aboutItem.nextSibling) {
        navList.insertBefore(li, aboutItem.nextSibling);
      } else if (aboutItem) {
        navList.appendChild(li);
      } else {
        navList.insertBefore(li, navList.firstChild);
      }
    }

    var footerList = document.querySelector('.site-footer-links');
    if (footerList && !footerList.querySelector('a[href="' + sectionAnchor + '"], a[href="' + strings.projectsBase + '"]')) {
      var fLi = document.createElement('li');
      fLi.className = 'site-footer-link-item';
      fLi.setAttribute('data-projects-footer', 'true');
      var fA = document.createElement('a');
      fA.className = 'site-footer-link';
      fA.href = strings.projectsBase;
      fA.textContent = strings.navLabel;
      fLi.appendChild(fA);

      var blogFooterLink = footerList.querySelector('a[href$="/blog/"]');
      var blogFooterItem = blogFooterLink ? blogFooterLink.closest('.site-footer-link-item') : null;
      if (blogFooterItem) {
        footerList.insertBefore(fLi, blogFooterItem);
      } else {
        footerList.appendChild(fLi);
      }
    }
  }

  var listingTransitions = 0;

  // Yalnızca filtre düğmelerinde kullanılır; arama anlık kalır.
  function withTransition(update) {
    var reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduced || typeof document.startViewTransition !== 'function') {
      update();
      return;
    }
    var root = document.documentElement;
    function done() {
      listingTransitions -= 1;
      if (listingTransitions === 0) {
        root.classList.remove('is-listing-vt');
      }
    }
    listingTransitions += 1;
    root.classList.add('is-listing-vt');
    var transition = document.startViewTransition(update);
    transition.ready.catch(function () { /* geçiş atlandı */ });
    transition.finished.then(done, done);
  }

  // Kartlar yeniden kurulmadığı için etiket düğmelerinin seçili durumu burada güncellenir.
  function syncCardTags(card, activeTag) {
    var buttons = card.querySelectorAll('button.tag[data-tag]');
    for (var i = 0; i < buttons.length; i += 1) {
      var selected = Boolean(activeTag) && tagsEqual(buttons[i].getAttribute('data-tag'), activeTag);
      buttons[i].classList.toggle('tag--active', selected);
      buttons[i].setAttribute('aria-pressed', selected ? 'true' : 'false');
    }
  }

  function initFeaturedProjects(pageLang, strings) {
    var sectionEl = document.querySelector('[data-projects-section]');
    var container = document.getElementById('featured-projects');

    Promise.all([fetchProjectsData(), fetchSkillIconsData()]).then(function (results) {
      var items = results[0];
      var skillIcons = results[1];
      var projects = prepareProjects(items, pageLang, strings);

      if (container) {
        container.setAttribute('data-ready', '');
      }

      if (projects.length === 0) {
        if (sectionEl) {
          sectionEl.hidden = true;
        }
        var navToRemove = document.querySelectorAll('[data-projects-nav], [data-projects-footer], .navbar-nav a[href="#projeler"], .navbar-nav a[href="#projects"]');
        for (var n = 0; n < navToRemove.length; n += 1) {
          var navItem = navToRemove[n].closest('.nav-item') || navToRemove[n];
          if (navItem.parentNode) {
            navItem.parentNode.removeChild(navItem);
          }
        }
        return;
      }

      injectProjectsNavigation(pageLang, strings);

      if (sectionEl && container) {
        var featured = [];
        for (var i = 0; i < projects.length; i += 1) {
          if (projects[i].featured === true) {
            featured.push(projects[i]);
          }
        }
        featured.sort(function (a, b) {
          var aCat = a.category === 'ai' ? 0 : 1;
          var bCat = b.category === 'ai' ? 0 : 1;
          return (aCat - bCat) || (a.featuredOrder - b.featuredOrder) || (a.originalIndex - b.originalIndex);
        });
        featured = featured.slice(0, 3);
        if (featured.length === 0) {
          featured = projects.slice(0, 3);
        }

        var headerAction = sectionEl.querySelector('[data-projects-header-action]');
        if (headerAction && headerAction.children.length === 0) {
          var allBtn = document.createElement('a');
          allBtn.className = 'button button--secondary';
          allBtn.href = strings.projectsBase;
          allBtn.appendChild(document.createTextNode(strings.allProjectsLabel));
          allBtn.appendChild(createSvgIcon('bi-arrow-right'));
          headerAction.appendChild(allBtn);
        }

        clearElement(container);
        var grid = document.createElement('div');
        grid.className = 'grid grid--cards';
        for (var j = 0; j < featured.length; j += 1) {
          grid.appendChild(createProjectCard(featured[j], {
            strings: strings,
            skillIcons: skillIcons,
            headingTag: 'h3',
            interactiveTags: false,
            lead: j === 0
          }));
        }
        container.appendChild(grid);
        sectionEl.removeAttribute('hidden');
      }

      document.dispatchEvent(new CustomEvent('projects:updated'));
    });
  }

  function initProjectsListing(pageLang, strings) {
    var listContainer = document.getElementById('projects-list');
    if (!listContainer) {
      return;
    }

    var controlsEl = listContainer.parentNode ? listContainer.parentNode.querySelector('.list-controls') : null;
    var tagFilterEl = document.getElementById('projects-tag-filter');
    var statusEl = document.getElementById('projects-status');

    var allProjects = [];
    var skillIcons = {};
    var uniqueTags = [];
    var activeTag = '';
    var groups = [];
    var emptyBox = null;

    function resolveCanonicalTag(rawTag) {
      var trimmed = String(rawTag || '').trim();
      if (!trimmed) {
        return '';
      }
      for (var i = 0; i < uniqueTags.length; i += 1) {
        if (tagsEqual(uniqueTags[i], trimmed)) {
          return uniqueTags[i];
        }
      }
      return trimmed;
    }

    function readStateFromUrl() {
      var params = new URLSearchParams(window.location.search);
      var rawTag = params.get(strings.tagParam) || '';
      if (!rawTag) {
        for (var i = 0; i < strings.altTagParams.length; i += 1) {
          var candidate = params.get(strings.altTagParams[i]);
          if (candidate) {
            rawTag = candidate;
            break;
          }
        }
      }
      activeTag = resolveCanonicalTag(rawTag);
    }

    function syncUrl(mode) {
      if (!window.history) {
        return;
      }
      var params = new URLSearchParams();
      if (activeTag) {
        params.set(strings.tagParam, tagToUrlValue(activeTag));
      }
      var qs = params.toString();
      var nextUrl = window.location.pathname + (qs ? '?' + qs : '') + (window.location.hash || '');
      if (mode === 'push' && typeof window.history.pushState === 'function') {
        window.history.pushState(null, '', nextUrl);
      } else if (typeof window.history.replaceState === 'function') {
        window.history.replaceState(null, '', nextUrl);
      }
    }

    function updateTagFilterStates() {
      if (!tagFilterEl) {
        return;
      }
      var buttons = tagFilterEl.querySelectorAll('button[data-tag]');
      for (var i = 0; i < buttons.length; i += 1) {
        var btn = buttons[i];
        var btnTag = btn.getAttribute('data-tag') || '';
        var isSelected = btnTag === '' ? !activeTag : Boolean(activeTag) && tagsEqual(btnTag, activeTag);
        btn.setAttribute('aria-pressed', isSelected ? 'true' : 'false');
      }
    }

    function focusFilterButton(tagValue) {
      if (!tagFilterEl) {
        return;
      }
      var buttons = tagFilterEl.querySelectorAll('button[data-tag]');
      for (var i = 0; i < buttons.length; i += 1) {
        var btnTag = buttons[i].getAttribute('data-tag') || '';
        if ((!tagValue && btnTag === '') || (tagValue && tagsEqual(btnTag, tagValue))) {
          buttons[i].focus();
          return;
        }
      }
    }

    function clearFilter() {
      activeTag = '';
      syncUrl('push');
      updateTagFilterStates();
      withTransition(function () {
        renderList();
        focusFilterButton('');
      });
    }

    function handleTagToggle(chosenTag, source) {
      if (!chosenTag) {
        activeTag = '';
      } else if (activeTag && tagsEqual(activeTag, chosenTag)) {
        activeTag = '';
      } else {
        activeTag = resolveCanonicalTag(chosenTag);
      }
      syncUrl('push');
      updateTagFilterStates();
      withTransition(function () {
        renderList();
        if (source === 'card') {
          focusFilterButton(activeTag);
        }
      });
    }

    function buildTagFilterBar() {
      if (!tagFilterEl) {
        return;
      }
      clearElement(tagFilterEl);
      if (allProjects.length === 0) {
        return;
      }

      function appendFilterButton(label, dataValue, withIcon) {
        var li = document.createElement('li');
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'filter-button';
        if (withIcon) {
          var iconEl = createSkillIconElement(label, skillIcons);
          if (iconEl) {
            btn.appendChild(iconEl);
          }
        }
        btn.appendChild(document.createTextNode(label));
        btn.setAttribute('data-tag', dataValue);
        btn.setAttribute('aria-pressed', 'false');
        btn.addEventListener('click', function () {
          handleTagToggle(dataValue, 'bar');
        });
        li.appendChild(btn);
        tagFilterEl.appendChild(li);
      }

      appendFilterButton(strings.allTags, '', false);
      for (var i = 0; i < uniqueTags.length; i += 1) {
        appendFilterButton(uniqueTags[i], uniqueTags[i], true);
      }
      updateTagFilterStates();
    }

    function renderList() {
      if (controlsEl) {
        controlsEl.hidden = allProjects.length === 0;
      }

      var filtered = [];
      for (var i = 0; i < allProjects.length; i += 1) {
        var project = allProjects[i];
        if (activeTag) {
          var hasTag = false;
          for (var t = 0; t < project.technologies.length; t += 1) {
            if (tagsEqual(project.technologies[t], activeTag)) {
              hasTag = true;
              break;
            }
          }
          if (!hasTag) {
            continue;
          }
        }
        filtered.push(project);
      }

      if (statusEl) {
        statusEl.textContent = allProjects.length > 0 ? strings.statusCount(filtered.length, allProjects.length) : '';
      }

      listContainer.setAttribute('data-ready', '');

      if (allProjects.length === 0) {
        renderSimpleEmptyState(listContainer, strings.emptyAll);
        return;
      }

      if (groups.length === 0) {
        buildList();
      }

      // Düğümler kalıcıdır: eşleşmeyenler gizlenir, kalanlar yeni yerine kayar.
      for (var g = 0; g < groups.length; g += 1) {
        var visible = 0;
        for (var c = 0; c < groups[g].entries.length; c += 1) {
          var entry = groups[g].entries[c];
          var match = filtered.indexOf(entry.project) !== -1;
          entry.card.hidden = !match;
          syncCardTags(entry.card, activeTag);
          if (match) {
            visible += 1;
          }
        }
        groups[g].section.hidden = visible === 0;
      }
      emptyBox.hidden = filtered.length > 0;
    }

    function buildList() {
      clearElement(listContainer);

      var definitions = [
        { title: strings.aiGroupTitle, isAi: true },
        { title: strings.sideGroupTitle, isAi: false }
      ];

      for (var d = 0; d < definitions.length; d += 1) {
        var items = allProjects.filter(function (project) {
          return (project.category === 'ai') === definitions[d].isAi;
        });
        if (items.length === 0) {
          continue;
        }
        var section = document.createElement('section');
        section.className = 'projects-group';

        var heading = document.createElement('h2');
        heading.textContent = definitions[d].title;
        section.appendChild(heading);

        var grid = document.createElement('div');
        grid.className = 'grid grid--cards';
        var entries = [];
        for (var k = 0; k < items.length; k += 1) {
          var card = createProjectCard(items[k], {
            strings: strings,
            skillIcons: skillIcons,
            headingTag: 'h3',
            interactiveTags: true,
            activeTag: activeTag,
            onTagClick: handleTagToggle
          });
          grid.appendChild(card);
          entries.push({ project: items[k], card: card });
        }
        section.appendChild(grid);
        listContainer.appendChild(section);
        groups.push({ section: section, entries: entries });
      }

      emptyBox = document.createElement('div');
      emptyBox.className = 'empty-state';

      var emptyMsg = document.createElement('p');
      emptyMsg.textContent = strings.emptyFiltered;
      emptyBox.appendChild(emptyMsg);

      var resetBtn = document.createElement('button');
      resetBtn.type = 'button';
      resetBtn.className = 'button button--secondary empty-state__action';
      resetBtn.textContent = strings.clearFilters;
      resetBtn.addEventListener('click', clearFilter);
      emptyBox.appendChild(resetBtn);
      listContainer.appendChild(emptyBox);
    }

    window.addEventListener('popstate', function () {
      readStateFromUrl();
      updateTagFilterStates();
      renderList();
    });

    Promise.all([fetchProjectsData(), fetchSkillIconsData()]).then(function (results) {
      allProjects = prepareProjects(results[0], pageLang, strings);
      skillIcons = results[1];
      uniqueTags = collectUniqueTags(allProjects, pageLang);
      readStateFromUrl();
      buildTagFilterBar();
      renderList();
    });
  }

  function init() {
    var pageLang = getPageLang();
    var strings = UI_TEXT[pageLang];
    initFeaturedProjects(pageLang, strings);
    initProjectsListing(pageLang, strings);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
}());
