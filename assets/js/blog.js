(function () {
  'use strict';

  var HAS_TURKISH_CHARS_RE = /[çğıİöşüÇĞÖŞÜ]/;

  var UI_TEXT = {
    tr: {
      readUnit: 'dk',
      allTags: 'Tümü',
      tagParam: 'etiket',
      altTagParam: 'tag',
      queryParam: 'ara',
      altQueryParam: 'q',
      blogBase: '/tr/blog/',
      tagsLabel: 'Etiketler',
      readMore: 'Yazıyı Oku',
      emptyFiltered: 'Bu filtreye uygun yazı bulunamadı.',
      clearFilters: 'Filtreleri Temizle',
      trBadgeLabel: 'Türkçe',
      trBadgeTitle: 'Yalnızca Türkçe',
      lectureNotesLabel: 'Ders notu',
      statusCount: function (shown, total) {
        if (shown === 0) {
          return 'Sonuç bulunamadı.';
        }
        if (shown === total) {
          return total + ' yazı';
        }
        return shown + ' / ' + total + ' yazı gösteriliyor';
      }
    },
    en: {
      readUnit: 'min',
      allTags: 'All',
      tagParam: 'tag',
      altTagParam: 'etiket',
      queryParam: 'q',
      altQueryParam: 'ara',
      blogBase: '/en/blog/',
      tagsLabel: 'Tags',
      readMore: 'Read Article',
      emptyFiltered: 'No posts match this filter.',
      clearFilters: 'Clear Filters',
      trBadgeLabel: 'Turkish Only',
      trBadgeTitle: 'Available in Turkish only',
      lectureNotesLabel: 'Lecture notes',
      statusCount: function (shown, total) {
        if (shown === 0) {
          return 'No results found.';
        }
        if (shown === total) {
          return total + (total === 1 ? ' post' : ' posts');
        }
        return 'Showing ' + shown + ' of ' + total + ' posts';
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

  function matchesToken(text, token) {
    if (normalizeTurkish(text).indexOf(normalizeTurkish(token)) !== -1) {
      return true;
    }
    if (!HAS_TURKISH_CHARS_RE.test(token)) {
      return normalizeDefault(text).indexOf(normalizeDefault(token)) !== -1;
    }
    return false;
  }

  function matchesSearchQuery(post, rawQuery) {
    var trimmed = String(rawQuery || '').trim();
    if (!trimmed) {
      return true;
    }
    var tokens = trimmed.split(/\s+/);
    var fields = [post.title, post.summary].concat(post.tags);
    for (var i = 0; i < tokens.length; i += 1) {
      var token = tokens[i];
      if (!token) {
        continue;
      }
      var matched = false;
      for (var j = 0; j < fields.length; j += 1) {
        if (fields[j] && matchesToken(fields[j], token)) {
          matched = true;
          break;
        }
      }
      if (!matched) {
        return false;
      }
    }
    return true;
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

  function normalizePath(path) {
    var trimmed = String(path || '').trim();
    if (!trimmed) {
      return '';
    }
    if (trimmed.charAt(0) !== '/') {
      trimmed = '/' + trimmed;
    }
    if (trimmed.charAt(trimmed.length - 1) !== '/') {
      trimmed += '/';
    }
    return trimmed;
  }

  function getPostHref(post) {
    if (post.url) {
      return String(post.url).trim();
    }
    if (post.slug) {
      var base = post.lang === 'en' ? '/en/blog/' : '/tr/blog/';
      return base + String(post.slug).trim() + '/';
    }
    return '';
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

  function isPublishedPost(post) {
    var status = String((post && post.status) || '').trim().toLowerCase();
    return status === 'yay\u0131nda' || status === 'published';
  }

  /* The pages ship the "coming soon" state as static HTML; this only swaps it out once posts exist. */
  function revealPostsUi() {
    var emptyStates = document.querySelectorAll('[data-posts-empty]');
    for (var i = 0; i < emptyStates.length; i += 1) {
      emptyStates[i].hidden = true;
    }
    var controls = document.querySelectorAll('.list-controls, [data-posts-all]');
    for (var j = 0; j < controls.length; j += 1) {
      controls[j].hidden = false;
    }
  }

  function preparePosts(items, pageLang) {
    if (!Array.isArray(items)) {
      return [];
    }
    items = items.filter(isPublishedPost);

    var enPaths = Object.create(null);
    var enTargets = Object.create(null);

    for (var i = 0; i < items.length; i += 1) {
      var item = items[i];
      if (!item || item.lang !== 'en') {
        continue;
      }
      var enHref = normalizePath(getPostHref(item));
      if (enHref) {
        enPaths[enHref] = true;
      }
      var enTranslation = normalizePath(item.translation || '');
      if (enTranslation) {
        enTargets[enTranslation] = true;
      }
    }

    var prepared = [];
    for (var j = 0; j < items.length; j += 1) {
      var post = items[j];
      if (!post) {
        continue;
      }

      var postLang = post.lang || 'tr';
      var rawHref = getPostHref(post);
      var normHref = normalizePath(rawHref);
      var translation = String(post.translation || '').trim();
      var normTranslation = normalizePath(translation);
      var href = rawHref;
      var isTurkishOnly = false;

      if (pageLang === 'tr') {
        if (postLang !== 'tr') {
          continue;
        }
      } else {
        if (postLang === 'en') {
          isTurkishOnly = false;
        } else if (postLang === 'tr') {
          if (enTargets[normHref] || (normTranslation && enPaths[normTranslation])) {
            continue;
          }
          if (translation) {
            href = translation;
          } else {
            isTurkishOnly = true;
          }
        } else {
          continue;
        }
      }

      prepared.push({
        slug: String(post.slug || ''),
        lang: postLang,
        kind: String(post.kind || '').trim(),
        title: resolveText(post.title, pageLang),
        summary: resolveText(post.summary, pageLang),
        date: String(post.date || '').trim(),
        readingTime: post.readingTime,
        tags: normalizeTags(post.tags, pageLang),
        href: href || UI_TEXT[pageLang].blogBase,
        isTurkishOnly: isTurkishOnly,
        originalIndex: j
      });
    }

    prepared.sort(function (a, b) {
      if (a.date && !b.date) {
        return -1;
      }
      if (!a.date && b.date) {
        return 1;
      }
      if (a.date < b.date) {
        return 1;
      }
      if (a.date > b.date) {
        return -1;
      }
      return a.originalIndex - b.originalIndex;
    });

    return prepared;
  }

  function formatDisplayDate(isoDate, pageLang) {
    if (window.PortfolioDates && typeof window.PortfolioDates.formatDate === 'function') {
      return window.PortfolioDates.formatDate(isoDate, pageLang);
    }
    return String(isoDate || '');
  }

  function formatReadingTime(readingTime, pageLang, strings) {
    if (readingTime === undefined || readingTime === null || readingTime === '') {
      return '';
    }
    if (typeof readingTime === 'number') {
      return readingTime + ' ' + strings.readUnit;
    }
    return resolveText(readingTime, pageLang);
  }

  function createArrowIcon() {
    var ns = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('class', 'icon');
    svg.setAttribute('aria-hidden', 'true');
    var use = document.createElementNS(ns, 'use');
    use.setAttribute('href', '/assets/img/icons.svg#bi-arrow-right');
    svg.appendChild(use);
    return svg;
  }

  function appendMetaRow(container, post, pageLang, strings) {
    var hasDate = Boolean(post.date);
    var rtText = formatReadingTime(post.readingTime, pageLang, strings);
    var hasRt = Boolean(rtText);

    if (!hasDate && !hasRt && !post.isTurkishOnly && post.kind !== 'lecture-notes') {
      return;
    }

    var meta = document.createElement('div');
    meta.className = 'card-meta-line';

    if (hasDate) {
      var timeEl = document.createElement('time');
      timeEl.setAttribute('datetime', post.date);
      timeEl.textContent = formatDisplayDate(post.date, pageLang);
      meta.appendChild(timeEl);
    }

    if (hasDate && hasRt) {
      var sep = document.createElement('span');
      sep.setAttribute('aria-hidden', 'true');
      sep.textContent = '·';
      meta.appendChild(sep);
    }

    if (hasRt) {
      var rtEl = document.createElement('span');
      rtEl.textContent = rtText;
      meta.appendChild(rtEl);
    }

    if (post.kind === 'lecture-notes') {
      var kindBadge = document.createElement('span');
      kindBadge.className = 'badge-theme';
      kindBadge.textContent = strings.lectureNotesLabel;
      meta.appendChild(kindBadge);
    }

    if (post.isTurkishOnly) {
      var badge = document.createElement('span');
      badge.className = 'badge-theme';
      badge.setAttribute('title', strings.trBadgeTitle);
      var badgeText = document.createElement('span');
      badgeText.setAttribute('aria-hidden', 'true');
      badgeText.textContent = 'TR';
      var badgeSr = document.createElement('span');
      badgeSr.className = 'sr-only';
      badgeSr.textContent = strings.trBadgeLabel;
      badge.appendChild(badgeText);
      badge.appendChild(badgeSr);
      meta.appendChild(badge);
    }

    container.appendChild(meta);
  }

  function appendTagsList(container, post, options) {
    if (post.tags.length === 0) {
      return;
    }
    var strings = options.strings;
    var tagList = document.createElement('ul');
    tagList.className = 'tag-list';
    tagList.setAttribute('aria-label', strings.tagsLabel);

    for (var t = 0; t < post.tags.length; t += 1) {
      var tagLabel = post.tags[t];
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
            options.onTagClick(chosenTag, 'row');
          };
        }(tagLabel)));
        tagItem.appendChild(btn);
      } else {
        var tagLink = document.createElement('a');
        tagLink.className = 'tag';
        tagLink.textContent = tagLabel;
        tagLink.href = strings.blogBase + '?' + strings.tagParam + '=' + encodeURIComponent(tagToUrlValue(tagLabel));
        tagItem.appendChild(tagLink);
      }

      tagList.appendChild(tagItem);
    }

    container.appendChild(tagList);
  }

  function createPostCard(post, options) {
    var strings = options.strings;
    var isListing = options.layout === 'listing';

    var card = document.createElement('article');
    card.className = isListing ? 'post-list-item' : 'post-card';

    appendMetaRow(card, post, options.pageLang, strings);

    var heading = document.createElement(options.headingTag || 'h2');
    var titleLink = document.createElement('a');
    titleLink.className = 'card-title-link';
    titleLink.href = post.href;
    titleLink.textContent = post.title;
    if (post.isTurkishOnly) {
      titleLink.setAttribute('lang', 'tr');
      titleLink.setAttribute('hreflang', 'tr');
    }
    heading.appendChild(titleLink);
    card.appendChild(heading);

    if (post.summary) {
      var summary = document.createElement('p');
      summary.className = 'card-summary';
      summary.textContent = post.summary;
      if (post.isTurkishOnly) {
        summary.setAttribute('lang', 'tr');
      }
      card.appendChild(summary);
    }

    appendTagsList(card, post, options);

    if (isListing) {
      var ctaWrap = document.createElement('div');
      var cta = document.createElement('a');
      cta.className = 'arrow-link';
      cta.href = post.href;
      cta.appendChild(document.createTextNode(strings.readMore));
      cta.appendChild(createArrowIcon());
      ctaWrap.appendChild(cta);
      card.appendChild(ctaWrap);
    }

    return card;
  }

  function loadPostsJson(onSuccess, onError) {
    if (typeof window.fetch !== 'function') {
      onError();
      return;
    }
    window.fetch('/data/posts.json', { cache: 'no-cache' })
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

  function collectUniqueTags(posts, pageLang) {
    var tags = [];
    for (var i = 0; i < posts.length; i += 1) {
      var postTags = posts[i].tags;
      for (var j = 0; j < postTags.length; j += 1) {
        var candidate = postTags[j];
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

  function initLatestPosts(pageLang, strings) {
    var container = document.getElementById('latest-posts');
    if (!container) {
      return;
    }

    loadPostsJson(
      function (items) {
        var posts = preparePosts(items, pageLang).slice(0, 3);
        if (posts.length === 0) {
          return;
        }
        revealPostsUi();
        clearElement(container);
        var grid = document.createElement('div');
        grid.className = 'grid grid--cards';
        for (var i = 0; i < posts.length; i += 1) {
          grid.appendChild(createPostCard(posts[i], {
            pageLang: pageLang,
            strings: strings,
            headingTag: 'h3',
            layout: 'card',
            interactiveTags: false
          }));
        }
        container.appendChild(grid);
      },
      function () {
        /* Keep the static empty state if the data cannot be loaded. */
      }
    );
  }

  function initBlogListing(pageLang, strings) {
    var listContainer = document.getElementById('blog-list');
    if (!listContainer) {
      return;
    }

    var searchForm = document.getElementById('blog-search-form');
    var searchInput = document.getElementById('blog-search');
    var searchClearBtn = document.getElementById('blog-search-clear');
    var tagFilterEl = document.getElementById('blog-tag-filter');
    var statusEl = document.getElementById('blog-status');

    var allPosts = [];
    var uniqueTags = [];
    var activeTag = '';
    var searchQuery = '';
    var postCards = [];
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
      var rawTag = params.get(strings.tagParam) || params.get(strings.altTagParam) || '';
      var rawQuery = params.get(strings.queryParam) || params.get(strings.altQueryParam) || '';
      activeTag = resolveCanonicalTag(rawTag);
      searchQuery = rawQuery;
      if (searchInput) {
        searchInput.value = searchQuery;
      }
    }

    function syncUrl(mode) {
      if (!window.history) {
        return;
      }
      var params = new URLSearchParams();
      if (activeTag) {
        params.set(strings.tagParam, tagToUrlValue(activeTag));
      }
      var trimmedQuery = String(searchQuery || '').trim();
      if (trimmedQuery) {
        params.set(strings.queryParam, trimmedQuery);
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

    function clearAllFilters(shouldFocusSearch) {
      activeTag = '';
      searchQuery = '';
      if (searchInput) {
        searchInput.value = '';
      }
      syncUrl('push');
      updateTagFilterStates();
      withTransition(function () {
        renderList();
        if (shouldFocusSearch && searchInput) {
          searchInput.focus();
        }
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
        if (source === 'row') {
          focusFilterButton(activeTag);
        }
      });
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
        btn.className = 'filter-button';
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
      if (allPosts.length === 0) {
        return;
      }

      if (searchClearBtn) {
        searchClearBtn.hidden = !(searchInput && searchInput.value.length > 0);
      }

      var filtered = [];
      for (var i = 0; i < allPosts.length; i += 1) {
        var post = allPosts[i];
        if (activeTag) {
          var hasTag = false;
          for (var t = 0; t < post.tags.length; t += 1) {
            if (tagsEqual(post.tags[t], activeTag)) {
              hasTag = true;
              break;
            }
          }
          if (!hasTag) {
            continue;
          }
        }
        if (!matchesSearchQuery(post, searchQuery)) {
          continue;
        }
        filtered.push(post);
      }

      if (statusEl) {
        statusEl.textContent = strings.statusCount(filtered.length, allPosts.length);
      }

      if (!emptyBox) {
        buildList();
      }

      // Düğümler kalıcıdır: eşleşmeyenler gizlenir, kalanlar yeni yerine kayar.
      for (var j = 0; j < postCards.length; j += 1) {
        postCards[j].card.hidden = filtered.indexOf(postCards[j].post) === -1;
        syncCardTags(postCards[j].card, activeTag);
      }
      emptyBox.hidden = filtered.length > 0;
    }

    function buildList() {
      clearElement(listContainer);

      var list = document.createElement('div');
      for (var j = 0; j < allPosts.length; j += 1) {
        var card = createPostCard(allPosts[j], {
          pageLang: pageLang,
          strings: strings,
          headingTag: 'h2',
          layout: 'listing',
          interactiveTags: true,
          activeTag: activeTag,
          onTagClick: handleTagToggle
        });
        list.appendChild(card);
        postCards.push({ post: allPosts[j], card: card });
      }
      listContainer.appendChild(list);

      emptyBox = document.createElement('div');
      emptyBox.className = 'empty-state';

      var emptyMsg = document.createElement('p');
      emptyMsg.textContent = strings.emptyFiltered;
      emptyBox.appendChild(emptyMsg);

      var resetBtn = document.createElement('button');
      resetBtn.type = 'button';
      resetBtn.className = 'button button--secondary empty-state__action';
      resetBtn.textContent = strings.clearFilters;
      resetBtn.addEventListener('click', function () {
        clearAllFilters(true);
      });
      emptyBox.appendChild(resetBtn);
      listContainer.appendChild(emptyBox);
    }

    if (searchForm) {
      searchForm.addEventListener('submit', function (event) {
        event.preventDefault();
        searchQuery = searchInput ? searchInput.value : '';
        syncUrl('replace');
        renderList();
      });
    }

    if (searchInput) {
      var handleSearchChange = function () {
        searchQuery = searchInput.value;
        syncUrl('replace');
        renderList();
      };
      searchInput.addEventListener('input', handleSearchChange);
      searchInput.addEventListener('search', handleSearchChange);
    }

    if (searchClearBtn) {
      searchClearBtn.addEventListener('click', function () {
        searchQuery = '';
        if (searchInput) {
          searchInput.value = '';
        }
        syncUrl('push');
        renderList();
        if (searchInput) {
          searchInput.focus();
        }
      });
    }

    window.addEventListener('popstate', function () {
      readStateFromUrl();
      updateTagFilterStates();
      renderList();
    });

    loadPostsJson(
      function (items) {
        allPosts = preparePosts(items, pageLang);
        if (allPosts.length === 0) {
          return;
        }
        revealPostsUi();
        uniqueTags = collectUniqueTags(allPosts, pageLang);
        readStateFromUrl();
        buildTagFilterBar();
        renderList();
      },
      function () {
        /* Keep the static empty state if the data cannot be loaded. */
      }
    );
  }

  function init() {
    var pageLang = getPageLang();
    var strings = UI_TEXT[pageLang];
    initLatestPosts(pageLang, strings);
    initBlogListing(pageLang, strings);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
}());
