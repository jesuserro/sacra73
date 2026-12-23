# SPDX-License-Identifier: Apache-2.0
"""Verify the public candidate against released bytes, without printing text."""

import gzip
import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from verify_indexes import Tree

WEB = Path(__file__).resolve().parents[1]
PROFILE = json.loads((WEB / 'profiles.json').read_bytes())['public']
EXTERNAL = {
    'mailto:hello@jesuserro.com',
    'https://www.aepd.es/',
    'https://commission.europa.eu/law/law-topic/data-protection/international-dimension-data-protection/adequacy-decisions_en',
    'https://vercel.com/legal/privacy-notice',
    'https://vercel.com/docs/security/compliance',
    'https://neon.com/security',
    'https://ebible.org/eng-web-c/copyright.htm',
    'https://github.com/jesuserro/sacra73/releases/tag/v0.3.0',
    'https://github.com/jesuserro/sacra73/releases/tag/v0.6.19',
    'https://github.com/jesuserro/sacra73/releases/tag/v0.1.1',
    'https://creativecommons.org/licenses/by/4.0/',
    'https://creativecommons.org/publicdomain/zero/1.0/',
    'https://emendatio.reverdin.eu/es/bibles/es-torres-amat-1884/',
    'https://github.com/jesuserro/sacra73/releases/tag/v0.8.0',
}
RELEASES = 'https://github.com/jesuserro/sacra73/releases/download/'
# Home-only download links: stable slug -> immutable published release asset.
DOWNLOADS = {
    'torres-amat-es': 'v0.8.0/torres-amat-public.json.gz',
    'torres-amat-es-manifest': 'v0.8.0/torres-amat-public-manifest.json',
    'torres-amat-es-notice': 'v0.8.0/NOTICE.txt',
    'torres-amat-es-sha256sums': 'v0.8.0/SHA256SUMS',
    'webc-en': 'v0.3.0/webc.json.gz',
    'webc-en-manifest': 'v0.3.0/manifest.json',
    'webc-en-notice': 'v0.3.0/NOTICE.txt',
    'webc-en-sha256sums': 'v0.3.0/SHA256SUMS',
    'reference-outline-es': 'v0.6.19/reference-outline.json',
    'reference-outline-es-sha256sums': 'v0.6.19/v0.6.19-reference-SHA256SUMS',
}
GZIPPED = {'S73_PUBLIC_WEBC', 'S73_PUBLIC_TORRES'}


def pinned(name):
    raw = Path(os.environ[name]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PROFILE['sha256'][name], name
    return json.loads(gzip.decompress(raw) if name in GZIPPED else raw)


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.links = []
        self.scripts = []
        self.units = []
        self.chapters = []
        self.capture = None
        self.book_order = []
        self.meta = {}
        self.csp = None
        self.downloads = []
        self.feed(path.read_text(encoding='utf-8'))

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        assert tag not in {'iframe', 'object', 'embed', 'img'}
        assert not any(key.startswith('on') for key in attrs)
        assert 'srcset' not in attrs
        identifier = attrs.get('id')
        if identifier:
            assert identifier not in self.ids, identifier
            self.ids.add(identifier)
        if tag == 'html':
            assert attrs == {'lang': 'es', 'data-s73-mode': 'public'}
        if tag == 'meta' and 'name' in attrs:
            self.meta[attrs['name']] = attrs['content']
        if tag == 'meta' and attrs.get('http-equiv') == 'Content-Security-Policy':
            self.csp = attrs['content']
        if tag == 'script':
            assert attrs in ({'src': '/home-search.js', 'defer': None}, {'src': '/analytics.js', 'defer': None})
            self.scripts.append(attrs['src'])
        if tag == 'link':
            assert attrs.get('rel') == 'stylesheet'
        if 'data-s73-download' in attrs:
            assert tag == 'a' and set(attrs) == {'href', 'data-s73-download'}, attrs
            self.downloads.append((attrs['data-s73-download'], attrs['href']))
        for key in ('href', 'src', 'action', 'poster', 'formaction'):
            if key in attrs:
                download = attrs[key].startswith(RELEASES) and attrs[key].removeprefix(RELEASES) in DOWNLOADS.values()
                if not download:
                    self.links.append(attrs[key])
                assert not urlsplit(attrs[key]).netloc or (tag == 'a' and (attrs[key] in EXTERNAL or download))
        if tag == 'li' and 'data-book' in attrs and 'data-index-node' not in attrs:
            self.book_order.append(attrs['data-book'])
        cls = attrs.get('class')
        if cls == 'chapter':
            self.chapters.append(identifier)
        if tag == 'p' and cls in {'structural', 'verse'}:
            self.units.append({'locator': identifier, 'wording': '', 'label': '', 'kind': '', 'class': cls})
        if self.units and cls in {'wording', 'verse-number'}:
            self.capture = 'wording' if cls == 'wording' else 'label'
        if tag == 'small' and self.units and self.units[-1]['class'] == 'structural':
            self.capture = 'kind'

    def handle_endtag(self, tag):
        if tag in {'small', 'span', 'a', 'p'}:
            self.capture = None

    def handle_data(self, data):
        if self.capture:
            self.units[-1][self.capture] += data


def main():
    root = Path(os.environ['S73_TEST_SITE'])
    source = pinned('S73_PUBLIC_WEBC')
    manifest = pinned('S73_PUBLIC_MANIFEST')
    reference = pinned('S73_PUBLIC_REFERENCE')
    torres = pinned('S73_PUBLIC_TORRES')
    torres_manifest = pinned('S73_PUBLIC_TORRES_MANIFEST')
    assert manifest['artifacts']['webc.json.gz']['sha256'] == PROFILE['sha256']['S73_PUBLIC_WEBC']
    assert torres_manifest['artifacts']['torres-amat-public.json.gz']['sha256'] == PROFILE['sha256']['S73_PUBLIC_TORRES']
    assert torres['schema'] == 's73-torres-public/1' and torres['edition']['licence'] == 'CC0-1.0'
    assert torres['source']['sha256'] == torres_manifest['source']['sha256'] == (
        'b4ec5390bdb35378ca79c343876f22b81022942ee98bcca56e59bd9e74d8f78a')
    catalogue = dict((code, (en, es)) for code, en, es in (
        line.split('\t') for line in (WEB.parent / 'src/sacra73/books.tsv').read_text().splitlines()))
    canon = [row['id'].split('.')[-1].upper() for row in reference if row['parent'] is None]
    books = defaultdict(lambda: defaultdict(list))
    locators = {}
    for unit in source['native_units']:
        books[unit['book']][unit['chapter']].append(unit)
        locators[unit['locator']] = unit
    assert len(books) == len(canon) == 73 and set(books) == set(canon)
    assert len(locators) == 35547
    assert sum(map(len, books.values())) == 1328
    counts = Counter(unit['unit_type'] for unit in locators.values())
    assert counts['numbered-verse'] == 35408 and sum(counts.values()) == 35547
    numbered = [unit for unit in locators.values() if unit['unit_type'] == 'numbered-verse']
    assert sum(unit['wording'] == '' for unit in numbered) == 29
    assert sum('-' in unit['label'] for unit in numbered) == 5
    torres_books = {book['code']: book for book in torres['books']}
    assert len(torres['books']) == len(torres_books) == 73 and set(torres_books) == set(canon)
    assert all(book['native'] == {'EST': 'ESG', 'DAN': 'DAG'}.get(code, code) for code, book in torres_books.items())
    torres_chapters = [ch for book in torres['books'] for ch in book['chapters']]
    torres_verses = [verse for ch in torres_chapters for verse in ch['verses']]
    assert len(torres_chapters) == 1334 and len(torres_verses) == 35807
    assert all(wording for _, wording in torres_verses)
    assert PROFILE['witness_counts'] == {'torres': [1334, 35807, 0], 'webc': [1328, 35408, 139]}
    paths = {'index.html', 'read/index.html', 'deep/index.html', 'home-search.js', 'analytics.js', 'version.json'}
    for edition in ('torres', 'webc'):
        paths.update({f'search/{edition}/index.json', f'search/{edition}/text.json'})
        paths.update(f'read/{edition}/{code.lower()}/index.html' for code in canon)
    files = {str(path.relative_to(root)) for path in root.rglob('*') if path.is_file()}
    styles = {path for path in files if re.fullmatch(r'_astro/Study\.[\w-]+\.css', path)}
    assert len(styles) == 1 and files == paths | styles, sorted(files ^ (paths | styles))
    assert not any(path.is_symlink() for path in root.rglob('*'))
    assert (root / 'home-search.js').read_bytes() == (WEB / 'public/home-search.js').read_bytes()
    assert (root / 'analytics.js').read_bytes() == (WEB / 'src/public-site/assets/analytics.js').read_bytes()
    pages = {}
    forbidden = ('Vista privada', 'MUESTRA SINTÉTICA', '[SINTÉTICO]', 'iiif', 'archive.org', 'scarica',
                 '/deep/torres/', '/deep/webc/', '/indice-profundo/', '/explore/', '/home/', str(Path('.local') / 'share'), str(Path('/nix') / 'store'), 'S73_DEEP_', 'S73_PAYLOAD')
    for path in files:
        raw = (root / path).read_text(encoding='utf-8')
        assert not any(marker in raw for marker in forbidden), path
        if path.endswith('.html'):
            page = pages['/' + path.removesuffix('index.html')] = Page(root / path)
            assert page.meta['robots'] == 'index, follow' and page.meta['s73-build'] == 'public'
            assert set(page.links) >= EXTERNAL, path
            assert 'Sin afiliación ni respaldo oficial de la Iglesia.' in raw
            assert 'Sacra73 no presenta una traducción nueva.' in raw
            assert page.scripts == ['/analytics.js'] + (['/home-search.js'] if path == 'index.html' else [])
            assert page.meta['referrer'] == 'no-referrer'
            assert page.csp == ("default-src 'none'; style-src 'self' 'unsafe-inline'; base-uri 'none'; form-action 'none'"
                                "; script-src 'self' https://analytics.jesuserro.com; connect-src 'self' https://analytics.jesuserro.com")
    assert len(pages) == PROFILE['pages'] == 149
    expected_downloads = [(slug, RELEASES + asset) for slug, asset in DOWNLOADS.items()]
    assert sorted(pages['/'].downloads) == sorted(expected_downloads), pages['/'].downloads
    assert len({slug for slug, _ in pages['/'].downloads}) == len(DOWNLOADS)
    assert all(not page.downloads for url, page in pages.items() if url != '/')
    # Primary downloads are the assets whose digests the build pins (WEBC via its manifest above).
    assert torres_manifest['artifacts']['torres-amat-public.json.gz']['url'] == RELEASES + DOWNLOADS['torres-amat-es']
    sums = (WEB.parent / 'releases/v0.6.19-reference-SHA256SUMS').read_text().splitlines()
    assert f"{PROFILE['sha256']['S73_PUBLIC_REFERENCE']}  reference-outline.json" in sums
    home = (root / 'index.html').read_text(encoding='utf-8')
    for licence in ('Licencia: CC0 1.0.',
                    'Licencia: texto de dominio público, sin cambios (World English Bible es una marca de eBible.org); metadatos factuales CC0 1.0.',
                    'Licencia: estructura original CC BY 4.0; metadatos factuales CC0 1.0.'):
        assert home.count(licence) == 1, licence
    assert home.count(RELEASES) == len(DOWNLOADS)
    assert pages['/read/'].book_order == canon
    for url, page in pages.items():
        for link in page.links:
            if link in EXTERNAL:
                continue
            parsed = urlsplit(link)
            assert not parsed.scheme and not parsed.netloc
            target = parsed.path or url
            if target in pages:
                assert not parsed.fragment or parsed.fragment in pages[target].ids, (url, link)
            else:
                assert target.lstrip('/') in files and not parsed.fragment, (url, link)
    def check_edition(edition, chapters_of):
        search_index = json.loads((root / f'search/{edition}/index.json').read_bytes())
        search_text = json.loads((root / f'search/{edition}/text.json').read_bytes())
        assert len(search_index) == len(search_text) == 73
        expected_index, expected_text = [], []
        for code in canon:
            url = f'/read/{edition}/{code.lower()}/'
            page = pages[url]
            native, units_by_chapter = chapters_of(code)
            en, es = catalogue[code]
            chapters, text, expected_units = [], [], []
            for label, units in units_by_chapter:
                verses = [unit for unit in units if unit['unit_type'] == 'numbered-verse']
                chapters.append({'label': label, 'anchor': 'chapter-' + label,
                                 'verses': [[unit['label'], unit['locator']] for unit in verses]})
                text.append([unit['wording'] for unit in verses])
                for unit in units:
                    verse = unit['unit_type'] == 'numbered-verse'
                    expected_units.append({'locator': unit['locator'], 'wording': unit['wording'],
                                           'label': unit['label'] if verse else '',
                                           'kind': '' if verse else unit['unit_type'] + ' · ' + unit['marker'],
                                           'class': 'verse' if verse else 'structural'})
            assert page.chapters == [ch['anchor'] for ch in chapters], (edition, code)
            assert len(page.units) == len(expected_units), (edition, code)
            for actual, expected in zip(page.units, expected_units, strict=True):
                assert actual == expected, (edition, code, expected['locator'])
            other = 'webc' if edition == 'torres' else 'torres'
            assert f'/read/{other}/{code.lower()}/' in page.links, (edition, code)
            expected_index.append({'code': code, 'en': en, 'es': es, 'native': native, 'url': url, 'chapters': chapters})
            expected_text.append(text)
        assert search_index == expected_index, f'{edition} search locators or factual metadata differ'
        assert search_text == expected_text, f'{edition} search wording differs'
        return sum(len(page.units) for url, page in pages.items() if url.startswith(f'/read/{edition}/'))

    def webc_chapters(code):
        return next(iter(books[code].values()))[0]['native_book'], list(books[code].items())

    def torres_chapters_of(code):
        book = torres_books[code]
        return book['native'], [(ch['label'], [
            {'unit_type': 'numbered-verse', 'label': label, 'wording': wording, 'marker': '',
             'locator': f"{book['native']}.{ch['label']}.{label}"} for label, wording in ch['verses']])
            for ch in book['chapters']]

    assert check_edition('webc', webc_chapters) == 35547
    assert check_edition('torres', torres_chapters_of) == 35807
    tree = Tree(root / 'deep/index.html').nodes
    assert list(tree) == [row['id'] for row in reference] and len(tree) == 3401
    parents = {row['parent'] for row in reference}
    for row in reference:
        node = tree[row['id']]
        start, end = row['native_locators'][0], row['native_locators'][-1]
        assert all(locator in locators for locator in row['native_locators'])
        def cite(locator):
            unit = locators[locator]
            return f"{unit['chapter']}:{unit['label']}" if unit['label'] else f"Cap. {unit['chapter']} · encabezado / heading"
        assert node['parent'] == row['parent'] and node['title'] == row['titles']['es']
        assert node['details'] == (row['id'] in parents)
        assert node['level'] == (tree[row['parent']]['level'] + 1 if row['parent'] else 1)
        assert node['href'] == f"/read/webc/{locators[start]['book'].lower()}/#{start}"
        assert node['range'] == (cite(start) if start == end else f'{cite(start)}–{cite(end)}')
    assert max(node['level'] for node in tree.values()) == 4
    preview = json.loads((root / 'version.json').read_bytes())
    expected_preview = {'commit': os.environ['S73_PREVIEW_COMMIT'], 'build_id': os.environ['S73_PREVIEW_BUILD_ID']} if 'S73_PREVIEW_COMMIT' in os.environ else None
    assert preview == {'schema': 's73-preview-identity/1', 'preview': expected_preview}
    assert pages['/'].meta.get('s73-preview') == (' '.join(expected_preview.values()) if expected_preview else None)
    print(f'{len(files)} allowlisted files; 149 pages; {len(DOWNLOADS)} pinned release download links on the home page only; Torres Amat 73 books, 1334 chapters, 35807 numbered units and WEBC 73 books, 1328 chapters, 35408 numbered + 139 structural units in exact source order; 3401 canonical nodes with WEBC links, exact search assets, all links and preview identity verified.')


if __name__ == '__main__':
    main()
