#!/usr/bin/env python3
"""Check the root site: sitemap.xml, index.html, 404.html and robots.txt.

  python3 tools/check.py          the files in this checkout
  python3 tools/check.py --live   also the published site: the four files are the same as here, every
                                  address in the sitemap and on the 404 page is a live page, and the
                                  log's published projects are all here

Standard library only. Prints each fault and exits 1 if there is any.
"""
import argparse
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urljoin, urlsplit

ROOT = Path(__file__).resolve().parent.parent
SITE = 'https://h0bb3.github.io/'
NS = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
COUNTER = 'https://h0bb3.goatcounter.com/count'
COUNT_JS = 'https://gc.zgo.at/count.js'
FILES = ('sitemap.xml', 'index.html', '404.html', 'robots.txt')
DOCS = ('README.md', 'AGENTS.md')  # served too, so they may not name other hosts either
PROJECTS = 'https://raw.githubusercontent.com/h0bb3/log/main/docs/_data/projects.yml'
NOT_ON_404 = {SITE + 'armada/'}  # published projects left out of the 404 page on purpose: Armada Fleet stands for both
SITEMAPS = [SITE + 'sitemap.xml', SITE + 'log/sitemap.xml']

# Every host the files may name. An allow list, so that a private host is caught without being named here.
LINK_HOSTS = {'h0bb3.github.io', 'corecad.vibedit.app', 'dust.vibedit.app'}
HOSTS = LINK_HOSTS | {'h0bb3.goatcounter.com', 'gc.zgo.at', 'www.w3.org', 'www.sitemaps.org'}
# Unpublished, closed down or moved: see AGENTS.md.
BANNED_WORDS = ('cliffwing', 'wingsuit', 'neonsyntax')
MOVED = (SITE + 'corecad/',)


class Page(HTMLParser):
    """The tags of a page with their attributes, and the text of its scripts."""

    def __init__(self, text):
        super().__init__()
        self.tags, self.scripts, self._script = [], [], False
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag == 'script':
            self._script = True
            self.scripts.append('')

    def handle_endtag(self, tag):
        if tag == 'script':
            self._script = False

    def handle_data(self, data):
        if self._script:
            self.scripts[-1] += data

    def all(self, tag):
        return [a for t, a in self.tags if t == tag]

    def hrefs(self):
        return [a.get('href') for a in self.all('a')]

    def robots(self):
        """The robots directives, in lower case."""
        found = ','.join(a.get('content') or '' for a in self.all('meta') if (a.get('name') or '').lower() == 'robots')
        return {x.strip() for x in found.lower().split(',')}

    def canonical(self):
        return [a.get('href') or '' for a in self.all('link') if 'canonical' in (a.get('rel') or '').lower().split()]

    def code(self):
        """The scripts without the lines that are comments."""
        return re.sub(r'(?m)^\s*//.*$', '', '\n'.join(self.scripts))


def link_faults(url):
    """What is wrong with an absolute address that a visitor or a search engine is sent to."""
    try:
        u = urlsplit(url)
        port = u.port
    except ValueError as e:
        return [f'{url}: not a valid address ({e})']
    faults = []
    if u.scheme != 'https':
        faults.append(f'{url}: not https')
    if u.hostname not in LINK_HOSTS or port or u.username is not None:
        faults.append(f'{url}: not one of the public hosts {sorted(LINK_HOSTS)}')
    if re.search(r'[^!-~]', url):
        faults.append(f'{url!r}: has white space or a letter that must be percent-encoded')
    if any(url.startswith(m) or url == m.rstrip('/') for m in MOVED):
        faults.append(f'{url}: has moved, link to the new address')
    return faults


def check_sitemap(text):
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        return [f'not well-formed XML: {e}'], []
    faults = []
    if root.tag != NS + 'urlset':
        faults.append(f'the root element is {root.tag}, not urlset')
    locs = []
    for url in root:
        found = url.findall(NS + 'loc') if url.tag == NS + 'url' else []
        if len(found) != 1 or not (found[0].text or '').strip():
            faults.append(f'an entry ({url.tag}) is not a url with one loc')
            continue
        locs.append(found[0].text.strip())
    if not locs:
        faults.append('no addresses')
    for loc in sorted({x for x in locs if locs.count(x) > 1}):
        faults.append(f'{loc}: listed more than once')
    good = []
    for loc in locs:
        wrong = link_faults(loc)
        if not loc.startswith(SITE):
            wrong.append(f'{loc}: not under {SITE}')
        elif loc == SITE:
            wrong.append(f'{loc}: the root only redirects (noindex)')
        if '?' in loc or '#' in loc:
            wrong.append(f'{loc}: has a query or a fragment')
        faults += wrong
        if not wrong:
            good.append(loc)
    return faults, good


def check_index(text):
    page, faults = Page(text), []
    refresh = [a.get('content', '') for a in page.all('meta') if (a.get('http-equiv') or '').lower() == 'refresh']
    if refresh != ['0; url=/log/']:
        faults.append(f'the meta refresh to /log/ is missing or changed: {refresh}')
    if page.canonical() != [SITE + 'log/']:
        faults.append(f'canonical is {page.canonical()}, not the log')
    if 'noindex' not in page.robots():
        faults.append('noindex is missing')
    code = page.code()
    count, go = code.find(f"navigator.sendBeacon('{COUNTER}?p=%2F&"), code.find("location.replace('/log/'")
    if count < 0:
        faults.append('the GoatCounter beacon is missing or changed')
    if go < 0:
        faults.append('the script redirect to /log/ is missing or changed')
    if 0 <= go < count:
        faults.append('the redirect comes before the count')
    if '/log/' not in page.hrefs():
        faults.append('no plain link to /log/')
    return faults


def check_404(text):
    page, faults = Page(text), []
    if 'noindex' not in page.robots():
        faults.append('noindex is missing')
    if not re.search(r"window\.goatcounter = \{ path: function \(p\) \{ return '/404' \+ p; \} \}", page.code()):
        faults.append('window.goatcounter with the /404 path is missing or changed')
    if not any(a.get('src') == COUNT_JS and a.get('data-goatcounter') == COUNTER for a in page.all('script')):
        faults.append('the GoatCounter script tag is missing or changed')
    links = []
    for href in page.hrefs():
        # the page is served at any depth, so a plain relative link would lead somewhere else
        if not href or not re.match(r'/(?!/)|https://', href):
            faults.append(f'href {href!r}: must start with / or https://')
            continue
        url = SITE + href[1:] if href[0] == '/' else href
        wrong = link_faults(url)
        faults += wrong
        if not wrong:
            links.append(url)
    for url in sorted({x for x in links if links.count(x) > 1}):
        faults.append(f'{url}: linked more than once')
    if SITE + 'log/' not in links:
        faults.append('no link to the log')
    return faults, links


def check_robots(text):
    lines = [x.split('#')[0].strip() for x in text.splitlines()]
    fields = [tuple(p.strip() for p in x.split(':', 1)) for x in lines if ':' in x]
    faults = []
    maps = [v for k, v in fields if k.lower() == 'sitemap']
    if sorted(maps) != sorted(SITEMAPS):
        faults.append(f'sitemaps are {maps}, not {SITEMAPS}')
    if ('User-agent', '*') not in fields:
        faults.append('no "User-agent: *"')
    if any(k.lower() == 'disallow' and v for k, v in fields):
        faults.append('something is disallowed')
    return faults


def check_hosts(text):
    """Addresses to other hosts than HOSTS, and names and numbers of a private network. A host named in plain
    text, without // before it, is only found when it looks private: a file name looks like any other host."""
    named = re.findall(r"""(?:\b[a-z][a-z0-9+.-]*:|["'(=]\s*)//(?:[^\s/@"'<>]*@)?([a-z0-9.-]+)""", text, re.I)
    private = re.findall(r'\b(?:10|127|192\.168|172\.(?:1[6-9]|2\d|3[01])|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))(?:\.\d{1,3}){2,3}\b'
                         r'|\blocalhost\b|\b[a-z0-9.-]+\.(?:local|lan|internal|home\.arpa|ts\.net)\b', text, re.I)
    return [f'names the host {h}, which is not in HOSTS'
            for h in sorted({h.lower().rstrip('.') for h in named + private} - HOSTS)]


def check_leaks(text):
    return [f'names {w}' for w in BANNED_WORDS if w in text.lower()] + check_hosts(text)


def check_files(read):
    """Faults as 'file: fault', and the addresses to try live."""
    text = {name: read(name) for name in FILES}
    sitemap, locs = check_sitemap(text['sitemap.xml'])
    lost, links = check_404(text['404.html'])
    found = {'sitemap.xml': sitemap, 'index.html': check_index(text['index.html']), '404.html': lost,
             'robots.txt': check_robots(text['robots.txt'])}
    faults = [f'{name}: {fault}' for name in FILES for fault in found[name] + check_leaks(text[name])]
    faults += [f'{name}: {fault}' for name in DOCS for fault in check_hosts(read(name))]
    return faults, locs, links


def published_projects(text):
    """The addresses in the log's projects.yml, without entries that have published: false."""
    urls = []
    for entry in re.split(r'(?m)^- ', text)[1:]:
        url = re.search(r'''(?m)^(?:  )?url:\s*["']?([^\s"'#]+)''', entry)
        if url and not re.search(r'(?mi)^(?:  )?published:\s*false\b', entry):
            urls.append(url.group(1))
    return urls


def check_projects(text, locs, links):
    urls, faults = published_projects(text), []
    if not urls:
        return [f'{PROJECTS}: no published projects found, has its form changed?']
    for url in urls:
        if url.startswith(SITE) and url not in locs:
            faults.append(f'sitemap.xml: the published project {url} is missing')
        if url not in links and url not in NOT_ON_404:
            faults.append(f'404.html: the published project {url} is missing')
    return faults


def get(url, tries=3):
    """Status, final address, body and headers. A dropped connection or a 5xx is tried again."""
    req = urllib.request.Request(url, headers={'User-Agent': 'root-site-check', 'Cache-Control': 'no-cache'})
    for left in range(tries - 1, -1, -1):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, r.url, r.read(), r.headers
        except urllib.error.HTTPError as e:
            if e.code < 500 or not left:
                return e.code, e.url, e.read(), e.headers
        except (OSError, HTTPException) as e:
            if not left:
                return 0, url, str(e).encode(), {}
        time.sleep(2)


def page_faults(url, status, final, body, headers):
    """What is wrong with the answer from an address that is listed or linked."""
    if status != 200:
        return [f'{url}: {status or body.decode()}']
    if final != url:
        return [f'{url}: redirects to {final}, link there instead']
    kind = (headers.get('Content-Type') or '').split(';')[0].strip().lower()
    if kind != 'text/html':
        return [f'{url}: is {kind or "of no type"}, not a page']
    page, faults = Page(body.decode('utf-8', 'replace')), []
    for href in page.canonical():
        try:
            same = urljoin(url, href) == url
        except ValueError:
            same = False
        if not same:
            faults.append(f'{url}: its canonical address is {href!r}')
    if any((a.get('http-equiv') or '').lower() == 'refresh' for a in page.all('meta')):
        faults.append(f'{url}: a meta refresh sends the visitor on')
    header = ','.join(headers.get_all('X-Robots-Tag') or []).lower()
    if page.robots() & {'noindex', 'none'} or re.search(r'(?<!max-image-preview:)\b(noindex|none)\b', re.sub(r'\s', '', header)):
        faults.append(f'{url}: noindex')
    return faults


def check_live(locs, links):
    faults = []
    # The root answers 200 itself: its redirect to /log/ is in the page (meta refresh and script), which is index.html.
    for path, name, want in (('', 'index.html', 200), ('404.html', '404.html', 200), ('robots.txt', 'robots.txt', 200),
                             ('sitemap.xml', 'sitemap.xml', 200), ('no-such-page/at/all', '404.html', 404)):
        status, _, body, _ = get(SITE + path)
        if status != want:
            faults.append(f'{SITE}{path}: {status or body.decode()}, not {want}')
        elif body != (ROOT / name).read_bytes():
            faults.append(f'{SITE}{path}: not the same as {name} here (Pages may not have published yet)')
    for url in dict.fromkeys(locs + links):
        answer = get(url)
        print(f'  {answer[0] or "---"} {url}')
        faults += page_faults(url, *answer)
    status, _, body, _ = get(PROJECTS)
    if status == 200:
        faults += check_projects(body.decode('utf-8', 'replace'), locs, links)
    else:
        faults.append(f'{PROJECTS}: {status or body.decode()}')
    return faults


def main():
    p = argparse.ArgumentParser(description='Check the root site of h0bb3.github.io.')
    p.add_argument('--live', action='store_true', help='also check the published site over HTTPS')
    live = p.parse_args().live
    faults, locs, links = check_files(lambda name: (ROOT / name).read_text(encoding='utf-8'))
    if live:
        faults += check_live(locs, links)
    for fault in faults:
        print('FAULT', fault)
    count = len(set(locs + links))
    print(f'faults: {len(faults)}' if faults else f'ok: {len(FILES)} files, {count} addresses' + (' live' if live else ''))
    return 1 if faults else 0


if __name__ == '__main__':
    sys.exit(main())
