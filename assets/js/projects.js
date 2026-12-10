(function () {
  'use strict';

  var HAS_TURKISH_CHARS_RE = /[çğıİöşüÇĞÖŞÜ]/;

  var UI_TEXT = {
    tr: {
      allTags: 'Tümü',
      tagParam: 'etiket',
      altTagParams: ['tag', 'teknoloji'],
      projectsBase: '/tr/projeler/',
      tagsLabel: 'Teknolojiler',
      linksLabel: 'Proje bağlantıları',
      placeholderBadge: 'Örnek',
      placeholderBadgeTitle: 'Yer tutucu örnek proje',
      spotlightLabel: 'Öne çıkan proje',
      detail: 'Detay',
      github: 'GitHub',
      demo: 'Demo',
      blog: 'Yazı',
      emptyFeatured: 'Henüz öne çıkan proje eklenmedi. Yakında burada yer alacak.',
      emptyAll: 'Henüz proje eklenmedi. Yakında burada yer alacak.',
      emptyFiltered: 'Seçili teknoloji etiketine uygun proje bulunamadı.',
      clearFilters: 'Filtreyi temizle',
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
      tagParam: 'tag',
      altTagParams: ['etiket', 'tech'],
      projectsBase: '/en/projects/',
      tagsLabel: 'Technologies',
      linksLabel: 'Project links',
      placeholderBadge: 'Example',
      placeholderBadgeTitle: 'Placeholder example project',
      spotlightLabel: 'Featured project',
      detail: 'Details',
      github: 'GitHub',
      demo: 'Demo',
      blog: 'Article',
      emptyFeatured: 'No featured projects yet. Coming soon.',
      emptyAll: 'No projects yet. Coming soon.',
      emptyFiltered: 'No projects match the selected technology tag.',
      clearFilters: 'Clear filter',
      statusCount: function (shown, total) {
        if (shown === 0) {
          return 'No matching projects.';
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
      return trimmed ? { src: trimmed, alt: fallbackAlt || '' } : null;
    }
    if (typeof rawImage === 'object' && !Array.isArray(rawImage)) {
      var src = String(rawImage.src || '').trim();
      if (!src) {
        return null;
      }
      var alt = resolveText(rawImage.alt, lang) || fallbackAlt || '';
      return { src: src, alt: String(alt).trim() };
    }
    return null;
  }

  function resolveLinkValue(value, lang) {
    return String(resolveText(value, lang) || '').trim();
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

      var slug = String(item.slug || '').trim();
      var title = String(resolveText(item.title || item.name, lang) || '').trim();
      var summary = String(resolveText(item.summary, lang) || '').trim();
      var role = String(resolveText(item.role, lang) || '').trim();
      var date = String(item.date || '').trim();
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
        title: title,
        summary: summary,
        technologies: technologies,
        role: role,
        date: date,
        image: normalizeImage(item.image, lang, title),
        links: {
          detail: detailHref,
          github: githubHref,
          demo: demoHref,
          blog: blogHref
        },
        featured: item.featured === true,
        placeholder: item.placeholder === true,
        originalIndex: i
      });
    }

    return prepared;
  }

  function isExternalUrl(href) {
    return /^https?:\/\//i.test(String(href || '').trim());
  }

  function getLinkIconClass(kind) {
    if (kind === 'github') {
      return 'bi bi-github';
    }
    if (kind === 'demo') {
      return 'bi bi-box-arrow-up-right';
    }
    if (kind === 'blog') {
      return 'bi bi-journal-text';
    }
    return 'bi bi-arrow-right';
  }

  function createProjectLink(href, label, kind) {
    var a = document.createElement('a');
    a.href = href;
    if (isExternalUrl(href)) {
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
    }
    var icon = document.createElement('i');
    icon.className = getLinkIconClass(kind);
    icon.setAttribute('aria-hidden', 'true');
    a.appendChild(icon);

    var text = document.createElement('span');
    text.textContent = label;
    a.appendChild(text);
    return a;
  }

  function createProjectCard(project, options) {
    var strings = options.strings;
    var col = document.createElement('div');
    col.className = 'col-lg-4 col-md-6 col-12';

    var card = document.createElement('article');
    card.className = project.placeholder
      ? 'custom-block custom-block--placeholder bg-white shadow-lg'
      : 'custom-block bg-white shadow-lg';

    if (project.image && project.image.src) {
      var img = document.createElement('img');
      img.className = 'img-fluid rounded-3 mb-3';
      img.src = project.image.src;
      img.alt = project.image.alt || project.title || '';
      img.loading = 'lazy';
      img.addEventListener('error', function () {
        if (img.parentNode) {
          img.parentNode.removeChild(img);
        }
      });
      card.appendChild(img);
    }

    var header = document.createElement('div');
    header.className = 'd-flex align-items-start justify-content-between gap-2 mb-2';

    var title = document.createElement(options.headingTag || 'h3');
    title.className = 'h5 mb-0';
    title.textContent = project.title;
    header.appendChild(title);

    if (project.placeholder || project.date) {
      var meta = document.createElement('div');
      meta.className = 'd-inline-flex align-items-center gap-2 flex-shrink-0';

      if (project.placeholder) {
        var badge = document.createElement('span');
        badge.className = 'badge-theme';
        badge.textContent = strings.placeholderBadge;
        badge.setAttribute('title', strings.placeholderBadgeTitle);
        meta.appendChild(badge);
      }

      if (project.date) {
        var date = document.createElement('span');
        date.className = 'card-meta-line';
        date.textContent = project.date;
        meta.appendChild(date);
      }

      header.appendChild(meta);
    }

    card.appendChild(header);

    if (project.summary) {
      var summary = document.createElement('p');
      summary.className = 'card-summary mb-3';
      summary.textContent = project.summary;
      card.appendChild(summary);
    }

    var hasTags = project.technologies.length > 0;
    var links = project.links;
    var hasLinks = Boolean(links.detail || links.github || links.demo || links.blog);

    if (hasTags || hasLinks) {
      var footer = document.createElement('div');
      footer.className = 'mt-auto d-flex flex-column gap-3';

      if (hasTags) {
        var tagList = document.createElement('ul');
        tagList.className = 'tag-list';
        tagList.setAttribute('aria-label', strings.tagsLabel);

        for (var t = 0; t < project.technologies.length; t += 1) {
          var tagLabel = project.technologies[t];
          var tagItem = document.createElement('li');

          if (options.interactiveTags) {
            var isSelected = Boolean(options.activeTag) && tagsEqual(tagLabel, options.activeTag);
            var btn = document.createElement('button');
            btn.type = 'button';
            btn.className = isSelected ? 'tag tag--active' : 'tag';
            btn.textContent = tagLabel;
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
            tagLink.textContent = tagLabel;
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
          linksWrap.appendChild(createProjectLink(links.detail, strings.detail, 'detail'));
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

      card.appendChild(footer);
    }

    col.appendChild(card);
    return col;
  }

  function renderSimpleEmptyState(container, message) {
    clearElement(container);
    var p = document.createElement('p');
    p.className = 'empty-state mb-0';
    p.textContent = message;
    container.appendChild(p);
  }

  function loadProjectsJson(onSuccess, onError) {
    if (typeof window.fetch !== 'function') {
      onError();
      return;
    }
    window.fetch('/data/projects.json', { cache: 'no-cache' })
      .then(function (response) {
        if (!response.ok) {
          throw new Error('HTTP ' + response.status);
        }
        return response.json();
      })
      .then(function (data) {
        if (!Array.isArray(data)) {
          onError();
          return;
        }
        onSuccess(data);
      })
      .catch(function () {
        onError();
      });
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

  function renderFeaturedSpotlight(container, project, strings) {
    clearElement(container);

    var header = document.createElement('div');
    header.className = 'd-flex align-items-center justify-content-between gap-2 mb-3';

    var kicker = document.createElement('span');
    kicker.className = 'badge-theme badge-theme--on-dark';
    kicker.textContent = strings.spotlightLabel;
    header.appendChild(kicker);

    if (project.placeholder) {
      var badge = document.createElement('span');
      badge.className = 'badge-theme badge-theme--on-dark';
      badge.textContent = strings.placeholderBadge;
      header.appendChild(badge);
    }

    container.appendChild(header);

    var title = document.createElement('h3');
    title.className = 'h4 mb-2';
    title.textContent = project.title;
    container.appendChild(title);

    if (project.summary) {
      var summary = document.createElement('p');
      summary.className = 'mb-3';
      summary.textContent = project.summary;
      container.appendChild(summary);
    }

    if (project.technologies.length > 0) {
      var tagList = document.createElement('ul');
      tagList.className = 'tag-list mb-4';
      tagList.setAttribute('aria-label', strings.tagsLabel);
      for (var i = 0; i < project.technologies.length; i += 1) {
        var li = document.createElement('li');
        li.className = 'tag';
        li.textContent = project.technologies[i];
        tagList.appendChild(li);
      }
      container.appendChild(tagList);
    }

    var ctaWrap = document.createElement('div');
    ctaWrap.className = 'mt-auto';
    var cta = document.createElement('a');
    cta.className = 'btn custom-btn';
    cta.href = project.links.detail || strings.projectsBase;
    cta.textContent = strings.detail;
    ctaWrap.appendChild(cta);
    container.appendChild(ctaWrap);
  }

  function initFeaturedProjects(pageLang, strings) {
    var container = document.getElementById('featured-projects');
    var spotlightEl = document.getElementById('featured-project-spotlight');
    if (!container && !spotlightEl) {
      return;
    }

    loadProjectsJson(
      function (items) {
        var projects = prepareProjects(items, pageLang, strings);
        var featured = [];
        for (var i = 0; i < projects.length; i += 1) {
          if (projects[i].featured === true) {
            featured.push(projects[i]);
            if (featured.length === 3) {
              break;
            }
          }
        }

        if (spotlightEl && featured.length > 0) {
          renderFeaturedSpotlight(spotlightEl, featured[0], strings);
        }

        if (!container) {
          return;
        }

        if (featured.length === 0) {
          renderSimpleEmptyState(container, strings.emptyFeatured);
          return;
        }

        clearElement(container);
        var grid = document.createElement('div');
        grid.className = 'row g-4';
        for (var j = 0; j < featured.length; j += 1) {
          grid.appendChild(createProjectCard(featured[j], {
            strings: strings,
            headingTag: 'h3',
            interactiveTags: false
          }));
        }
        container.appendChild(grid);
      },
      function () {
        if (container) {
          renderSimpleEmptyState(container, strings.emptyFeatured);
        }
      }
    );
  }

  function initProjectsListing(pageLang, strings) {
    var listContainer = document.getElementById('projects-list');
    if (!listContainer) {
      return;
    }

    var tagFilterEl = document.getElementById('projects-tag-filter');
    var statusEl = document.getElementById('projects-status');

    var allProjects = [];
    var uniqueTags = [];
    var activeTag = '';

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
        if (isSelected) {
          btn.classList.add('tag--active');
        } else {
          btn.classList.remove('tag--active');
        }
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
      renderList();
      focusFilterButton('');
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
      renderList();
      if (source === 'card') {
        focusFilterButton(activeTag);
      }
    }

    function buildTagFilterBar() {
      if (!tagFilterEl) {
        return;
      }
      clearElement(tagFilterEl);

      function appendFilterButton(label, dataValue) {
        var li = document.createElement('li');
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'tag';
        btn.textContent = label;
        btn.setAttribute('data-tag', dataValue);
        btn.setAttribute('aria-pressed', 'false');
        btn.addEventListener('click', function () {
          handleTagToggle(dataValue, 'bar');
        });
        li.appendChild(btn);
        tagFilterEl.appendChild(li);
      }

      appendFilterButton(strings.allTags, '');
      for (var i = 0; i < uniqueTags.length; i += 1) {
        appendFilterButton(uniqueTags[i], uniqueTags[i]);
      }
      updateTagFilterStates();
    }

    function renderList() {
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

      clearElement(listContainer);

      if (allProjects.length === 0) {
        renderSimpleEmptyState(listContainer, strings.emptyAll);
        return;
      }

      if (filtered.length === 0) {
        var emptyBox = document.createElement('div');
        emptyBox.className = 'empty-state';

        var emptyMsg = document.createElement('p');
        emptyMsg.className = 'mb-0';
        emptyMsg.textContent = strings.emptyFiltered;
        emptyBox.appendChild(emptyMsg);

        var resetBtn = document.createElement('button');
        resetBtn.type = 'button';
        resetBtn.className = 'btn custom-btn custom-border-btn btn-sm empty-state__action';
        resetBtn.textContent = strings.clearFilters;
        resetBtn.addEventListener('click', clearFilter);
        emptyBox.appendChild(resetBtn);

        listContainer.appendChild(emptyBox);
        return;
      }

      var grid = document.createElement('div');
      grid.className = 'row g-4';
      for (var j = 0; j < filtered.length; j += 1) {
        grid.appendChild(createProjectCard(filtered[j], {
          strings: strings,
          headingTag: 'h2',
          interactiveTags: true,
          activeTag: activeTag,
          onTagClick: handleTagToggle
        }));
      }
      listContainer.appendChild(grid);
    }

    window.addEventListener('popstate', function () {
      readStateFromUrl();
      updateTagFilterStates();
      renderList();
    });

    loadProjectsJson(
      function (items) {
        allProjects = prepareProjects(items, pageLang, strings);
        uniqueTags = collectUniqueTags(allProjects, pageLang);
        readStateFromUrl();
        buildTagFilterBar();
        renderList();
      },
      function () {
        allProjects = [];
        uniqueTags = [];
        readStateFromUrl();
        buildTagFilterBar();
        renderList();
      }
    );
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
