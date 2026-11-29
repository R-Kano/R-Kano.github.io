// Blog posts (newest first). Each post's text is a Markdown file at posts/<id>.md.
// To add a post: write posts/<id>.md, then add an entry here.
//   id      — file name without .md (also used in the URL: blog.html?p=<id>)
//   date    — shown as written, e.g. "Nov 28, 2026"
//   title   — post title
//   summary — optional one-line description shown in the list
//   tags    — optional list of short labels
// Images: put them in assets/img/blog/<id>/ and write ![caption](assets/img/blog/<id>/photo.jpg)
//
// Example:
//   {
//     "id": "2026-11-seattle-life",
//     "date": "Nov 28, 2026",
//     "title": "Two months in Seattle",
//     "summary": "Notes from my research stay at the University of Washington.",
//     "tags": ["Research stay"]
//   },
const POSTS = [
  {
    "id": "blog-3",
    "date": "Nov 29, 2026",
    "title": "【英語奮闘記その3】なぜいつまでも英語が聞き取れないのか。日本語と英語の音韻構造の乖離。"
  },
  {
    "id": "blog-2",
    "date": "Nov 29, 2026",
    "title": "【英語奮闘記その2】英語が話せるとはどういうことか。心理言語学から考える発話のメカニズム。"
  },
  {
    "id": "blog-1",
    "date": "Nov 29, 2026",
    "title": "【英語奮闘記その1】英語学習の継続は結局気持ち。自分への言い訳が一番ダサい。"
  }
];
