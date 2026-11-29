// Renders one post (blog.html?p=<id>) or, without ?p, the list of all posts.
(() => {
  const root = document.getElementById("blog-root");
  const titleEl = document.getElementById("blog-title");
  const metaEl = document.getElementById("blog-meta");
  const backEl = document.getElementById("blog-back");
  const esc = (t) => String(t).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
  const tags = (p) => (p.tags || []).map((t) => `<span class="tag">${esc(t)}</span>`).join("");

  const id = new URLSearchParams(location.search).get("p");
  const index = POSTS.findIndex((p) => p.id === id);

  // List of posts
  if (index === -1) {
    root.innerHTML = POSTS.length
      ? '<ul class="post-list">' +
        POSTS.map((p) =>
          `<li><a href="blog.html?p=${encodeURIComponent(p.id)}">` +
          `<time>${esc(p.date)}</time><h2>${esc(p.title)}</h2>` +
          (p.summary ? `<p>${esc(p.summary)}</p>` : "") +
          (p.tags ? `<div class="tags">${tags(p)}</div>` : "") +
          "</a></li>"
        ).join("") +
        "</ul>"
      : '<p class="muted post-empty">No posts yet — coming soon.</p>';
    return;
  }

  // Single post
  const post = POSTS[index];
  document.title = `${post.title} | Ryosuke Kano`;
  titleEl.textContent = post.title;
  metaEl.innerHTML = `<time>${esc(post.date)}</time>${tags(post)}`;
  backEl.href = "blog.html";
  backEl.textContent = "← All posts";

  const article = document.createElement("article");
  article.className = "post-body";
  article.textContent = "Loading…";
  root.appendChild(article);

  fetch(`posts/${encodeURIComponent(post.id)}.md`)
    .then((r) => {
      if (!r.ok) throw new Error(r.status);
      return r.text();
    })
    .then((md) => {
      article.innerHTML = marked.parse(md);
      // Open outside links in a new tab
      article.querySelectorAll('a[href^="http"]').forEach((a) => {
        a.target = "_blank";
        a.rel = "noopener";
      });
    })
    .catch(() => {
      article.innerHTML = '<p class="muted">Sorry, this post could not be loaded.</p>';
    });

  // Links to the neighbouring posts (POSTS is newest first)
  const newer = POSTS[index - 1];
  const older = POSTS[index + 1];
  const link = (p, label) =>
    p ? `<a href="blog.html?p=${encodeURIComponent(p.id)}"><span>${label}</span>${esc(p.title)}</a>` : "<span></span>";
  root.insertAdjacentHTML("beforeend",
    `<nav class="album-nav">${link(newer, "← Newer")}${link(older, "Older →")}</nav>`);
})();
