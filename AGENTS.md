# AGENTS.md — h0bb3/h0bb3.github.io

The root of https://h0bb3.github.io/. It owns the host's `robots.txt`, `sitemap.xml` and `404.html`, and its `index.html` sends visitors on to the log. The projects are separate repos that GitHub Pages serves under their own paths.

## Publishing

- **Merge and push without asking:** the user's own public site. The agent that does the work tests it, has it reviewed, pushes to `main` (GitHub Pages publishes from there) and checks the published site. The user looks afterwards.
- **Review first:** by an agent of another model family than the builder's, at least as strong. A visible change to `404.html` is looked at in 390 px and 1440 px. Corrections of its findings are reviewed again before the work counts as done.
- **After the push:** when Pages has built, `python3 tools/check.py --live` must be green. Browsers and caches may hold the old files for ten minutes.
- **Always needs the user's yes:** posts or mail in the user's name, deleting, rewriting history, making something private public, and changing these rules.

## Facts and decisions

- **Everything here is public.** `.nojekyll` makes Pages serve every file as it is, this one and `tools/` too. Name no private hosts or projects, not even in a list of what is forbidden: `tools/check.py` has a list of the allowed hosts instead.
- **`sitemap.xml` is written by hand** and lists only live pages on `https://h0bb3.github.io/`: a sitemap may only name its own host, so CoreCAD and Dust Protocol (`*.vibedit.app`) are not in it. The log has its own sitemap, named in `robots.txt`. The root is left out, since it only redirects and is `noindex`.
- **`/corecad/` is not listed (decided 2026-12-29, t1479).** CoreCAD moved to `https://corecad.vibedit.app/`. The old address still answers 200, but its canonical is the new one and a script sends the browser there, unless that browser still has work saved at the old address. So it must stay up (it belongs to the CoreCAD repo), and nothing here links to it.
- **Not listed, on purpose:** Cliffwing (unpublished until the user asks for it, see `AGENTS.md` in `h0bb3/log`), NeonSyntax (closed down), and Pages sites that are not among the current projects (`BangleApps`, `crypto-poetry-dapp`, `s4rdm3x`, `tictactoe_react`).
- **`404.html` has the most important projects, not all.** The published list is `docs/_data/projects.yml` in `h0bb3/log`. When a project is published, moved or taken down there, update `sitemap.xml` and `404.html` here. Pages serves the 404 page at any depth, so its links start with `/` or `https://`.
- **Counting:** `index.html` counts the visit with a beacon before it redirects, or the referrer would be lost. `404.html` counts as `/404/<path>`. Leave both, `googlef5ad04c3f3a5376e.html` (Search Console) and `.nojekyll` alone.
- **Colours** are the log's Tokyo Night. `.dim` is the log's `--muted` (`#8f96c0`): the older `#565f89` was too faint to read (2.8:1).

## Checks

- `python3 tools/check.py`: the files here (Python 3 standard library only). Run it before every commit.
- `python3 tools/check.py --live`: also that the published files are the same as these, that a missing address gives the 404 page, that every address in the sitemap and on the 404 page is an HTML page that answers 200 without an HTTP redirect or a meta refresh (a redirect by script is not seen), names no other canonical and is not `noindex`, and that the published projects in the log's `projects.yml` are here: those on this host in the sitemap, and all of them on the 404 page except `NOT_ON_404`. Live pages that are not in `projects.yml` (BoardLab, Deform Lab, Vesper, `meadow.html`) have no such guard.
- The host check covers this file and `README.md` too. It finds addresses with `//`, and names and numbers of a private network. Another host named in plain text has to be caught by the reader.
- A link to a new host fails until the host is added to `LINK_HOSTS`.
