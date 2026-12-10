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
      emptyAll: 'Henüz yayımlanmış yazı yok.',
      emptyFiltered: 'Bu filtreye uygun yazı bulunamadı.',
      clearFilters: 'Filtreleri Temizle',
      trBadgeLabel: 'Türkçe',
      trBadgeTitle: 'Yalnızca Türkçe',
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
      emptyAll: 'No published posts yet.',
      emptyFiltered: 'No posts match this filter.',
      clearFilters: 'Clear Filters',
      trBadgeLabel: 'Turkish Only',
      trBadgeTitle: 'Available in Turkish only',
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

  function preparePosts(items, pageLang) {
    if (!Array.isArray(items)) {
      return [];
    }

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

var MONTHS_TR = ['Oca', 'Şub', 'Mar', 'Nis', 'May', 'Haz', 'Tem', 'Ağu', 'Eyl', 'Eki', 'Kas', 'Ara'];
  var MONTHS_EN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  function formatDisplayDate(isoDate, pageLang) {
    var match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(isoDate || '').trim());
    if (!match) {
      return String(isoDate || '');
    }
    var year = match[1];
    var monthIndex = parseInt(match[2], 10) - 1;
    var day = parseInt(match[3], 10);
    if (monthIndex < 0 || monthIndex > 11) {
      return String(isoDate || '');
    }
    if (pageLang === 'en') {
      return MONTHS_EN[monthIndex] + ' ' + day + ', ' + year;
    }
    return day + ' ' + MONTHS_TR[monthIndex] + ' ' + year;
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

  function appendMetaRow(container, post, pageLang, strings) {
    var hasDate = Boolean(post.date);
    var rtText = formatReadingTime(post.readingTime, pageLang, strings);
    var hasRt = Boolean(rtText);

    if (!hasDate && !hasRt && !post.isTurkishOnly) {
      return;
    }

    var meta = document.createElement('div');
    meta.className = 'd-flex flex-wrap align-items-center gap-2 mb-2 card-meta-line';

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

    if (post.isTurkishOnly) {
      var badge = document.createElement('span');
      badge.className = 'badge-theme ms-auto';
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
    tagList.className = options.layout === 'listing' ? 'tag-list mt-3' : 'tag-list post-card__tags';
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

    var wrapper = document.createElement('div');
    wrapper.className = isListing ? 'col-12' : 'col-lg-4 col-md-6 col-12';

    var card = document.createElement('article');
    card.className = isListing
      ? 'custom-block custom-block-topics-listing bg-white shadow-lg'
      : 'custom-block bg-white shadow-lg';

    appendMetaRow(card, post, options.pageLang, strings);

    var heading = document.createElement(options.headingTag || 'h2');
    heading.className = isListing ? 'h4 mb-2' : 'h5 mb-2';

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
      summary.className = 'card-summary mb-0';
      summary.textContent = post.summary;
      if (post.isTurkishOnly) {
        summary.setAttribute('lang', 'tr');
      }
      card.appendChild(summary);
    }

    appendTagsList(card, post, options);

    if (isListing) {
      var ctaWrap = document.createElement('div');
      ctaWrap.className = 'mt-3';
      var cta = document.createElement('a');
      cta.className = 'btn custom-btn btn-sm';
      cta.href = post.href;
      cta.textContent = strings.readMore;
      ctaWrap.appendChild(cta);
      card.appendChild(ctaWrap);
    }

    wrapper.appendChild(card);
    return wrapper;
  }

  function renderSimpleEmptyState(container, message) {
    clearElement(container);
    var p = document.createElement('p');
    p.className = 'empty-state mb-0';
    p.textContent = message;
    container.appendChild(p);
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

  function initLatestPosts(pageLang, strings) {
    var container = document.getElementById('latest-posts');
    if (!container) {
      return;
    }

    loadPostsJson(
      function (items) {
        var posts = preparePosts(items, pageLang).slice(0, 3);
        if (posts.length === 0) {
          renderSimpleEmptyState(container, strings.emptyAll);
          return;
        }
        clearElement(container);
        var grid = document.createElement('div');
        grid.className = 'row g-4';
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
        renderSimpleEmptyState(container, strings.emptyAll);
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

    function clearAllFilters(shouldFocusSearch) {
      activeTag = '';
      searchQuery = '';
      if (searchInput) {
        searchInput.value = '';
      }
      syncUrl('push');
      updateTagFilterStates();
      renderList();
      if (shouldFocusSearch && searchInput) {
        searchInput.focus();
      }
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
      if (source === 'row') {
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
        statusEl.textContent = allPosts.length > 0 ? strings.statusCount(filtered.length, allPosts.length) : '';
      }

      clearElement(listContainer);

      if (allPosts.length === 0) {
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
        resetBtn.addEventListener('click', function () {
          clearAllFilters(true);
        });
        emptyBox.appendChild(resetBtn);

        listContainer.appendChild(emptyBox);
        return;
      }

      var list = document.createElement('div');
      list.className = 'row g-4';
      for (var j = 0; j < filtered.length; j += 1) {
        list.appendChild(createPostCard(filtered[j], {
          pageLang: pageLang,
          strings: strings,
          headingTag: 'h2',
          layout: 'listing',
          interactiveTags: true,
          activeTag: activeTag,
          onTagClick: handleTagToggle
        }));
      }
      listContainer.appendChild(list);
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
        uniqueTags = collectUniqueTags(allPosts, pageLang);
        readStateFromUrl();
        buildTagFilterBar();
        renderList();
      },
      function () {
        allPosts = [];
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
    initLatestPosts(pageLang, strings);
    initBlogListing(pageLang, strings);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
}());
