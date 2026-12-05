#!/usr/bin/env python3
"""Build the blog as static HTML.

    python3 build.py

Reads posts/*.md and writes:
  blog.html            list of all posts
  blog/<id>.html       one page per post
  sitemap.xml          blog entries refreshed (other entries are kept)

Each post starts with front matter:

    ---
    title: Post title
    date: 2026-12-05
    updated: 2026-12-10      (optional; used for sitemap lastmod)
    summary: One line.       (optional; shown in the list and used as the description,
                              which is otherwise BLOG_DESCRIPTION)
    tags: Tag A, Tag B       (optional)
    draft: true              (optional; skipped when building)
    ---

No dependencies: uses only the Python standard library.
"""

import datetime
import html
import json
import re
from pathlib import Path

SITE = "https://r-kano.github.io"
AUTHOR = "Ryosuke Kano"
ROOT = Path(__file__).resolve().parent
POSTS_DIR = ROOT / "posts"
OUT_DIR = ROOT / "blog"
BLOG_DESCRIPTION = "ワシントン大学で研究する工学系大学院生が、言語学習について考えたことを綴るブログ。"


# --------------------------------------------------------------------------
# Markdown (the subset used for posts: headings, paragraphs, lists, quotes,
# code, tables, hr, images, links, bold/italic/strike, inline HTML)
# --------------------------------------------------------------------------

def esc(t):
    return html.escape(str(t), quote=True)


RE_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})\s*([\w+-]*)")
RE_HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
RE_HR = re.compile(r"^ {0,3}([-*_])(\s*\1){2,}\s*$")
RE_QUOTE = re.compile(r"^ {0,3}> ?")
RE_LIST = re.compile(r"^( {0,3})([-*+]|\d{1,9}[.)])(\s+|$)")
RE_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
RE_HTML_BLOCK = re.compile(r"^ {0,3}<(/?[a-zA-Z][\w-]*|!--)")


class Markdown:
    def __init__(self, fix_url=lambda u: u):
        self.fix_url = fix_url

    def render(self, text):
        return self.blocks(text.replace("\r\n", "\n").replace("\t", "    ").split("\n"))

    # ---- blocks ----
    def starts_block(self, line):
        return bool(
            RE_FENCE.match(line) or RE_HEADING.match(line) or RE_HR.match(line)
            or RE_QUOTE.match(line) or RE_LIST.match(line)
        )

    def blocks(self, lines, tight=False):
        out, i, n = [], 0, len(lines)
        while i < n:
            line = lines[i]
            if not line.strip():
                i += 1
                continue

            m = RE_FENCE.match(line)
            if m:
                fence, lang = m.group(1), m.group(2)
                i += 1
                code = []
                while i < n and not lines[i].strip().startswith(fence):
                    code.append(lines[i])
                    i += 1
                i += 1
                cls = f' class="language-{esc(lang)}"' if lang else ""
                out.append(f"<pre><code{cls}>{esc(chr(10).join(code))}\n</code></pre>")
                continue

            m = RE_HEADING.match(line)
            if m:
                lv = len(m.group(1))
                out.append(f"<h{lv}>{self.inline(m.group(2))}</h{lv}>")
                i += 1
                continue

            if RE_HR.match(line):
                out.append("<hr>")
                i += 1
                continue

            if RE_QUOTE.match(line):
                q = []
                while i < n and lines[i].strip() and (RE_QUOTE.match(lines[i]) or q):
                    q.append(RE_QUOTE.sub("", lines[i], count=1))
                    i += 1
                    if i < n and not lines[i].strip() and i + 1 < n and RE_QUOTE.match(lines[i + 1]):
                        q.append("")
                        i += 1
                out.append(f"<blockquote>\n{self.blocks(q)}\n</blockquote>")
                continue

            if RE_LIST.match(line):
                html_, i = self.list_block(lines, i)
                out.append(html_)
                continue

            if RE_HTML_BLOCK.match(line):
                h = []
                while i < n and lines[i].strip():
                    h.append(lines[i])
                    i += 1
                out.append("\n".join(h))
                continue

            if "|" in line and i + 1 < n and RE_TABLE_SEP.match(lines[i + 1]) and "-" in lines[i + 1]:
                html_, i = self.table(lines, i)
                out.append(html_)
                continue

            para = []
            while i < n and lines[i].strip() and not (para and self.starts_block(lines[i])):
                para.append(lines[i].strip() if not lines[i].endswith("  ") else lines[i].lstrip())
                i += 1
            text = self.inline("\n".join(para))
            out.append(text if tight else f"<p>{text}</p>")
        return "\n".join(out)

    def list_block(self, lines, i):
        n = len(lines)
        first = RE_LIST.match(lines[i])
        ordered = first.group(2)[-1] in ".)"
        start = int(first.group(2)[:-1]) if ordered else 1
        delim = first.group(2)[-1] if ordered else first.group(2)
        items, loose = [], False
        while i < n:
            m = RE_LIST.match(lines[i])
            if not m:
                break
            marker = m.group(2)
            if (marker[-1] if ordered else marker) != delim or (marker[-1] in ".)") != ordered:
                break
            indent = len(m.group(0)) if m.group(3).strip() == "" and len(m.group(3)) <= 4 else len(m.group(1)) + len(marker) + 1
            body = [lines[i][len(m.group(0)):]]
            i += 1
            blank_inside = False
            while i < n:
                ln = lines[i]
                if not ln.strip():
                    # blank line: item continues only if the next content is indented
                    j = i
                    while j < n and not lines[j].strip():
                        j += 1
                    if j < n and len(lines[j]) - len(lines[j].lstrip()) >= indent:
                        body.extend([""] * (j - i))
                        blank_inside = True
                        i = j
                        continue
                    break
                lead = len(ln) - len(ln.lstrip())
                if lead >= indent:
                    body.append(ln[indent:])
                elif RE_LIST.match(ln) or self.starts_block(ln):
                    break
                else:  # lazy continuation of a paragraph
                    body.append(ln.strip())
                i += 1
            items.append(body)
            if blank_inside:
                loose = True
            # blank lines between items make the list loose
            j = i
            while j < n and not lines[j].strip():
                j += 1
            if j > i and j < n and RE_LIST.match(lines[j]):
                nm = RE_LIST.match(lines[j]).group(2)
                if (nm[-1] in ".)") == ordered and (nm[-1] if ordered else nm) == delim:
                    loose = True
                    i = j
        tag = "ol" if ordered else "ul"
        attr = f' start="{start}"' if ordered and start != 1 else ""
        lis = "\n".join(f"<li>{self.blocks(b, tight=not loose)}</li>" for b in items)
        return f"<{tag}{attr}>\n{lis}\n</{tag}>", i

    def table(self, lines, i):
        def cells(row):
            row = row.strip()
            if row.startswith("|"):
                row = row[1:]
            if row.endswith("|") and not row.endswith("\\|"):
                row = row[:-1]
            return [c.strip() for c in re.split(r"(?<!\\)\|", row)]

        head = cells(lines[i])
        aligns = []
        for c in cells(lines[i + 1]):
            a = "center" if c.startswith(":") and c.endswith(":") else "right" if c.endswith(":") else "left" if c.startswith(":") else ""
            aligns.append(f' style="text-align:{a}"' if a else "")
        i += 2
        rows = []
        while i < len(lines) and lines[i].strip() and "|" in lines[i]:
            rows.append(cells(lines[i]))
            i += 1
        al = lambda k: aligns[k] if k < len(aligns) else ""
        th = "".join(f"<th{al(k)}>{self.inline(c)}</th>" for k, c in enumerate(head))
        body = "".join(
            "<tr>" + "".join(f"<td{al(k)}>{self.inline(r[k] if k < len(r) else '')}</td>" for k in range(len(head))) + "</tr>\n"
            for r in rows
        )
        return f"<table>\n<thead>\n<tr>{th}</tr>\n</thead>\n<tbody>\n{body}</tbody>\n</table>", i

    # ---- inline ----
    def inline(self, text):
        slots = []

        def keep(h):
            slots.append(h)
            return f"\x00{len(slots) - 1}\x00"

        # code spans
        text = re.sub(r"(`+)(.+?)\1", lambda m: keep(f"<code>{esc(m.group(2).strip())}</code>"), text, flags=re.S)
        # backslash escapes
        text = re.sub(r"\\([\\`*_{}\[\]()#+\-.!|~<>\"'])", lambda m: keep(esc(m.group(1))), text)
        # inline HTML tags and entities pass through
        text = re.sub(r"</?[a-zA-Z][\w-]*(\s[^<>]*)?/?>|<!--.*?-->", lambda m: keep(m.group(0)), text, flags=re.S)
        text = re.sub(r"&(#\d+|#x[0-9a-fA-F]+|\w+);", lambda m: keep(m.group(0)), text)
        # autolinks
        text = re.sub(
            r"<(https?://[^\s>]+)>",
            lambda m: keep(self.link(m.group(1), esc(m.group(1)))),
            text,
        )
        text = esc(text)

        url = r"\(\s*<?([^\s)>]*)>?(?:\s+&quot;(.*?)&quot;)?\s*\)"
        text = re.sub(
            r"!\[([^\]]*)\]" + url,
            lambda m: keep(
                f'<img src="{esc(self.fix_url(html.unescape(m.group(2))))}" alt="{m.group(1)}"'
                + (f' title="{m.group(3)}"' if m.group(3) else "") + ' loading="lazy">'
            ),
            text,
        )
        text = re.sub(
            r"\[((?:[^\[\]]|\[[^\]]*\])*)\]" + url,
            lambda m: keep(self.link(html.unescape(m.group(2)), self.emphasis(m.group(1)), m.group(3))),
            text,
        )
        text = self.emphasis(text)
        text = re.sub(r"(?: {2,}|\\)\n", "<br>\n", text)
        while "\x00" in text:
            text = re.sub(r"\x00(\d+)\x00", lambda m: slots[int(m.group(1))], text)
        return text

    def emphasis(self, t):
        t = re.sub(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1", r"<strong>\2</strong>", t, flags=re.S)
        t = re.sub(r"\*(?=[^\s*])(.+?)(?<=[^\s*])\*", r"<em>\1</em>", t, flags=re.S)
        t = re.sub(r"(?<![\w])_(?=\S)(.+?)(?<=\S)_(?![\w])", r"<em>\1</em>", t, flags=re.S)
        t = re.sub(r"~~(?=\S)(.+?)(?<=\S)~~", r"<del>\1</del>", t, flags=re.S)
        return t

    def link(self, href, label, title=None):
        href = self.fix_url(href)
        attrs = f' title="{title}"' if title else ""
        if re.match(r"https?://", href):
            attrs += ' target="_blank" rel="noopener"'
        return f'<a href="{esc(href)}"{attrs}>{label}</a>'


# --------------------------------------------------------------------------
# Posts
# --------------------------------------------------------------------------

def parse_post(path):
    text = path.read_text(encoding="utf-8")
    meta = {}
    m = re.match(r"---\n(.*?)\n---\n", text, flags=re.S)
    if not m:
        raise SystemExit(f"{path.name}: missing front matter (--- title/date ---) at the top")
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip().lower()] = v.strip()
    body = text[m.end():]
    for key in ("title", "date"):
        if not meta.get(key):
            raise SystemExit(f"{path.name}: front matter needs '{key}:'")
    try:
        date = datetime.date.fromisoformat(meta["date"])
        updated = datetime.date.fromisoformat(meta["updated"]) if meta.get("updated") else date
    except ValueError as e:
        raise SystemExit(f"{path.name}: dates must look like 2026-12-05 ({e})")
    num = re.search(r"(\d+)$", path.stem)
    return {
        "id": path.stem,
        "title": meta["title"],
        "date": date,
        "updated": max(date, updated),
        "summary": meta.get("summary", ""),
        "tags": [t.strip() for t in meta.get("tags", "").split(",") if t.strip()],
        "draft": meta.get("draft", "").lower() in ("true", "yes", "1"),
        "body": body,
        "order": (date, int(num.group(1)) if num else 0, path.stem),
    }


def fmt_date(d):
    return f"{d:%b} {d.day}, {d.year}"


# --------------------------------------------------------------------------
# Page template (same header/footer as the other pages)
# --------------------------------------------------------------------------

def page(*, prefix, title, description, url, og_type, body, extra_head=""):
    p = prefix
    return f"""<!DOCTYPE html>
<!-- Generated by build.py from posts/*.md — edit the Markdown and rebuild instead of this file. -->
<html lang="ja">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">
  <link rel="canonical" href="{esc(url)}">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:type" content="{og_type}">
  <meta property="og:url" content="{esc(url)}">
  <meta property="og:site_name" content="{AUTHOR}">
  <meta property="og:locale" content="ja_JP">
  <meta name="twitter:card" content="summary">
{extra_head}  <link rel="icon" href="{p}assets/img/favicon-48.png" type="image/png" sizes="48x48">
  <link rel="icon" href="{p}assets/img/favicon-192.png" type="image/png" sizes="192x192">
  <link rel="apple-touch-icon" href="{p}assets/img/apple-touch-icon.png">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="{p}assets/css/style.css">
  <script>
    // Apply saved theme before paint to avoid a flash
    try {{
      const t = localStorage.getItem("theme");
      if (t) document.documentElement.setAttribute("data-theme", t);
    }} catch (e) {{}}
  </script>
</head>
<body>

  <!-- ============ NAVIGATION ============ -->
  <header class="nav">
    <div class="nav-inner">
      <a href="{p}index.html" class="nav-brand">Ryosuke Kano</a>
      <button class="nav-toggle" aria-label="Open menu" aria-expanded="false">
        <span></span><span></span><span></span>
      </button>
      <nav class="nav-links">
        <a href="{p}index.html#about">About</a>
        <a href="{p}index.html#news">News</a>
        <a href="{p}index.html#publications">Publications</a>
        <a href="{p}index.html#education">Education</a>
        <a href="{p}index.html#experience">Experience</a>
        <a href="{p}index.html#awards">Awards</a>
        <a href="{p}blog.html" class="active">Blog (JP)</a>
        <a href="{p}index.html#contact">Contact</a>
        <button class="theme-toggle" aria-label="Toggle dark mode" title="Toggle dark mode">
          <svg class="icon-sun" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/></svg>
          <svg class="icon-moon" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
        </button>
      </nav>
    </div>
  </header>

  <main>
    <div class="container blog">
{body}
    </div>
  </main>

  <footer class="footer">
    <div class="container">
      <p>© <span id="year"></span> Ryosuke Kano</p>
    </div>
  </footer>

  <script src="{p}assets/js/main.js"></script>
</body>
</html>
"""


def time_tag(d):
    return f'<time datetime="{d.isoformat()}">{fmt_date(d)}</time>'


def tags_html(post):
    return "".join(f'<span class="tag">{esc(t)}</span>' for t in post["tags"])


def build_post(post, newer, older):
    def fix_url(u):
        # Paths in posts are written relative to the site root (as before); pages live one level down.
        m = re.match(r"blog\.html\?p=([\w-]+)(#.*)?$", u)
        if m:
            return f"{m.group(1)}.html{m.group(2) or ''}"
        if re.match(r"([a-z][a-z0-9+.-]*:|//|/|#|\.\./)", u, flags=re.I) or not u:
            return u
        return "../" + u

    url = f"{SITE}/blog/{post['id']}.html"
    description = post["summary"] or BLOG_DESCRIPTION
    content = Markdown(fix_url).render(post["body"])

    def nav_link(p, label):
        if not p:
            return "<span></span>"
        return f'<a href="{p["id"]}.html"><span>{label}</span>{esc(p["title"])}</a>'

    ld = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": post["title"],
        "description": description,
        "datePublished": post["date"].isoformat(),
        "dateModified": post["updated"].isoformat(),
        "author": {"@type": "Person", "name": AUTHOR, "url": SITE + "/"},
        "mainEntityOfPage": url,
        "inLanguage": "ja",
    }
    ld_json = json.dumps(ld, ensure_ascii=False).replace("<", "\\u003c")
    extra = (
        f'  <meta property="article:published_time" content="{post["date"].isoformat()}">\n'
        f'  <meta property="article:modified_time" content="{post["updated"].isoformat()}">\n'
        f'  <script type="application/ld+json">{ld_json}</script>\n'
    )
    body = f"""      <header class="album-head">
        <a class="back-link" href="../blog.html">← All posts</a>
        <h1>{esc(post['title'])}</h1>
        <p class="album-meta">{time_tag(post['date'])}{tags_html(post)}</p>
      </header>
      <article class="post-body">
{content}
      </article>
      <nav class="album-nav">{nav_link(newer, '← Newer')}{nav_link(older, 'Older →')}</nav>"""
    return page(
        prefix="../",
        title=f"{post['title']} | {AUTHOR}",
        description=description,
        url=url,
        og_type="article",
        body=body,
        extra_head=extra,
    )


def build_list(posts):
    if posts:
        items = "\n".join(
            f'        <li><a href="blog/{p["id"]}.html">{time_tag(p["date"])}<h2>{esc(p["title"])}</h2>'
            + (f"<p>{esc(p['summary'])}</p>" if p["summary"] else "")
            + (f'<div class="tags">{tags_html(p)}</div>' if p["tags"] else "")
            + "</a></li>"
            for p in posts
        )
        listing = f'      <ul class="post-list">\n{items}\n      </ul>'
    else:
        listing = '      <p class="muted post-empty">No posts yet — coming soon.</p>'
    # Old links looked like blog.html?p=<id>; send them to the new page.
    redirect = (
        "  <script>\n"
        '    (function () {\n'
        '      var p = new URLSearchParams(location.search).get("p");\n'
        '      if (p && /^[\\w-]+$/.test(p)) location.replace("blog/" + p + ".html");\n'
        "    })();\n"
        "  </script>\n"
    )
    body = f"""      <header class="album-head">
        <a class="back-link" href="index.html">← Home</a>
        <h1>Blog (JP)</h1>
      </header>
{listing}"""
    return page(
        prefix="",
        title=f"Blog (JP) | {AUTHOR}",
        description=BLOG_DESCRIPTION,
        url=f"{SITE}/blog.html",
        og_type="website",
        body=body,
        extra_head=redirect,
    )


def update_sitemap(posts):
    path = ROOT / "sitemap.xml"
    old = path.read_text(encoding="utf-8") if path.exists() else (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url><loc>{SITE}/</loc></url>\n</urlset>\n"
    )
    lines = old.splitlines()
    keep = [l for l in lines if not re.search(r"<loc>[^<]*/blog(\.html|/)", l)]
    latest = max((p["updated"] for p in posts), default=datetime.date.today())
    blog = [f"  <url><loc>{SITE}/blog.html</loc><lastmod>{latest.isoformat()}</lastmod></url>"]
    blog += [
        f"  <url><loc>{SITE}/blog/{p['id']}.html</loc><lastmod>{p['updated'].isoformat()}</lastmod></url>"
        for p in posts
    ]
    # Put the blog entries right after the home page entry.
    at = next((k + 1 for k, l in enumerate(keep) if f"<loc>{SITE}/</loc>" in l), len(keep) - 1)
    path.write_text("\n".join(keep[:at] + blog + keep[at:]) + "\n", encoding="utf-8")


def main():
    posts = [parse_post(p) for p in sorted(POSTS_DIR.glob("*.md"))]
    drafts = [p["id"] for p in posts if p["draft"]]
    posts = sorted((p for p in posts if not p["draft"]), key=lambda p: p["order"], reverse=True)

    OUT_DIR.mkdir(exist_ok=True)
    wanted = {f"{p['id']}.html" for p in posts}
    for f in OUT_DIR.glob("*.html"):  # remove pages of deleted / drafted posts
        if f.name not in wanted:
            f.unlink()
    for k, post in enumerate(posts):
        newer = posts[k - 1] if k > 0 else None
        older = posts[k + 1] if k + 1 < len(posts) else None
        (OUT_DIR / f"{post['id']}.html").write_text(build_post(post, newer, older), encoding="utf-8")
    (ROOT / "blog.html").write_text(build_list(posts), encoding="utf-8")
    update_sitemap(posts)

    for p in posts:
        print(f"  blog/{p['id']}.html  {p['date']}  {p['title']}")
    if drafts:
        print("  skipped drafts:", ", ".join(drafts))
    print(f"Built {len(posts)} post(s), blog.html and sitemap.xml")


if __name__ == "__main__":
    main()
