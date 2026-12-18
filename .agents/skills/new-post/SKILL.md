---
name: new-post
description: >-
  Add or migrate a Turkish or English blog post to the portfolio site from an
  HTML or Markdown source, update data/posts.json, rebuild RSS feeds and
  sitemap.xml, and validate the site. Use when the user invokes /new-post or
  asks to publish or add a new blog post.
---

# New Post

Follow all repository rules in `AGENTS.md` throughout this workflow; this skill defines only the publishing steps and does not restate those rules.

## Workflow

### 1. Collect inputs

Ask the user for any details not already supplied in the prompt:

- **Source content**: HTML or Markdown file path or pasted content.
- **Language**: `tr` or `en`.
- **Publication date**: `YYYY-MM-DD` (or confirm if intentionally omitted).
- **Tags**: List of topic tags.
- **Conditional / optional**:
  - Whether this post translates an existing post (every post must have both `tr` and `en` versions, with the English version as a complete translation of the Turkish text).
  - Summary and estimated reading time in minutes (if not already in the source).
  - Optional source URL (`isBasedOn` / `.post-meta__source` / `.post-source`).
  - Optional per-post social image (`assets/img/og-<slug>.png`, 1200x630; otherwise use `/assets/img/og-default.png`).

### 2. Generate the slug

1. Derive a lowercase ASCII kebab-case slug from the post title (unless the user provides one).
2. Transliterate Turkish characters explicitly before lowercasing or stripping:
   - `Ç` / `ç` -> `c`
   - `Ğ` / `ğ` -> `g`
   - `İ` / `i` / `I` / `ı` -> `i`
   - `Ö` / `ö` -> `o`
   - `Ş` / `ş` -> `s`
   - `Ü` / `ü` -> `u`
3. Replace non-alphanumeric runs with `-`, collapse repeated hyphens, and trim leading/trailing hyphens.
4. Confirm `<lang>/blog/<slug>/index.html` and the slug for that language in `data/posts.json` do not already exist.

### 3. Populate `<lang>/blog/<slug>/index.html` from `_template/post.html`

1. Copy `_template/post.html` to `tr/blog/<slug>/index.html` or `en/blog/<slug>/index.html`.
2. If `lang` is `en`, adapt the template's Turkish chrome and metadata to English to match `en/blog/index.html` (`<html lang="en">`, RSS link `/en/feed.xml`, `og:locale` `en_US`, JSON-LD `inLanguage: "en"` and `author`/`publisher` URL `https://hcayirli.github.io/en/`, header/footer links and labels, skip link, CV button, and post UI labels such as reading time, table of contents, tags, and source).
3. Fill `<head>` metadata:
   - Unique `<title>` and `<meta name="description">`.
   - `<link rel="canonical" href="https://hcayirli.github.io/<lang>/blog/<slug>/">`.
   - Self-referencing `<link rel="alternate" hreflang="<lang>" href="https://hcayirli.github.io/<lang>/blog/<slug>/">`.
   - Open Graph (`og:title`, `og:description`, `og:url`, `og:image`, `og:image:alt`, `article:published_time` when dated, one `article:tag` per tag) and Twitter Card tags.
   - `BlogPosting` JSON-LD (`headline`, `description`, `datePublished` when dated, `inLanguage`, `url`, `mainEntityOfPage.@id`, `image`, `keywords`, and optional `isBasedOn`).
4. Map the source content into `_template/post.html` blocks without altering the source wording, dropping any source styling and unused optional template blocks:
   - `header.page-header` (breadcrumb, `h1`, optional `.page-header__subtitle`, `.page-header__lead`, `.post-meta-bar`, tags)
   - `div.container.detail-grid` with `nav.toc` (one link per section `h2`, same text) before `article.post-detail-shell`; drop `nav.toc` if the post has no section headings
   - Optional `.post-intro`
   - `<section class="post-section" id="...">` with a plain `<h2 class="post-heading">` (no number badges)
   - Optional content blocks: `.post-quote`, `.post-code`, `.post-figure--card` with `.bar-chart` (use a unique SVG `<pattern id>` per hatched chart), `.post-figure--plain` with `.stat-row` / `.stat-card`, `.diagram-flow` / `.diagram-exchange`, `.post-table-wrap` / `.post-table`, `.post-conclusion`, and `.post-source`.
5. Set the header `.lang-switch` link for the other language to `/<other-lang>/blog/` unless paired with a translation (handled in Step 4).

### 4. Create the paired translation, update `data/posts.json`, and link both pages

1. Every blog post must have both a `/tr/blog/<tr-slug>/index.html` and an `/en/blog/<en-slug>/index.html` version. Translate the full content (headings, TOC, paragraphs, figures, captions, table cells, blockquotes, source lines, SVG labels, `alt`, and `aria-label`) without summarizing, omitting, or adding commentary, keeping identical DOM structure, CSS classes, block order, and numbers.
2. Add both `tr` and `en` entries to the `data/posts.json` array:
   ```json
   {
     "slug": "<slug>",
     "lang": "<tr|en>",
     "title": "...",
     "summary": "...",
     "date": "YYYY-MM-DD",
     "readingTime": 5,
     "tags": ["..."],
     "translation": "/<other-lang>/blog/<other-slug>/",
     "status": "yayında"
   }
   ```
   Leave `"date"` as `""` only when the publication date is intentionally undecided.
   Use `"status": "taslak"` for a post that must stay hidden. Both records of a pair share the same status.
3. Set `"translation"` reciprocally on both `data/posts.json` records to `/<other-lang>/blog/<other-slug>/` and `/<lang>/blog/<slug>/`.
4. Update both post HTML files with reciprocal `<link rel="alternate" hreflang="...">` tags, matching `og:locale:alternate`, and `.lang-switch` links pointing to each other.

### 5. Rebuild feeds/sitemap and validate

Run both commands and resolve any reported errors before finishing:

```bash
python tools/build_feeds.py
python tools/check.py
```

### 6. Summarize and commit

Report a concise summary of the added/updated files, validation output, and any open `TODO(icerik)` items, then create a single local commit. Do not run `git push`.
