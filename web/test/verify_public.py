# SPDX-License-Identifier: Apache-2.0
"""Verify the public candidate against released bytes, without printing text."""

import csv
import gzip
import hashlib
import json
import os
import re
import math
import unicodedata
from collections import Counter, defaultdict
from decimal import ROUND_HALF_EVEN, Decimal
from fractions import Fraction
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from verify_indexes import Tree

WEB = Path(__file__).resolve().parents[1]
PROFILE = json.loads((WEB / 'profiles.json').read_bytes())['public']
# Approved Atlas totals, pinned beside the input digests. The checks below recount the site.
COUNTS = PROFILE['atlas_counts']
IDENTITIES = COUNTS['people'] + COUNTS['events'] + COUNTS['places']
PLACES_GEO = json.loads((WEB.parent / 'releases/v0.12.4-places-scope.json').read_bytes())['geography']
OPENBIBLE = json.loads((WEB.parent / 'releases/v0.14.12-openbible-scope.json').read_bytes())
POBLACIONES = json.loads((WEB.parent / 'releases/v0.14.14-openbible-poblaciones-scope.json').read_bytes())
GEO_SCOPE = json.loads((WEB.parent / 'releases/v0.13.2-geography-scope.json').read_bytes())
PRIVACY_LINKS = {
    'mailto:hello@jesuserro.com',
    'https://www.aepd.es/',
    'https://commission.europa.eu/law/law-topic/data-protection/international-dimension-data-protection/adequacy-decisions_en',
    'https://vercel.com/legal/privacy-notice',
    'https://vercel.com/docs/security/compliance',
    'https://neon.com/security',
}
EXTERNAL = PRIVACY_LINKS | {
    'https://ebible.org/eng-web-c/copyright.htm',
    'https://github.com/jesuserro/sacra73/releases/tag/v0.3.0',
    'https://github.com/jesuserro/sacra73/releases/tag/v0.6.19',
    'https://github.com/jesuserro/sacra73/releases/tag/v0.1.1',
    'https://creativecommons.org/licenses/by/4.0/',
    'https://creativecommons.org/publicdomain/zero/1.0/',
    'https://emendatio.reverdin.eu/es/bibles/es-torres-amat-1884/',
    'https://github.com/jesuserro/sacra73/releases/tag/v0.8.0',
}
# External links allowed only on /atlas/ (source release, audit and method).
ATLAS_EXTERNAL = {
    'https://github.com/jesuserro/sacra73/releases/tag/v0.6.17',
    'https://github.com/jesuserro/sacra73/releases/tag/v0.6.18',
    'https://github.com/jesuserro/sacra73/blob/v0.6.17/docs/fingerprints.md',
}
CONNECTIONS_EXTERNAL = {
    'https://github.com/jesuserro/sacra73/releases/tag/' + tag
    for tag in ('v0.5.0', 'v0.5.3', 'v0.6.5', 'v0.12.0')
}
# Attribution links allowed only on the public Torres Amat native index.
TORRES_PDM = 'https://creativecommons.org/publicdomain/mark/1.0/'
TORRES_SOURCES = [f'https://archive.org/details/AI{number}' for number in (156, 157, 158, 159)]
TORRES_EXTERNAL = {*TORRES_SOURCES, TORRES_PDM}
TORRES_INDEX_SHA256 = 'ae15b224ba87c82d7660e8067d84175142adb838daa8e1f3d6a455d07bafc117'
TORRES_APPROVAL_SHA256 = '7ecdd865af49632d7201feebfabf44e1e72596469477941431c05dd5d1bb211f'
NT_SHA256 = '38de865ee10e24e084d695a15718ffe3f5fcc61c65845950a5871ab3f9897658'
NULL_HEADINGS = ['PHM.1', '2JN.1', '3JN.1', 'JUD.1']
NULL_ARGUMENTS = ['SNG.1', 'SNG.2', 'SNG.4']
OBSERVATORY_HEADER = ('outline,outline_type,witness_units,covered_units,leaf_count,leaves_per_100_witness_units,'
                      'max_depth,leaf_units_min,leaf_units_q1,leaf_units_median,leaf_units_q3,leaf_units_max')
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
    if name == 'S73_PUBLIC_OBSERVATORY':
        return raw.decode('ascii')
    return json.loads(gzip.decompress(raw) if name in GZIPPED else raw)


def six(value):
    """Fingerprint v1 decimal string: six places, ties to even."""
    return str((Decimal(value.numerator) / Decimal(value.denominator)).quantize(Decimal('0.000001'), ROUND_HALF_EVEN))


def quantile(sizes, p):
    position = p * (len(sizes) - 1)
    low = int(position)
    high = min(low + 1, len(sizes) - 1)
    return sizes[low] + (sizes[high] - sizes[low]) * (position - low)


def spanish(value, places=None, trim=True):
    """Independent Spanish display: dot thousands, comma decimals, half-even rounding."""
    number = Decimal(value) if places is None else Decimal(value).quantize(Decimal(1).scaleb(-places), ROUND_HALF_EVEN)
    whole, _, fraction = f'{number:f}'.partition('.')
    whole = f'{int(whole):,}'.replace(',', '.')
    fraction = fraction.rstrip('0') if trim else fraction
    return f'{whole},{fraction}' if fraction else whole


class Page(HTMLParser):
    def __init__(self, path, atlas_page=False, connections_page=False, lexical_page=False, textual_page=False, torres_page=False):
        super().__init__(convert_charrefs=True)
        self.places_external = set()
        if 'atlas' in path.parts and 'lugares' in path.parts:
            self.places_external = {PLACES_GEO['rights'], PLACES_GEO['license']}
            self.places_external.update(place['location']['uri'] for place in pinned('S73_PUBLIC_PLACES')['places'] if place['location'])
            self.places_external.add(GEO_SCOPE['rights']['terms'])
            self.places_external.update(row['uri'] for row in pinned('S73_PUBLIC_GEOGRAPHY')['observations'])
            self.places_external.update(row['uri'] for row in pinned('S73_PUBLIC_OPENBIBLE')['observations'])
            self.places_external.add(OPENBIBLE['source']['uri'])
            self.places_external.update(row['uri'] for row in pinned('S73_PUBLIC_POBLACIONES')['observations'])
            self.places_external.add(POBLACIONES['source']['uri'])
            self.places_external.add(POBLACIONES['source']['modern'])
        if 'atlas' in path.parts and 'acontecimientos' in path.parts:
            self.places_external = {row['uri'] for row in pinned('S73_PUBLIC_CHRONOLOGY')['assertions']}
        self.lexical_page = lexical_page
        self.textual_page = textual_page
        self.atlas_page = atlas_page
        self.connections_page = connections_page
        self.torres_page = torres_page
        self.ids = set()
        self.links = []
        self.navigation = {}
        self.nav_links = None
        self.original_links = []
        self.scripts = []
        self.units = []
        self.index_targets = {}
        self.chapters = []
        self.capture = None
        self.book_order = []
        self.meta = {}
        self.icons = []
        self.og_images = []
        self.csp = None
        self.downloads = []
        self.atlas = []
        self.sim_rows = []
        self.sim_cols = []
        self.sim_cells = []
        self.sim_meta = None
        self.totals = {}
        self.data = None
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
        if tag == 'meta' and attrs.get('property') == 'og:image':
            self.og_images.append(attrs['content'])
        if tag == 'meta' and attrs.get('http-equiv') == 'Content-Security-Policy':
            self.csp = attrs['content']
        if tag == 'table' and identifier == 'similarity-matrix':
            self.sim_meta = attrs
        if not self.textual_page and tag == 'th' and 'data-book' in attrs:
            self.sim_rows.append(attrs)
        if not self.textual_page and tag == 'th' and attrs.get('scope') == 'col' and 'aria-label' in attrs:
            self.sim_cols.append(attrs['aria-label'])
        if not self.textual_page and tag == 'td' and 'data-score' in attrs:
            self.sim_cells.append(attrs)
        if tag == 'script':
            assert attrs in ({'src': '/continuity.js', 'defer': None}, {'src': '/home-search.js', 'defer': None}, {'src': '/analytics.js', 'defer': None}, {'src': '/similarity-ranking.js', 'defer': None}, {'src': '/similarity.js', 'defer': None}, {'src': '/text-similarity.js', 'defer': None}, {'src': '/torres-index.js', 'defer': None})
            self.scripts.append(attrs['src'])
        if tag == 'link':
            if attrs.get('rel') in ('icon', 'apple-touch-icon'):
                self.icons.append(attrs)
            else:
                assert attrs.get('rel') == 'stylesheet'
        if 'data-passage' in attrs or 'data-related' in attrs:
            key = attrs.get('data-passage') or attrs['data-related']
            assert tag == 'details' and key not in self.navigation
            self.nav_links = self.navigation[key] = []
        if 'data-s73-download' in attrs:
            assert tag == 'a' and set(attrs) == {'href', 'data-s73-download'}, attrs
            self.downloads.append((attrs['data-s73-download'], attrs['href']))
        for key in ('href', 'src', 'action', 'poster', 'formaction'):
            if key in attrs:
                download = attrs[key].startswith(RELEASES) and attrs[key].removeprefix(RELEASES) in DOWNLOADS.values()
                if not download:
                    self.links.append(attrs[key])
                    if self.nav_links is not None:
                        self.nav_links.append(attrs[key])
                    else:
                        self.original_links.append(attrs[key])
                assert not urlsplit(attrs[key]).netloc or (tag == 'a' and (attrs[key] in EXTERNAL or attrs[key] in self.places_external or download or (
                    self.atlas_page and attrs[key] in ATLAS_EXTERNAL) or (
                    self.connections_page and attrs[key] in CONNECTIONS_EXTERNAL) or (
                    self.torres_page and attrs[key] in TORRES_EXTERNAL)))
        if tag == 'article' and 'data-atlas-book' in attrs:
            self.atlas.append({'code': attrs['data-atlas-book'], 'id': identifier, 'metrics': {}, 'links': []})
        if tag == 'data' and self.lexical_page:
            assert set(attrs) in ({'value', 'data-lexical-metric'}, {'value', 'data-lexical-total'}), attrs
        elif tag == 'data':
            assert set(attrs) in ({'value', 'data-metric'}, {'value', 'data-total'}), attrs
            target = self.atlas[-1]['metrics'] if 'data-metric' in attrs else self.totals
            key = attrs.get('data-metric') or attrs['data-total']
            assert key not in target, key
            target[key] = self.data = [attrs['value'], '']
        if tag == 'a' and self.atlas and attrs['href'].startswith('/read/'):
            self.atlas[-1]['links'].append((attrs['href'], attrs.get('aria-label')))
        if tag == 'li' and 'data-book' in attrs and 'data-index-node' not in attrs:
            self.book_order.append(attrs['data-book'])
        cls = attrs.get('class')
        if cls == 'chapter':
            self.chapters.append(identifier)
        if 'data-index-target' in attrs:
            assert (tag, cls) in {('p', 'structural'), ('p', 'verse'), ('section', 'chapter')}
            self.index_targets[identifier] = attrs['data-index-target']
        if tag == 'p' and cls in {'structural', 'verse'}:
            self.units.append({'locator': identifier, 'wording': '', 'label': '', 'kind': '', 'class': cls})
        if self.units and cls in {'wording', 'verse-number'}:
            self.capture = 'wording' if cls == 'wording' else 'label'
        if tag == 'small' and self.units and self.units[-1]['class'] == 'structural':
            self.capture = 'kind'

    def handle_endtag(self, tag):
        if tag == 'details':
            self.nav_links = None
        if tag in {'small', 'span', 'a', 'p'}:
            self.capture = None
        if tag == 'data':
            self.data = None

    def handle_data(self, data):
        if self.data is not None:
            self.data[1] += data
        if self.capture:
            self.units[-1][self.capture] += data


def check_atlas(page, observatory, canon, catalogue, books, reference):
    """Every atlas value equals the pinned CSV, the WEBC witness and the published outline."""
    assert observatory.endswith('\n') and '\r' not in observatory and not observatory.endswith('\n\n')
    lines = observatory.splitlines()
    assert lines[0] == OBSERVATORY_HEADER
    rows = list(csv.DictReader(lines))
    assert len(rows) == 76 and all(len(row) == 12 and None not in row for row in rows)
    references = [row for row in rows if row['outline_type'] == 'reference']
    alternatives = [row for row in rows if row['outline_type'] == 'alternative']
    assert len(references) == 73 and len(alternatives) == 3 and len({row['outline'] for row in rows}) == 76
    by_code = {row['outline'].removeprefix('s73.ref.').upper(): row for row in references}
    assert set(by_code) == set(canon) and all(row['outline'] == f"s73.ref.{code.lower()}" for code, row in by_code.items())
    assert all(re.fullmatch(r's73\.alt\.[a-z0-9]{3}\.[a-z0-9-]+', row['outline']) for row in alternatives)
    # Factual validation against the published v0.6.19 reference outline (not a display source).
    parent = {row['id']: row['parent'] for row in reference}
    children = Counter(row['parent'] for row in reference)
    def depth(node):
        level = 0
        while parent[node]:
            node, level = parent[node], level + 1
        return level
    def root(node):
        while parent[node]:
            node = parent[node]
        return node
    outline_nodes = defaultdict(list)
    for row in reference:
        outline_nodes[root(row['id'])].append(row)
    native = {}
    for code in canon:
        units = [unit for chapter in books[code].values() for unit in chapter]
        numbered = sum(unit['unit_type'] == 'numbered-verse' for unit in units)
        native[code] = (len(books[code]), numbered, len(units) - numbered, len(units))
    for row in alternatives:
        code = row['outline'].split('.')[2].upper()
        assert code in native and int(row['witness_units']) == native[code][3]
        assert 0 < int(row['covered_units']) <= int(row['witness_units'])
    assert page.book_order == [] and [card['code'] for card in page.atlas] == canon
    totals = Counter()
    for index, (card, code) in enumerate(zip(page.atlas, canon, strict=True)):
        row = by_code[code]
        chapters, numbered, structural, positions = native[code]
        nodes = outline_nodes[row['outline']]
        sizes = sorted(len(node['native_locators']) for node in nodes if not children[node['id']])
        assert row['witness_units'] == row['covered_units'] == str(positions) == str(len(set(nodes[0]['native_locators'])))
        assert row['leaf_count'] == str(len(sizes))
        assert row['max_depth'] == str(max(depth(node['id']) for node in nodes))
        assert row['leaves_per_100_witness_units'] == six(Fraction(len(sizes) * 100, positions))
        assert row['leaf_units_min'] == str(sizes[0]) and row['leaf_units_max'] == str(sizes[-1])
        for field, p in (('q1', Fraction(1, 4)), ('median', Fraction(1, 2)), ('q3', Fraction(3, 4))):
            assert row[f'leaf_units_{field}'] == six(quantile(sizes, p)), (code, field)
        expected = {
            'chapters': (str(chapters), spanish(chapters)), 'numbered': (str(numbered), spanish(numbered)),
            'structural': (str(structural), spanish(structural)), 'positions': (str(positions), spanish(positions)),
            'leaves': (row['leaf_count'], spanish(row['leaf_count'])), 'depth': (row['max_depth'], row['max_depth']),
            'density': (row['leaves_per_100_witness_units'], spanish(row['leaves_per_100_witness_units'], 2, trim=False)),
            'min': (row['leaf_units_min'], spanish(row['leaf_units_min'])),
            'q1': (row['leaf_units_q1'], spanish(row['leaf_units_q1'], 2)),
            'median': (row['leaf_units_median'], spanish(row['leaf_units_median'], 2)),
            'q3': (row['leaf_units_q3'], spanish(row['leaf_units_q3'], 2)),
            'max': (row['leaf_units_max'], spanish(row['leaf_units_max'])),
        }
        assert {key: tuple(value) for key, value in card['metrics'].items()} == expected, code
        assert card['id'] == code.lower()
        en, es = catalogue[code]
        assert card['links'] == [(f'/read/webc/{code.lower()}/', f'Leer {es} en WEBC · inglés'),
                                 (f'/read/torres/{code.lower()}/', f'Leer {es} en Torres Amat · español (libro completo)')], code
        assert f'#{code.lower()}' in page.links
        totals.update(books=1, ot=index < 46, nt=index >= 46, positions=positions, numbered=numbered,
                      structural=structural, leaves=int(row['leaf_count']))
    assert dict(totals) == {'books': 73, 'ot': 46, 'nt': 27, 'positions': 35547, 'numbered': 35408,
                            'structural': 139, 'leaves': 2768}
    assert page.totals == {key: [str(value), spanish(value)] for key, value in totals.items()}
    assert ATLAS_EXTERNAL <= set(page.links)



class ConnectionPage(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.groups = []
        self.row = None
        self.field = None
        self.feed(path.read_text(encoding='utf-8'))

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if 'data-connections-book' in attrs:
            self.field = None
            self.groups.append({'book': attrs['data-connections-book'], 'rows': [], 'text': '', 'links': []})
        if 'data-connection' in attrs:
            self.row = {'attrs': attrs, 'links': [], 'evidence': {}, 'text': ''}
            self.groups[-1]['rows'].append(self.row)
        if tag == 'a' and 'data-event' in attrs:
            self.row['event'] = attrs['href']
        elif tag == 'a' and self.row is not None:
            self.row['links'].append((attrs['data-endpoint'], attrs['href']))
        elif tag == 'a' and self.groups and self.field != 'closed':
            self.groups[-1]['links'].append(attrs['href'])
        if 'data-evidence' in attrs:
            assert attrs['lang'] == 'en'
            self.field = attrs['data-evidence']
            self.row['evidence'][self.field] = ''

    def handle_endtag(self, tag):
        if tag == 'dd':
            self.field = None
        if tag == 'li' and self.row is not None:
            self.row = None
        if tag == 'section' and self.groups:
            self.field = 'closed'

    def handle_data(self, data):
        if self.row is not None:
            self.row['text'] += data
            if self.field in ('formula', 'correspondence', 'uncertainty'):
                self.row['evidence'][self.field] += data
        elif self.groups and self.field != 'closed':
            self.groups[-1]['text'] += data


def check_connections(path, books, locators, catalogue):
    event_links = {row['connection']: '/atlas/acontecimientos/' + event['id'] + '/'
                   for event in pinned('S73_PUBLIC_EVENTS')['events']
                   for row in event['passages'] if 'connection' in row}
    page = ConnectionPage(path)
    specs = [('MAT', 24, 23, 'v0.5.0', '20261218', '01'),
             ('MRK', 25, 20, 'v0.5.3', '20261218', '02'),
             ('LUK', 30, 28, 'v0.6.5', '20261219', '03'),
             ('JHN', 23, 16, 'v0.6.5', '20261219', '04'),
             ('ACT', 11, 10, 'v0.12.0', '20261229', '05')]
    counts = Counter()
    seen = set()
    for group, (code, size, mapped, release, date, decision) in zip(page.groups, specs, strict=True):
        expected = pinned('S73_PUBLIC_CONNECTIONS_' + code)
        assert group['book'] == code
        assert len(expected) == len(group['rows']) == size
        assert sum(row['resolution'] == 'mapped' for row in expected) == mapped
        if code == 'ACT':
            assert 'S73-20261229-CONNECTIONS-05' in group['text']
            assert all(row['relation'] == 'explicit-quotation' for row in expected)
        else:
            assert f'S73-{date}-CONNECTIONS-{decision}' in group['text']
        assert group['links'] == ['https://github.com/jesuserro/sacra73/releases/tag/' + release]
        assert f'{size} conexiones' in group['text']
        for row, rendered in zip(expected, group['rows'], strict=True):
            assert row['id'] not in seen and row['direction'] == 'source-to-target'
            seen.add(row['id'])
            assert rendered['attrs'] == {
                'id': row['id'], 'data-connection': row['id'], 'data-relation': row['relation'],
                'data-resolution': row['resolution'], 'data-confidence': row['confidence'] or 'unresolved'}
            assert rendered['evidence'] == {key: row['evidence'][key] for key in ('formula', 'correspondence', 'uncertainty')}
            links = []
            for side in ('source', 'target'):
                passage = row[side]
                if passage is None:
                    assert side == 'target' and row['resolution'] == 'unresolved'
                    assert 'Sin destino único' in rendered['text']
                    if row['unresolved']['book']:
                        assert catalogue[row['unresolved']['book']][1] in rendered['text']
                    continue
                start, end = passage['range']
                canonical = locators[start]['book']
                assert locators[end]['book'] == canonical
                if side == 'source':
                    assert canonical == code
                    assert row['evidence']['formula_locator'] in passage['native_locators']
                    assert row['evidence']['formula_locator'] in rendered['text']
                elif code == 'ACT':
                    assert canonical in ('JOL', 'PSA', 'DEU', 'ISA')
                order = [unit['locator'] for units in books[canonical].values() for unit in units]
                assert order.index(start) <= order.index(end)
                assert order[order.index(start):order.index(end)+1] == passage['native_locators']
                assert passage['passage'] == f's73.range/eng-web-c/2026-12-07/{start}..{end}'
                assert (start if start == end else f'{start}–{end}') in rendered['text']
                links.append((side + '-start', f'/read/webc/{canonical.lower()}/#{start}'))
                if start != end:
                    links.append((side + '-end', f'/read/webc/{canonical.lower()}/#{end}'))
            assert rendered['links'] == links
            assert rendered.get('event') == event_links.get(row['id'])
            if row['target']:
                labels = ('cita a', 'citado por') if row['relation'] == 'explicit-quotation' else ('hace referencia a', 'mencionado por')
                assert all(label in rendered['text'] for label in labels)
            counts.update([row['relation'], row['resolution'], row['confidence'] or 'unknown'])
    assert len(seen) == 113
    assert counts == {'explicit-quotation': 80, 'explicit-reference': 33, 'mapped': 97,
                      'unresolved': 16, 'high': 74, 'medium': 23, 'unknown': 16}
    html = path.read_text(encoding='utf-8')
    assert '113 conexiones · 97 con destino identificado · 16 sin resolver' in html
    assert '80 citas explícitas · 33 referencias explícitas' in html
    assert 'Confianza alta (74), media (23) y sin determinar (16)' in html
    assert '113 conexiones' in (path.parents[1] / 'index.html').read_text(encoding='utf-8')
    print('102 Gospel and 11 Acts connections, evidence, native endpoints, order and provenance verified.')


# Independent Unicode category scanner over the exact pinned verse records.
def forms(wording):
    word = ''
    for ch in unicodedata.normalize('NFC', unicodedata.normalize('NFC', wording).lower()):
        category = unicodedata.category(ch)[0]
        if category == 'L' or (category == 'M' and word):
            word += ch
        elif word:
            yield word
            word = ''
    if word:
        yield word


def numbered_texts(edition, canon, torres_books, numbered):
    texts = {code: [] for code in canon}
    if edition == 'torres':
        for code, book in torres_books.items():
            texts[code] = [wording for ch in book['chapters'] for _, wording in ch['verses']]
    else:
        for unit in numbered:
            texts[unit['book']].append(unit['wording'])
    return texts


def check_lexical(path, canon, torres_books, numbered):
    class Lexical(HTMLParser):
        def __init__(self):
            super().__init__()
            self.editions = {}
            self.edition = None
            self.row = None

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if tag == 'details' and 'data-edition' in a:
                self.edition = self.editions[a['data-edition']] = {'attrs': a, 'rows': [], 'totals': {}}
            if 'data-lexical-total' in a and self.edition is not None:
                self.edition['totals'][a['data-lexical-total']] = int(a['value'])
            if 'data-lexical-book' in a:
                self.row = {'attrs': a, 'metrics': {}, 'top': [], 'distinctive': [], 'links': []}
                self.edition['rows'].append(self.row)
            if self.row is not None:
                if 'data-lexical-metric' in a:
                    self.row['metrics'][a['data-lexical-metric']] = float(a['value'])
                if 'data-kind' in a:
                    self.row[a['data-kind']].append(a)
                if tag == 'a':
                    self.row['links'].append(a['href'])

        def handle_endtag(self, tag):
            if tag == 'article':
                self.row = None

    raw = path.read_text()
    parser = Lexical()
    parser.feed(raw)
    assert 's73.lexical/1' in raw and 'CC0-1.0' in raw and 'Dominio público' in raw
    for name in ('S73_PUBLIC_WEBC', 'S73_PUBLIC_MANIFEST', 'S73_PUBLIC_TORRES', 'S73_PUBLIC_TORRES_MANIFEST'):
        assert PROFILE['sha256'][name] in raw
    assert list(parser.editions) == ['torres', 'webc']
    assert 'open' in parser.editions['torres']['attrs'] and 'open' not in parser.editions['webc']['attrs']
    for edition, data in parser.editions.items():
        texts = numbered_texts(edition, canon, torres_books, numbered)
        counts = {code: Counter(form for text in texts[code] for form in forms(text)) for code in canon}
        corpus = sum(counts.values(), Counter())
        total = corpus.total()
        assert data['totals'] == {'tokens': total, 'numbered': sum(map(len, texts.values()))}
        assert [row['attrs']['data-lexical-book'] for row in data['rows']] == canon
        for code, row in zip(canon, data['rows'], strict=True):
            freq = counts[code]
            size = freq.total()
            assert int(row['attrs']['data-numbered']) == len(texts[code])
            assert int(row['attrs']['data-empty']) == texts[code].count('')
            assert row['metrics']['total'] == size and row['metrics']['distinct'] == len(freq)
            assert math.isclose(row['metrics']['percent'], 100 * len(freq) / size)
            assert row['links'] == [f'/read/{edition}/{code.lower()}/']
            def score(form):
                return Fraction(freq[form] * (total - size + 1), size * (corpus[form] - freq[form] + 1))
            def tie(form):
                return form.encode('utf-16-be')
            top = sorted(freq, key=lambda form: (-freq[form], tie(form)))[:8]
            distinctive = sorted((form for form in freq if freq[form] >= 3 and score(form) > 1),
                                 key=lambda form: (-score(form), tie(form)))[:8]
            for kind, expected in [('top', top), ('distinctive', distinctive)]:
                assert [term['data-form'] for term in row[kind]] == expected, (edition, code, kind)
                for term, form in zip(row[kind], expected, strict=True):
                    assert int(term['data-count']) == freq[form]
                    assert math.isclose(float(term['data-rate']), 1000 * freq[form] / size)
                    if kind == 'distinctive':
                        assert math.isclose(float(term['data-score']), float(score(form)))
        print(f'Lexical {edition}: 73 canonical books, {total} tokens, all rankings, counts, rates and reader links verified')


def check_text_similarity(path, canon, catalogue, torres_books, numbered):
    class Matrices(HTMLParser):
        def __init__(self):
            super().__init__()
            self.tables = {}
            self.table = None
            self.region = None
            self.cell = None
            self.row = None
            self.selected_links = {}

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if tag == 'div' and a.get('class') == 'similarity-scroll':
                self.region = a
            if tag == 'a' and a.get('id', '').startswith('text-reader-'):
                self.selected_links[a['id']] = a['href']
            if tag == 'table' and 'data-edition' in a:
                edition = a['data-edition']
                assert edition not in self.tables
                self.table = self.tables[edition] = {
                    'meta': a, 'region': self.region, 'columns': [], 'rows': [],
                }
            if self.table is None:
                return
            if tag == 'th' and a.get('scope') == 'col' and 'data-column' in a:
                self.table['columns'].append((a['data-column'], a['aria-label']))
            if tag == 'th' and a.get('scope') == 'row':
                self.row = {'code': a['data-book'], 'name': a['data-name'], 'links': [], 'cells': []}
                self.table['rows'].append(self.row)
            if tag == 'a':
                self.row['links'].append(a['href'])
            if tag == 'td':
                assert set(a) == {'data-a', 'data-b', 'data-score', 'style', 'title'}
                self.cell = [a, '']
                self.row['cells'].append(self.cell)

        def handle_data(self, data):
            if self.cell is not None:
                self.cell[1] += data

        def handle_endtag(self, tag):
            if tag == 'td':
                self.cell = None
            if tag == 'table':
                self.table = None

    raw = path.read_text()
    parser = Matrices()
    parser.feed(raw)
    assert list(parser.tables) == ['torres', 'webc']
    assert parser.selected_links == {'text-reader-A': '/read/torres/gen/', 'text-reader-B': '/read/torres/exo/'}
    assert 'CC0-1.0' in raw and 'Dominio público (texto); World English Bible es marca de eBible.org' in raw
    for edition, table in parser.tables.items():
        spanish = edition == 'torres'
        keys = ('S73_PUBLIC_TORRES', 'S73_PUBLIC_TORRES_MANIFEST') if spanish else ('S73_PUBLIC_WEBC', 'S73_PUBLIC_MANIFEST')
        digest, manifest_digest = (PROFILE['sha256'][key] for key in keys)
        assert f'<code>{digest}</code>' in raw and f'<code>{manifest_digest}</code>' in raw
        identity = 'es-torres-amat-1884 · 1.0.0 · v0.8.0' if spanish else 'webc · 2026-12-07 · v0.3.0'
        assert identity in raw
        assert table['meta'] == {
            'id': f'text-matrix-{edition}', 'class': 'text-similarity-matrix',
            'data-edition': edition, 'data-method': 's73.sim.text/1', 'data-source-sha256': digest,
        }
        assert ('hidden' in table['region']) == (not spanish)
        expected_books = [(code, catalogue[code][int(spanish)]) for code in canon]
        assert table['columns'] == expected_books
        assert [(row['code'], row['name']) for row in table['rows']] == expected_books

        texts = numbered_texts(edition, canon, torres_books, numbered)
        counts = {code: Counter(term for wording in texts[code] for term in forms(wording)) for code in canon}
        df = Counter(term for book in counts.values() for term in book)
        weights = {
            code: {term: (1 + math.log(count)) * (1 + math.log(74 / (1 + df[term])))
                   for term, count in book.items()}
            for code, book in counts.items()
        }
        norms = {code: math.sqrt(math.fsum(weight ** 2 for weight in book.values())) for code, book in weights.items()}
        normalized = {code: {word: weight / norms[code] for word, weight in book.items()}
                      for code, book in weights.items()}
        payload = json.loads(path.with_name(edition + '.json').read_bytes())
        assert set(payload) == {'schema', 'edition', 'method', 'source', 'pairs'}
        assert (payload['schema'], payload['edition'], payload['method'], payload['source']) == (
            's73.sim.text.explanation/1', edition, 's73.sim.text/1', digest)
        pairs = payload['pairs']
        assert list(pairs) == [f'{a}:{b}' for i, a in enumerate(canon) for b in canon[i:]]
        canon_order = {code: i for i, code in enumerate(canon)}

        def tie(word):
            return word.encode('utf-16-be')

        ranked = {code: sorted(book, key=lambda word: (-book[word], tie(word)))
                  for code, book in normalized.items()}
        scores = {}
        for (code, name), row in zip(expected_books, table['rows'], strict=True):
            assert row['links'] == [f'/read/{edition}/{code.lower()}/']
            for (other, other_name), (cell, label) in zip(expected_books, row['cells'], strict=True):
                value = float(cell['data-score'])
                assert (cell['data-a'], cell['data-b']) == (code, other)
                assert 0 <= value <= 1
                assert label == f'{100 * value:.1f}'.replace('.', ',')
                assert cell['title'] == f'{name} · {other_name}: {label}'
                scores[code, other] = value
                if canon_order[code] > canon_order[other]:
                    continue
                left, right = normalized[code], normalized[other]
                contributions = {word: left[word] * right[word] * 100 for word in left.keys() & right.keys()}
                expected = math.fsum(contributions.values())
                assert math.isclose(value * 100, expected, rel_tol=0, abs_tol=2e-12), (edition, code, other)
                total, rest, shared, only_a, only_b = pairs[f'{code}:{other}']
                assert total == value * 100
                leaders = sorted(contributions, key=lambda word: (-contributions[word], tie(word)))[:6]
                assert len(shared) == len(leaders)
                assert len({row[0] for row in shared}) == len(shared)
                # Independent summation and libm can order near-equal floats differently.
                # Check every rank's contribution, and check exact stored ties in UTF-16 order.
                assert shared == sorted(shared, key=lambda row: (-row[3], tie(row[0])))
                for row, leader in zip(shared, leaders, strict=True):
                    assert math.isclose(contributions[row[0]], contributions[leader], rel_tol=0, abs_tol=2e-12), (
                        edition, code, other, row[0], leader)

                for word, count_a, count_b, points in shared:
                    assert (count_a, count_b) == (counts[code][word], counts[other][word])
                    assert math.isclose(points, contributions[word], rel_tol=0, abs_tol=2e-12)
                assert math.isclose(rest, total - math.fsum(row[3] for row in shared), rel_tol=0, abs_tol=2e-12)
                assert math.isclose(rest, expected - math.fsum(contributions[row[0]] for row in shared),
                                    rel_tol=0, abs_tol=2e-12)
                for actual, own, partner in ((only_a, code, other), (only_b, other, code)):
                    exclusive = [word for word in ranked[own] if word not in counts[partner]][:3]
                    assert actual == [[word, counts[own][word]] for word in exclusive], (edition, own, partner)
        assert len(scores) == 5329
        assert all(scores[code, code] == 1 for code in canon)
        assert all(score == scores[b, a] for (a, b), score in scores.items())
        assert sum(a != b for a, b in scores) // 2 == 2628
        print(f'Textual {edition}: 5329 raw-corpus scores (absolute tolerance 2e-14), 73 diagonals, 2701 explanations (rankings, counts, contributions and remainder), sources and canonical links verified')


def check_navigation(pages):
    projection = pinned('S73_PUBLIC_RELATIONS')
    expected = defaultdict(lambda: defaultdict(set))
    routes = {'person': 'personajes', 'event': 'acontecimientos', 'place': 'lugares'}
    editions = {'es-torres-amat-1884': 'torres', 'webc': 'webc'}

    def reader(edition, locator):
        native = locator.split('.')[0]
        code = {'DAG': 'DAN', 'ESG': 'EST'}.get(native, native)
        return f'/read/{editions[edition]}/{code.lower()}/'

    references = defaultdict(list)
    for kind, entity, position, edition, first, last, span in projection['ranges']:
        url = reader(edition, first)
        order = [unit['locator'] for unit in pages[url].units if unit['class'] == 'verse']
        assert span == order[order.index(first):order.index(last)+1]
        assert all(locator.split('.')[:2] == first.split('.')[:2] for locator in span)
        href = f'/atlas/{routes[kind]}/{entity}/'
        for locator in span:
            expected[url][locator].add(href)
        references[entity, position].append(url + '#' + first)
        if last != first:
            references[entity, position].append(url + '#' + last)
    for kind, entity, position, target, role in projection['roles']:
        route = f'/atlas/acontecimientos/{target}/' if kind == 'place-event' else f'/atlas/personajes/{target}/'
        origin = routes['place' if kind == 'place-event' else kind]
        expected[route][target].add(f'/atlas/{origin}/{entity}/')
        expected[route][target].update(references[entity, position])
    for connection, source, target, relation, confidence in projection['links']:
        for locator in source + (target or []):
            expected[reader('webc', locator)][locator].add('/atlas/conexiones/#' + connection)
    for url, page in pages.items():
        assert {k: set(v) for k, v in page.navigation.items()} == expected[url], url
        if url.startswith('/read/'):
            assert all(len(links) == len(set(links)) for links in page.navigation.values())
    assert (len(projection['ranges']), len(projection['roles']), len(projection['links'])) == (
        COUNTS['ranges'], COUNTS['roles'], COUNTS['citations'])
    print(f"Navigation: {COUNTS['ranges']} native ranges, {COUNTS['roles']} roles and {COUNTS['citations']} directed citations verified.")


def basemap():
    raw = (WEB / 'src/levant-basemap.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == GEO_SCOPE['basemap']['sha256']
    return json.loads(raw)


def project_point(lon, lat):
    """Independent equirectangular projection with the standard parallel mid-frame."""
    west, south, east, north = basemap()['bounds']
    squeeze = math.cos(math.radians((south + north) / 2))
    scale = 360 / ((east - west) * squeeze)
    return (lon - west) * squeeze * scale, (north - lat) * scale


def check_places(pages, root):
    route = '/atlas/lugares/'
    proposal = pinned('S73_PUBLIC_PLACES')
    places = proposal['places']
    assert len(places) == COUNTS['places']
    fichas = [route + place['id'] + '/' for place in places]
    assert {url for url, page in pages.items() if route in page.links} == {'/atlas/', *fichas}
    assert pages['/atlas/'].links.count(route) == 1
    page = pages[route]
    html = (root / 'atlas/lugares/index.html').read_text()
    assert proposal['sources'] == pinned('S73_PUBLIC_EVENTS')['sources']
    for key in ('characters', 'events'):
        assert proposal[key + '_sha256'] == PROFILE['sha256']['S73_PUBLIC_' + key.upper()]
    cards = re.findall(r'<(?:li|article) class="atlas-card" id="([^"]+)"', html)
    located = [place for place in places if place['location']]
    unknown = [place for place in places if not place['location']]
    geography = pinned('S73_PUBLIC_GEOGRAPHY')
    assert geography['proposal_sha256'] == GEO_SCOPE['proposal_sha256']
    observed = {row['place_id']: row for row in geography['observations']}
    assert len(observed) == len(geography['observations']) == 3
    assert not set(observed) & {place['id'] for place in located}
    points = [p for p in places if p['location'] or observed.get(p['id'], {}).get('role') == 'modern_representative']
    linear = [p for p in places if p not in points and p['id'] in observed]
    pilot = pinned('S73_PUBLIC_OPENBIBLE')
    assert pilot['proposal_sha256'] == OPENBIBLE['proposal_sha256']
    settlements = pinned('S73_PUBLIC_POBLACIONES')
    assert settlements['proposal_sha256'] == POBLACIONES['proposal_sha256']
    hypotheses = pilot['observations'] + settlements['observations']
    historical = [p for p in places if any(row['place_id'] == p['id'] for row in hypotheses)]
    assert len(pilot['observations']) == 24 and len(settlements['observations']) == 7
    assert len(historical) == 7 and len(hypotheses) == 31
    bare = [p for p in places if p not in points and p not in linear and p not in historical]
    assert cards == [place['id'] for place in points + linear + historical + bare]
    assert [place['id'] for place in places if place['id'] in cards] == [place['id'] for place in places]
    for place in places:
        assert place['name'] in html and f'href="/atlas/lugares/{place["id"]}/"' in html
        assert place['id'] in page.ids
        ficha_html = (root / f'atlas/lugares/{place["id"]}/index.html').read_text()
        ficha = pages[route + place['id'] + '/']
        kind = place['kind'][0].upper() + place['kind'][1:]
        assert place['name'] in ficha_html and kind in ficha_html and place['summary'] in ficha_html
        expected, records = [], []
        location = place['location']
        if location:
            assert location['uri'] in ficha_html and location['attribution'] in ficha_html
            records.append(location['uri'])
            lon, lat = location['geometry']['coordinates']
            assert 'Latitud ' + spanish(str(lat)) + '° N' in ficha_html
            assert 'Longitud ' + spanish(str(lon)) + '° E' in ficha_html
            assert 'CC BY 3.0' in ficha_html and 'Punto de referencia actual' in ficha_html
            assert 'Latitud' not in html and location['uri'] not in html
        else:
            assert place['reason'] in ficha_html
        # Only an approved Pleiades point carries its credit.
        assert ('Coordenadas WGS84 de' in ficha_html) == bool(location) == (PLACES_GEO['rights'] in ficha.links)
        if place in historical:
            rows = [r for r in hypotheses if r['place_id'] == place['id']]
            counts = OPENBIBLE['counts'] | POBLACIONES['counts']
            assert len(rows) == counts[place['id']]
            assert 'OpenBible.info' in ficha_html and 'CC BY 4.0' in ficha_html
            source_uri = POBLACIONES['source']['uri'] if place['id'] in POBLACIONES['counts'] else OPENBIBLE['source']['uri']
            assert source_uri in ficha.links
            assert ficha_html.count('data-hypothesis=') == len(rows)
            polygons = re.findall(r'<path class="atlas-uncertain" d="([^"]+)"', ficha_html)
            dots = re.findall(r'<circle cx="([^"]+)" cy="([^"]+)" r="3" class="atlas-map-point"', ficha_html)
            sites = re.findall(r'<circle cx="([^"]+)" cy="([^"]+)" r="4" class="atlas-map-point atlas-uncertain-point"', ficha_html)
            for row in rows:
                assert row['uri'] in ficha.links
                if row['place_id'] == 'horeb' or row['place_id'] in POBLACIONES['counts']:
                    name, metadata = row['locator'].split(' · ', 1)
                    assert f'>{name}</strong>' in ficha_html and metadata in ficha_html
                else:
                    assert row['locator'] in ficha_html
                shape = row['geometry']
                if shape['type'] == 'Point':
                    lon, lat = shape['coordinates']
                    if row['place_id'] in POBLACIONES['counts']:
                        x, y = map(float, sites.pop(0))
                        px, py = project_point(lon, lat)
                        assert abs(x - px) <= 0.006 and abs(y - py) <= 0.006
                    else:
                        x, y = map(float, dots.pop(0))
                        assert abs(x - (lon - 32) * 90) <= 0.006
                        assert abs(y - (31 - lat) * 90 / math.cos(math.radians(29))) <= 0.006
                    assert spanish(str(lat)) + '° N, ' + spanish(str(lon)) + '° E' in ficha_html
                else:
                    vertices = [tuple(map(float, pair.split())) for pair in re.findall(r'[\d.]+ [\d.]+', polygons.pop(0))]
                    source = [project_point(*pair) for ring in shape['coordinates'] for pair in ring]
                    assert len(vertices) == len(source)
                    assert all(abs(a - c) <= 0.006 and abs(b - d) <= 0.006 for (a, b), (c, d) in zip(vertices, source))
            assert not polygons and not dots and not sites
            if place['id'] in POBLACIONES['counts']:
                assert 'Hipótesis incierta' in ficha_html or 'hipótesis incierta' in ficha_html
                assert 'Localización sin determinar' in ficha_html
        else:
            assert 'data-hypothesis=' not in ficha_html
        observation = observed.get(place['id'])
        if observation:
            assert observation['uri'] in ficha.links and observation['attribution'] in ficha_html
            assert observation['locator'] in ficha_html and 'Contexto geográfico actual' in ficha_html
            assert f'data-observation="{observation["role"]}"' in ficha_html
        else:
            assert 'data-observation=' not in ficha_html
        if not location and observation and observation['geometry']['type'] == 'Point':
            lon, lat = observation['geometry']['coordinates']
            assert 'Latitud ' + spanish(str(lat)) + '° N' in ficha_html
            assert 'Longitud ' + spanish(str(lon)) + '° E' in ficha_html
        elif not location:
            assert 'Latitud' not in ficha_html and 'Longitud' not in ficha_html
        if not location and not observation:
            assert 'Localización sin determinar' in ficha_html
        for row in place['passages']:
            assert row['role'] in ficha_html
            for ref in row['references']:
                edition = {'es-torres-amat-1884': 'torres', 'webc': 'webc'}[ref['edition']]
                first, last = ref['first'], ref['last']
                url = f"/read/{edition}/{first.split('.')[0].lower()}/"
                expected.append(url + '#' + first)
                if first != last:
                    expected.append(url + '#' + last)
                units = {u['locator']: u['wording'] for u in pages[url].units if u['class'] == 'verse'}
                prefix, start = first.rsplit('.', 1)
                for n in range(int(start), int(last.split('.')[-1]) + 1):
                    wording = units[f'{prefix}.{n}']
                    assert wording and wording not in ficha_html and wording not in html
            for person in row['people']:
                assert person['role'] in ficha_html
                expected.append('/atlas/personajes/' + person['id'] + '/')
            if row['event']:
                expected.append('/atlas/acontecimientos/' + row['event'] + '/')
        prefixes = ('/read/', '/atlas/personajes/', '/atlas/acontecimientos/')
        found = [link for link in ficha.links if link.startswith(prefixes)]
        assert found[:len(expected)] == expected
        assert all(link.startswith(prefixes) for link in found[len(expected):])
        assert [link for link in ficha.links if link.startswith('https://pleiades.stoa.org/places/')] == records
        assert ficha.links.count(route) == 1
    prefixes = ('/read/', '/atlas/personajes/', '/atlas/acontecimientos/')
    landing_expected = [
        '/atlas/lugares/' + place['id'] + '/' for place in places]
    # Landing markers plus index links; jump list uses fragments, not ficha paths.
    marker_and_index = [link for link in page.links if link.startswith('/atlas/lugares/') and link != route]
    assert marker_and_index.count('/atlas/lugares/nazaret/') >= 2
    assert set(landing_expected) <= set(marker_and_index)
    assert all(link.startswith('/atlas/lugares/') and link.endswith('/') for link in marker_and_index)
    markers = dict(re.findall(r'data-marker="([^"]+)" data-role="([^"]+)"', html))
    expected_roles = {p['id']: 'modern_representative' for p in located}
    expected_roles.update({key: row['role'] for key, row in observed.items()})
    assert markers == expected_roles and html.count('data-marker=') == len(expected_roles) == 6
    for place in places:
        if place['id'] not in markers:
            continue
        block = re.search(rf'data-marker="{place["id"]}"[^>]*>.*?</a>', html, re.S).group(0)
        assert place['name'] in block
        shape = observed.get(place['id'], {}).get('geometry') or place['location']['geometry']
        if shape['type'] == 'Point':
            x, y = project_point(*shape['coordinates'])
            circle = re.search(r'<circle class="atlas-map-point" cx="([^"]+)" cy="([^"]+)"', block)
            assert abs(float(circle.group(1)) - x) <= 0.006 and abs(float(circle.group(2)) - y) <= 0.006
        else:
            parts = shape['coordinates']
            drawn = re.search(rf'<path class="atlas-map-{markers[place["id"]]}" d="([^"]+)"', block).group(1)
            vertices = [tuple(map(float, pair.split())) for pair in re.findall(r'[\d.]+ [\d.]+', drawn)]
            source = [project_point(*pair) for part in parts for pair in part]
            assert len(vertices) == len(source)
            assert all(abs(a - c) <= 0.006 and abs(b - d) <= 0.006 for (a, b), (c, d) in zip(vertices, source))
    assert 'data-marker=' not in ''.join(
        (root / f'atlas/lugares/{place["id"]}/index.html').read_text() for place in places)
    assert html.count('Localización sin determinar') == len(bare) + 1 == COUNTS['places_without_geometry'] + 1
    assert 'Proyección equirectangular' in html and 'sin fronteras ni reconstrucción antigua' in html
    assert GEO_SCOPE['rights']['terms'] in html and '<image' not in html
    assert PLACES_GEO['rights'] in html and PLACES_GEO['license'] in html
    print(f'Place Atlas: {len(places)} places, 4 points, 1 course, 1 extent, 31 hypotheses, {len(bare)} without geometry; map and individual fichas verified.')


def check_events(pages, root):
    route = '/atlas/acontecimientos/'
    proposal = pinned('S73_PUBLIC_EVENTS')
    events = proposal['events']
    fichas = [route + event['id'] + '/' for event in events]
    linked = {url for url, page in pages.items() if route in page.links}
    assert '/atlas/' in linked and set(fichas) <= linked
    assert pages['/atlas/'].links.count(route) == 1
    page = pages[route]
    html = (root / 'atlas/acontecimientos/index.html').read_text()
    assert proposal['sources'] == {'webc': PROFILE['sha256']['S73_PUBLIC_WEBC'],
                                   'es-torres-amat-1884': PROFILE['sha256']['S73_PUBLIC_TORRES']}
    assert proposal['characters_sha256'] == PROFILE['sha256']['S73_PUBLIC_CHARACTERS']
    chronology = pinned('S73_PUBLIC_CHRONOLOGY')['assertions']
    dates = defaultdict(list)
    for row in chronology:
        dates[row['event_id']].append(row)
    assert len(events) == COUNTS['events'] and (len(chronology), len(dates)) == (10, 6)
    assert html.count("Sin fecha determinada") == len(events) - len(dates)
    assert f'{len(dates)} acontecimientos con alguna fecha propuesta' in html
    assert f'{len(events) - len(dates)} acontecimientos con fecha indeterminada' in html
    drawn = re.findall(r'<li data-event="([^"]+)" data-years="(-?\d+) (-?\d+)"', html)
    assert drawn == [(r['event_id'], str(r['years'][0]), str(r['years'][1]))
                     for r in sorted(chronology, key=lambda r: tuple(r['years']))]
    assert re.findall(r'<h3 id="tramo-\d">([^<]+)</h3>', html) == ['1300–1201 a.C.', '7 a.C.–34 d.C.']
    assert not re.search(r'\b0 (a|d)\.C\.', html)
    assert 'Secuencia de acontecimientos según los relatos bíblicos' in html
    assert 'calendario' not in html.lower()
    # The later Old Testament events sit in biblical order among the original ones.
    by_id = {event['id']: event for event in events}
    inserted = ['zarza-ardiente', 'alianza-y-ley-en-el-sinai', 'uncion-de-david', 'combate-de-david-y-goliat']
    gospel = [event for event in events[7:13] + events[14:] if event['id'] not in inserted]
    landing_events = [*events[:3], by_id[inserted[0]], *events[3:5], by_id[inserted[1]], events[5],
                      by_id[inserted[2]], by_id[inserted[3]], events[6], *gospel, events[13]]
    assert len(landing_events) == len(events)
    assert re.findall(r'<(?:li|article) class="atlas-card" id="([^"]+)"', html) == [e['id'] for e in landing_events]
    assert re.findall(r'<h2 id="([^"]+)"', html) == ['cronologia', 'sin-fecha', 'fundamentos', 'vida-de-cristo', 'iglesia-apostolica']
    kinds = []
    reader_links = person_links = connections = 0
    for event in events:
        assert event['title'] in html
        assert f'href="/atlas/acontecimientos/{event["id"]}/"' in html
        ficha_html = (root / f'atlas/acontecimientos/{event["id"]}/index.html').read_text()
        ficha = pages[route + event['id'] + '/']
        assert event['title'] in ficha_html and event['summary'] in ficha_html
        own = dates.get(event['id'], [])
        assert ('Sin fecha determinada' in ficha_html) == (not own)
        assert ('Fecha no definitiva' in ficha_html) == bool(own)
        assert re.findall(r'<li data-years="(-?\d+) (-?\d+)"', ficha_html) == [
            (str(r['years'][0]), str(r['years'][1])) for r in own]
        assert 'undefined' not in ficha_html
        if own:
            stated = ' · '.join(
                ('WEBC ' if ref['edition'] == 'webc' else 'Torres Amat ') + ref['first']
                + ('' if ref['first'] == ref['last'] else '–' + ref['last'])
                for ref in event['passages'][0]['references'])
            assert f'<a href="#relato">{stated}</a>' in ficha_html
        for row in own:
            assert f'href="{row["uri"]}"' in ficha_html
            assert all(row[key] in unescape(ficha_html) for key in ('attribution', 'note', 'locator'))
        expected = []
        for row in event['passages']:
            kinds.append(row['kind'])
            assert row['description'] in ficha_html
            for ref in row['references']:
                edition = {'es-torres-amat-1884': 'torres', 'webc': 'webc'}[ref['edition']]
                first, last = ref['first'], ref['last']
                native = first.split('.')[0]
                code = {'DAG': 'DAN', 'ESG': 'EST'}.get(native, native)
                url = f"/read/{edition}/{code.lower()}/"
                expected.append(url + '#' + first)
                reader_links += 1 + (first != last)
                if first != last:
                    expected.append(url + '#' + last)
                units = {u['locator']: u['wording'] for u in pages[url].units if u['class'] == 'verse'}
                prefix, start = first.rsplit('.', 1)
                for n in range(int(start), int(last.split('.')[-1]) + 1):
                    wording = units[f'{prefix}.{n}']
                    assert wording and wording not in ficha_html and wording not in html
            for person in row['people']:
                assert person['role'] in ficha_html
                expected.append('/atlas/personajes/' + person['id'] + '/')
                person_links += 1
            if 'connection' in row:
                expected.append('/atlas/conexiones/#' + row['connection'])
                connections += 1
        assert re.findall(r'data-relation="([^"]+)"', ficha_html) == [row['kind'] for row in event['passages']]
        found = [link for link in ficha.original_links if link.startswith(('/read/', '/atlas/personajes/', '/atlas/conexiones/#'))]
        assert found[:len(expected)] == expected
        assert all('/atlas/personajes/' not in link or link.endswith('#grafo') or link in expected for link in found[len(expected):])
        assert ficha.links.count(route) == 1
    assert kinds and len(kinds) == COUNTS['event_passages']
    assert (reader_links, person_links, connections) == (COUNTS['event_links'], COUNTS['event_people'], 3)
    print(f'Event Atlas: {len(events)} events, {len(kinds)} rows, {reader_links} reader links, {person_links} character links and three connections verified.')


def check_graph(pages, root):
    projection = pinned('S73_PUBLIC_RELATIONS')
    people = pinned('S73_PUBLIC_CHARACTERS')['characters']
    events = pinned('S73_PUBLIC_EVENTS')['events']
    places = pinned('S73_PUBLIC_PLACES')['places']
    identities = (
        [('person', person['id'], f'/atlas/personajes/{person["id"]}/') for person in people]
        + [('event', event['id'], f'/atlas/acontecimientos/{event["id"]}/') for event in events]
        + [('place', place['id'], f'/atlas/lugares/{place["id"]}/') for place in places]
    )
    assert len(identities) == IDENTITIES
    landing = pages['/atlas/grafo/']
    html = (root / 'atlas/grafo/index.html').read_text(encoding='utf-8')
    assert pages['/atlas/'].links.count('/atlas/grafo/') == 1
    assert f'{IDENTITIES} identidades' in html
    assert f"{COUNTS['ranges']} intervalos nativos" in html and f"{COUNTS['roles']} roles documentados" in html
    assert '113' in html and '97' in html and '16' in html
    assert 'data-atlas-graph="jesus-christ"' in html and 'id="grafo"' not in html
    hrefs = re.findall(r'href="(/atlas/(?:personajes|acontecimientos|lugares)/[^"]+#grafo)"', html)
    expected = [path + '#grafo' for _, _, path in identities]
    assert hrefs.count(expected[identities.index(('person', 'jesus-christ', '/atlas/personajes/jesus-christ/'))]) >= 1
    assert set(expected) <= set(hrefs) and len(set(hrefs)) == IDENTITIES
    ranges, roles = set(), set()
    for kind, identifier, path in identities:
        page = pages[path]
        ficha = (root / path.strip('/') / 'index.html').read_text(encoding='utf-8')
        assert 'grafo' in page.ids and '/atlas/grafo/' in page.links
        assert f'data-atlas-graph="{identifier}"' in ficha
        assert 'Selección visual compacta' in ficha or 'Se dibujan los' in ficha
        assert 'no afirma causa' in ficha and 'No hay arista directa entre personas' in ficha
        found_ranges = re.findall(r'data-graph-range="([^"]+)"', ficha)
        found_roles = re.findall(r'data-graph-role="([^"]+)"', ficha)
        expected_ranges = [
            '|'.join(map(str, row[:6])) for row in projection['ranges'] if row[0] == kind and row[1] == identifier]
        assert found_ranges == expected_ranges
        ranges.update(found_ranges)
        roles.update(found_roles)
        neighbor_kinds = re.findall(r'<a href="[^"]+#grafo" data-graph-node="[^"]+" data-graph-kind="([^"]+)"', ficha)
        if kind == 'person':
            assert 'person' not in neighbor_kinds
        # One drawn node per neighbor identity; the evidence list above keeps every role.
        neighbors = []
        for role_kind, origin, _, target, _ in projection['roles']:
            ends = [('event' if role_kind == 'event' else 'place', origin),
                    ('event' if role_kind == 'place-event' else 'person', target)]
            if (kind, identifier) in ends:
                other = ends[1 - ends.index((kind, identifier))]
                if other not in neighbors:
                    neighbors.append(other)
        assert len(found_roles) == sum(identifier in (row[1], row[3]) for row in projection['roles'])
        passages = {row.split('|')[2] for row in expected_ranges}
        compact = len(neighbors) > 6 or len(passages) > 6
        drawn = [(k, i) for i, k in re.findall(
            r'<a href="[^"]+#grafo" data-graph-node="([^"]+)" data-graph-kind="([^"]+)"', ficha)]
        assert drawn == (neighbors[:6] if compact else neighbors), path
        assert ficha.count('data-graph-edge="role"') == len(drawn)
        if compact:
            assert f'{len(drawn)} de {len(neighbors)} vecinos' in ficha and f'los {len(found_roles)} roles' in ficha
        else:
            assert f'vecinos ({len(neighbors)})' in ficha and f'Roles documentados: {len(found_roles)}.' in ficha
        for href in page.links:
            if href.endswith('#grafo'):
                target = href.split('#')[0] or path
                assert target in pages and 'grafo' in pages[target].ids
        for key in found_ranges:
            _, _, _, edition, first, last = key.split('|')
            native = first.split('.')[0]
            code = {'DAG': 'DAN', 'ESG': 'EST'}.get(native, native)
            route = 'webc' if edition == 'webc' else 'torres'
            url = f'/read/{route}/{code.lower()}/'
            assert url + '#' + first in page.links
            if last != first:
                assert url + '#' + last in page.links
        if 'Conexiones del pasaje' in ficha:
            assert '/atlas/conexiones/#' in ficha
            for connection in re.findall(r'href="(/atlas/conexiones/#s73\.xref\.[^"]+)"', ficha):
                assert connection.split('#')[1] in pages['/atlas/conexiones/'].ids
    assert len(ranges) == COUNTS['ranges']
    role_keys = {'|'.join(map(str, row)) for row in projection['roles']}
    assert roles == role_keys and len(roles) == COUNTS['roles']
    graph_html = html + ''.join((root / path.strip('/') / 'index.html').read_text(encoding='utf-8') for _, _, path in identities)
    assert graph_html.count('data-graph-edge="person"') == 0
    connections = (root / 'atlas/conexiones/index.html').read_text(encoding='utf-8')
    assert connections.count('data-connection-graph=') == 113
    assert connections.count('Destino sin resolver') == 16
    print(f'Graph: {len(identities)} identities, {len(ranges)} native ranges, {len(roles)} roles, focused fichas and citation access verified.')


def check_characters(pages, root):
    route = '/atlas/personajes/'
    proposal = pinned('S73_PUBLIC_CHARACTERS')
    people = proposal['characters']
    fichas = [route + person['id'] + '/' for person in people]
    linked = {url for url, page in pages.items() if route in page.links}
    assert '/atlas/' in linked and set(fichas) <= linked
    assert pages['/atlas/'].links.count(route) == 1
    page = pages[route]
    html = (root / 'atlas/personajes/index.html').read_text()
    assert proposal['sources'] == {'webc': PROFILE['sha256']['S73_PUBLIC_WEBC'],
                                   'es-torres-amat-1884': PROFILE['sha256']['S73_PUBLIC_TORRES']}
    assert len(people) == COUNTS['people'] and people[17]['id'] == 'jesus-christ'
    assert sum(len(person['passages']) for person in people) == COUNTS['character_passages']
    # These joined later; the page lists them at the end of the Old Testament figures, before the prophets.
    later = ('aaron', 'samuel', 'saul', 'goliath')
    landing_people = [person for person in people if person['id'] == 'jesus-christ'] + [
        person for person in people if person['id'] not in ('jesus-christ', *later)]
    at = 1 + [person['id'] for person in landing_people].index('joseph-egypt')
    landing_people[at:at] = [person for person in people if person['id'] in later]
    assert re.findall(r'<(?:li|article) class="atlas-card" id="([^"]+)"', html) == [
        person['id'] for person in landing_people]
    expected_total = 0
    relations = 0
    for person in landing_people:
        assert person['id'] in page.ids and person['name'] in html
        assert f'href="/atlas/personajes/{person["id"]}/"' in html
        ficha_html = (root / f'atlas/personajes/{person["id"]}/index.html').read_text()
        ficha = pages[route + person['id'] + '/']
        expected = []
        for row in person['passages']:
            relations += 1
            assert row['description'] in ficha_html
            if row['uncertainty']:
                assert row['uncertainty'] in ficha_html
            for ref in row['references']:
                edition = {'es-torres-amat-1884': 'torres', 'webc': 'webc'}[ref['edition']]
                first, last = ref['first'], ref['last']
                book = first.split('.')[0]
                code = {'DAG': 'DAN', 'ESG': 'EST'}.get(book, book)
                url = f"/read/{edition}/{code.lower()}/"
                expected.append(url + '#' + first)
                if first != last:
                    expected.append(url + '#' + last)
                units = {u['locator']: u['wording'] for u in pages[url].units if u['class'] == 'verse'}
                prefix, start = first.rsplit('.', 1)
                span = [units[f'{prefix}.{n}'] for n in range(int(start), int(last.split('.')[-1]) + 1)]
                if ref['alias']:
                    assert ref['alias'] in ficha_html and ref['alias'] in re.findall(r'\w+(?:-\w+)*', ' '.join(span))
                for wording in span:
                    assert wording and wording not in ficha_html and wording not in html
        found = [link for link in ficha.original_links if link.startswith('/read/')]
        assert found[:len(expected)] == expected
        expected_total += len(expected)
        assert ficha_html.count('data-relation=') == len(person['passages'])
        assert ficha.links.count(route) == 1
    assert relations == COUNTS['character_passages'] and expected_total == COUNTS['character_links']
    print(f'Character Atlas: {len(people)} profiles, {relations} passages, {2 * relations} native ranges and {expected_total} reader links verified.')


def main():
    root = Path(os.environ['S73_TEST_SITE'])
    source = pinned('S73_PUBLIC_WEBC')
    manifest = pinned('S73_PUBLIC_MANIFEST')
    reference = pinned('S73_PUBLIC_REFERENCE')
    torres = pinned('S73_PUBLIC_TORRES')
    torres_manifest = pinned('S73_PUBLIC_TORRES_MANIFEST')
    observatory = pinned('S73_PUBLIC_OBSERVATORY')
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
    textual_path = 'atlas/similitud-textual/index.html'
    person_ids = [person['id'] for person in pinned('S73_PUBLIC_CHARACTERS')['characters']]
    event_ids = [event['id'] for event in pinned('S73_PUBLIC_EVENTS')['events']]
    place_ids = [place['id'] for place in pinned('S73_PUBLIC_PLACES')['places']]
    ficha_paths = (
        {f'atlas/personajes/{identifier}/index.html' for identifier in person_ids}
        | {f'atlas/acontecimientos/{identifier}/index.html' for identifier in event_ids}
        | {f'atlas/lugares/{identifier}/index.html' for identifier in place_ids}
    )
    assert len(ficha_paths) == IDENTITIES
    paths = {textual_path, 'atlas/lugares/index.html', 'atlas/acontecimientos/index.html', 'atlas/personajes/index.html', 'atlas/grafo/index.html', 'privacidad/index.html', 'text-similarity.js', 'index.html', 'read/index.html', 'deep/index.html', 'deep/torres/index.html', 'atlas/index.html', 'atlas/similitud/index.html', 'atlas/conexiones/index.html', 'atlas/huellas-lexicas/index.html', 'similarity.js', 'similarity-ranking.js', 'home-search.js', 'analytics.js', 'continuity.js', 'torres-index.js', 'version.json'} | ficha_paths
    brand = {'favicon.svg', 'favicon-32x32.png', 'apple-touch-icon.png', 'brand/logo-1024.png'}
    paths.update(brand)
    for edition in ('torres', 'webc'):
        paths.add(f'atlas/similitud-textual/{edition}.json')
        paths.update({f'search/{edition}/index.json', f'search/{edition}/text.json'})
        paths.update(f'read/{edition}/{code.lower()}/index.html' for code in canon)
    files = {str(path.relative_to(root)) for path in root.rglob('*') if path.is_file()}
    styles = {path for path in files if re.fullmatch(r'_astro/Study\.[\w-]+\.css', path)}
    assert len(styles) == 1 and files == paths | styles, sorted(files ^ (paths | styles))
    assert not any(path.is_symlink() for path in root.rglob('*'))
    assert (root / 'continuity.js').read_bytes() == (WEB / 'public/continuity.js').read_bytes()
    assert (root / 'home-search.js').read_bytes() == (WEB / 'public/home-search.js').read_bytes()
    assert (root / 'analytics.js').read_bytes() == (WEB / 'src/public-site/assets/analytics.js').read_bytes()
    assert (root / 'torres-index.js').read_bytes() == (WEB / 'src/public-site/assets/torres-index.js').read_bytes()
    assert (root / 'similarity-ranking.js').read_bytes() == (WEB / 'src/public-site/assets/similarity-ranking.js').read_bytes()
    assert (root / 'similarity.js').read_bytes() == (WEB / 'src/public-site/assets/similarity.js').read_bytes()
    assert (root / 'text-similarity.js').read_bytes() == (WEB / 'src/public-site/assets/text-similarity.js').read_bytes()
    pages = {}
    forbidden = ('Vista privada', 'MUESTRA SINTÉTICA', '[SINTÉTICO]', 'iiif', 'scarica',
                 '/deep/webc/', '/indice-profundo/', '/explore/', '/home/', str(Path('.local') / 'share'), str(Path('/nix') / 'store'), 'S73_DEEP_', 'S73_PAYLOAD',
                 's73.alt.', 'S73_PUBLIC_')
    for path in brand:
        assert (root / path).read_bytes() == (WEB / 'src/public-site/assets' / path).read_bytes(), path
    for path in files - {name for name in brand if name.endswith('.png')}:
        raw = (root / path).read_text(encoding='utf-8')
        # The exact Pleiades rights link contains the public URL segment /home/.
        # Keep the private-path check on every other attribute and all visible text.
        scanned = raw
        if path.startswith('atlas/lugares/'):
            rights = PLACES_GEO['rights']
            scanned = raw.replace(f'href="{rights}"', '')
        assert not any(marker in scanned for marker in forbidden), path
        if path == 'read/index.html':
            # Compatibility alias only: static refresh plus a plain no-JS link, no scripts or analytics.
            legacy = pages['/read/'] = Page(root / path)
            assert not legacy.icons and not legacy.og_images
            assert legacy.meta == {'viewport': 'width=device-width, initial-scale=1', 'robots': 'noindex, follow',
                                   'referrer': 'no-referrer', 's73-build': 'public'}, legacy.meta
            assert legacy.csp == "default-src 'none'; base-uri 'none'; form-action 'none'"
            assert legacy.links == ['/deep/'] and not legacy.scripts and not legacy.ids
            assert raw.count('http-equiv="refresh"') == 1 and '<meta http-equiv="refresh" content="0; url=/deep/">' in raw
            assert 'analytics' not in raw
        elif path.endswith('.html'):
            page = pages['/' + path.removesuffix('index.html')] = Page(root / path, atlas_page=path == 'atlas/index.html', connections_page=path == 'atlas/conexiones/index.html', lexical_page=path == 'atlas/huellas-lexicas/index.html', textual_page=path == textual_path, torres_page=path == 'deep/torres/index.html')
            assert page.meta['robots'] == 'index, follow' and page.meta['s73-build'] == 'public'
            assert page.icons == [
                {'rel': 'icon', 'type': 'image/png', 'sizes': '32x32', 'href': '/favicon-32x32.png'},
                {'rel': 'icon', 'type': 'image/svg+xml', 'sizes': 'any', 'href': '/favicon.svg'},
                {'rel': 'apple-touch-icon', 'sizes': '180x180', 'href': '/apple-touch-icon.png'},
            ], path
            assert page.og_images == (['https://sacra73.com/brand/logo-1024.png'] if path == 'index.html' else []), path
            privacy = path == 'privacidad/index.html'
            assert EXTERNAL - PRIVACY_LINKS <= set(page.links), path
            assert set(page.links) & PRIVACY_LINKS == (PRIVACY_LINKS if privacy else set()), path
            assert page.links.count('/privacidad/') == (1 if privacy else 2), path
            assert ('id="privacy"' in raw) == privacy
            assert ('Responsable: Jesús Erro' in raw) == privacy
            assert ('analytics-card' in raw) != privacy
            assert {'analytics-notice', 'analytics-change', 'analytics-status', 'analytics-accept', 'analytics-decline'} <= page.ids
            atlas_back = path.startswith(('atlas/lugares/', 'atlas/acontecimientos/', 'atlas/personajes/', 'atlas/grafo/')) or path in (
                textual_path, 'atlas/similitud/index.html', 'atlas/conexiones/index.html', 'atlas/huellas-lexicas/index.html')
            assert page.links.count('/atlas/') == (2 if atlas_back else 1), path  # one shared top-navigation link
            assert 'Sin afiliación ni respaldo oficial de la Iglesia.' in raw
            assert 'Sacra73 no presenta una traducción nueva.' in raw
            if path == 'deep/index.html' or path.startswith('read/webc/'):
                assert page.scripts == ['/analytics.js', '/continuity.js']
            elif path == 'deep/torres/index.html':
                assert page.scripts == ['/analytics.js', '/torres-index.js']
            else:
                assert page.scripts == ['/analytics.js'] + (['/home-search.js'] if path == 'index.html' else ['/similarity-ranking.js', '/similarity.js'] if path == 'atlas/similitud/index.html' else ['/similarity-ranking.js', '/text-similarity.js'] if path == textual_path else [])
            assert page.meta['referrer'] == 'no-referrer'
            assert page.csp == ("default-src 'none'; style-src 'self' 'unsafe-inline'; base-uri 'none'; form-action 'none'"
                                "; img-src 'self'; script-src 'self' https://analytics.jesuserro.com; connect-src 'self' https://analytics.jesuserro.com")
            if path == 'deep/torres/index.html':
                assert all(raw.count(f'href="{source}"') == 1 for source in TORRES_SOURCES) and TORRES_PDM in raw
                assert '1334/1334' in raw and '73 libros' in raw and 'Solo Nuevo Testamento' not in raw
                assert 'no es una licencia ni una garantía' in raw
                assert 'torres-books' in raw and 'torres-chapters' in raw and 'deep-books' not in raw
                for marker in ('source_scan', 'ficha_source', 'ficha', 'Scriptura', 'iiif', 'escaneo', 'recorte', '/home/', str(Path('.local') / 'share')):
                    assert marker not in raw, marker
            else:
                assert 'archive.org' not in raw
                assert 'creativecommons.org/publicdomain/mark/1.0/' not in raw
            if path.startswith('read/torres/'):
                code = path.split('/')[2].upper()
                linked = f'/deep/torres/#book-{code.lower()}' in raw
                assert linked, path
            elif path not in {'deep/index.html', 'deep/torres/index.html'}:
                assert '/deep/torres/' not in raw, path
    assert len(pages) == PROFILE['pages'] == 160 + IDENTITIES
    pages.pop('/read/')
    assert all('/read/' not in page.links for page in pages.values())
    assert all(not page.atlas and not page.totals for url, page in pages.items() if url != '/atlas/')
    check_atlas(pages['/atlas/'], observatory, canon, catalogue, books, reference)
    assert pages['/atlas/'].links.count('/atlas/conexiones/') == 1
    assert all('/atlas/conexiones/' not in page.links for url, page in pages.items() if url != '/atlas/')
    check_navigation(pages)
    check_characters(pages, root)
    check_events(pages, root)
    check_places(pages, root)
    check_graph(pages, root)
    check_connections(root / 'atlas/conexiones/index.html', books, locators, catalogue)
    assert pages['/atlas/'].links.count('/atlas/huellas-lexicas/') == 1
    assert all('/atlas/huellas-lexicas/' not in page.links for url, page in pages.items() if url != '/atlas/')
    check_lexical(root / 'atlas/huellas-lexicas/index.html', canon, torres_books, numbered)
    textual_route = '/atlas/similitud-textual/'
    assert pages['/atlas/'].links.count(textual_route) == 1
    assert all(page.links.count(textual_route) == (url == '/atlas/similitud/') for url, page in pages.items() if url != '/atlas/')
    check_text_similarity(root / textual_path, canon, catalogue, torres_books, numbered)
    sim = pages['/atlas/similitud/']
    assert pages['/atlas/'].links.count('/atlas/similitud/') == 1
    assert all(page.links.count('/atlas/similitud/') == (url == textual_route) and not page.sim_cells and not page.sim_rows and page.sim_meta is None
               for url, page in pages.items() if url not in ('/atlas/', '/atlas/similitud/'))
    assert sim.sim_meta == {'id': 'similarity-matrix', 'data-method': 's73.sim.structure/1',
                            'data-source-sha256': PROFILE['sha256']['S73_PUBLIC_OBSERVATORY']}
    rows = {r['outline'].split('.')[-1].upper(): r for r in csv.DictReader(observatory.splitlines()) if r['outline_type'] == 'reference'}
    assert [r['data-book'] for r in sim.sim_rows] == canon
    assert sim.sim_cols == [catalogue[code][1] for code in canon]
    assert [r['data-name'] for r in sim.sim_rows] == sim.sim_cols
    def features(code):
        r = rows[code]
        q1, q3 = Fraction(r['leaf_units_q1']), Fraction(r['leaf_units_q3'])
        return [Fraction(r[k]) for k in ('witness_units', 'leaves_per_100_witness_units', 'max_depth')] + [(q3-q1)/(q3+q1) if q3+q1 else 0]
    for r in sim.sim_rows:
        code = r['data-book']
        assert all(abs(a-float(b)) < 1e-12 for a,b in zip(json.loads(r['data-metrics']), features(code), strict=True))
        assert Fraction(r['data-q1']) == Fraction(rows[code]['leaf_units_q1'])
        assert Fraction(r['data-q3']) == Fraction(rows[code]['leaf_units_q3'])
    assert [(c['data-a'], c['data-b']) for c in sim.sim_cells] == [(a,b) for a in canon for b in canon]
    scores = {}
    for c in sim.sim_cells:
        a,b = c['data-a'],c['data-b']
        x,y = features(a),features(b)
        components = [min(u,v)/max(u,v) if max(u,v) else 1 for u,v in zip(x[:3], y[:3])] + [1-abs(x[3]-y[3])]
        score = float(c['data-score'])
        assert all(0 <= actual <= 1 and abs(actual-float(expected)) < 1e-12 for actual,expected in zip(json.loads(c['data-components']),components,strict=True))
        assert 0 <= score <= 100 and abs(score-float(sum(components)*25)) < 1e-10
        assert 'tabindex' not in c
        scores[a,b] = score
    assert len(scores) == 5329 and all(scores[a,a] == 100 for a in canon)
    assert all(scores[a,b] == scores[b,a] for a,b in scores)
    assert len({tuple(sorted((a,b))) for a,b in scores if a != b}) == 2628
    for a,b,expected in [('MAT','MRK',72.8),('MAT','LUK',83.5),('GEN','EXO',82.9)]:
        assert abs(scores[a,b]-expected) < .1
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
    for url, page in pages.items():
        for link in page.links:
            if link in page.places_external:
                continue
            if link in EXTERNAL or (url == '/atlas/' and link in ATLAS_EXTERNAL) or (url == '/atlas/conexiones/' and link in CONNECTIONS_EXTERNAL) or (url == '/deep/torres/' and link in TORRES_EXTERNAL):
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
            assert f'/deep/#book-{code.lower()}' in page.links, (edition, code)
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
    starts = Counter(row['native_locators'][0] for row in reference)
    expected_targets = defaultdict(dict)
    for row in reference:
        start = row['native_locators'][0]
        if starts[start] == 1:
            code = locators[start]['book'].lower()
            expected_targets[f'/read/webc/{code}/'][start] = row['id']
    ranges = defaultdict(list)
    for row in reference:
        ranges[frozenset(row['native_locators'])].append(row['id'])
    chapter_matches = 0
    for code, chapters in books.items():
        for label, units in chapters.items():
            matches = ranges[frozenset(unit['locator'] for unit in units)]
            if len(matches) == 1:
                expected_targets[f'/read/webc/{code.lower()}/']['chapter-' + label] = matches[0]
                chapter_matches += 1
    assert chapter_matches == 558
    assert sum(count == 1 for count in starts.values()) == 2262
    for url, page in pages.items():
        assert page.index_targets == expected_targets[url], url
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
    # Exactly two whole-book edition links on each of the 73 canonical roots, in canonical order, nowhere else.
    roots = [node for node in tree.values() if node['parent'] is None]
    assert [node['book'] for node in roots] == canon
    for node in roots:
        code = node['book'].lower()
        assert node['editions'] == [('torres', f'/read/torres/{code}/', 'es'), ('webc', f'/read/webc/{code}/', 'en')], code
    assert sum(len(node['editions']) for node in tree.values()) == 146
    assert all('book-' + node['book'].lower() in pages['/deep/'].ids for node in roots)
    preview = json.loads((root / 'version.json').read_bytes())
    expected_preview = {'commit': os.environ['S73_PREVIEW_COMMIT'], 'build_id': os.environ['S73_PREVIEW_BUILD_ID']} if 'S73_PREVIEW_COMMIT' in os.environ else None
    assert preview == {'schema': 's73-preview-identity/1', 'preview': expected_preview}
    assert pages['/'].meta.get('s73-preview') == (' '.join(expected_preview.values()) if expected_preview else None)
    check_torres_index(root / 'deep/torres/index.html', pages, torres_books, canon)
    print(f'{len(files)} allowlisted files; {PROFILE["pages"]} pages; 5329 structural similarity cells independently verified; structural atlas: 73 reference books (3 alternatives excluded), 35547 WEBC native positions, 2768 terminal leaves, every card metric equal to the pinned observatory CSV and the published reference outline; {len(DOWNLOADS)} pinned release download links on the home page only; Torres Amat 73 books, 1334 chapters, 35807 numbered units and WEBC 73 books, 1328 chapters, 35408 numbered + 139 structural units in exact source order; 3401 canonical nodes with WEBC links, 73x2 root-only whole-book edition links, /read/ compatibility alias, exact search assets, all links and preview identity verified; Torres Amat native index 73 books and 1334/1334 chapters.')


class TorresIndexPage(HTMLParser):
    """Collect the rendered index; text is gathered per marked paragraph."""

    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}

    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.books, self.chapters, self.selector, self.general = {}, [], [], {}
        self.book = self.chapter = self.part = self.paratext = self.general_id = None
        self.capture = None
        self.stack = []
        self.feed(path.read_text(encoding='utf-8'))

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag in self.VOID:
            return
        opened = None
        if tag == 'nav' and attrs.get('aria-label') == 'Vistas de índices':
            opened = 'selector'
        elif tag == 'details' and 'data-torres-book' in attrs:
            opened, self.book = 'book', {'printed_title': None, 'paratexts': []}
            assert attrs['data-torres-book'] not in self.books
            self.books[attrs['data-torres-book']] = self.book
        elif tag == 'li' and 'data-torres-chapter' in attrs:
            opened = 'chapter'
            self.chapter = {'locator': attrs['data-torres-chapter'], 'label': attrs['data-chapter'],
                            'first': attrs['data-first'], 'last': attrs['data-last'],
                            'heading': None, 'argument': None, 'parts': [], 'links': [], 'nulls': []}
            self.chapters.append(self.chapter)
        elif tag == 'li' and 'data-part' in attrs:
            opened = 'part'
            self.part = {'kind': attrs['data-part'], 'anchor': attrs['data-anchor'],
                         'end': attrs.get('data-end'), 'position': attrs['data-position'], 'text': None}
            self.chapter['parts'].append(self.part)
        elif tag == 'details' and 'data-paratext' in attrs:
            opened, self.paratext = 'paratext', {'kind': attrs['data-paratext'], 'paragraphs': []}
            self.book['paratexts'].append(self.paratext)
        elif tag == 'details' and 'data-general-paratext' in attrs:
            opened = 'general'
            self.general_id = attrs['data-general-paratext']
            self.general[self.general_id] = []
        if tag == 'a':
            if 'selector' in self.stack:
                self.selector.append([attrs.get('href'), ''])
            elif self.chapter is not None:
                self.chapter['links'].append(attrs['href'])
        if tag == 'p':
            if self.chapter is not None:
                for key, name in (('data-printed-heading', 'heading'), ('data-argument', 'argument'), ('data-part-text', 'part')):
                    if key in attrs:
                        self.capture = name
                        self.buffer = ''
                for key in ('data-null-heading', 'data-null-argument'):
                    if key in attrs:
                        self.chapter['nulls'].append(key)
            for key, name in (('data-paragraph', 'paragraph'), ('data-printed-title', 'title')):
                if key in attrs:
                    self.capture = name
                    self.buffer = ''
        self.stack.append(opened or tag)

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        closed = self.stack.pop()
        if tag == 'p' and self.capture:
            if self.capture in ('heading', 'argument'):
                self.chapter[self.capture] = self.buffer
            elif self.capture == 'part':
                self.part['text'] = self.buffer
            elif self.capture == 'title':
                self.book['printed_title'] = self.buffer
            elif self.general_id:
                self.general[self.general_id].append(self.buffer)
            else:
                self.paratext['paragraphs'].append(self.buffer)
            self.capture = None
        if closed == 'book':
            self.book = None
        elif closed == 'chapter':
            self.chapter = None
        elif closed == 'part':
            self.part = None
        elif closed == 'paratext':
            self.paratext = None
        elif closed == 'general':
            self.general_id = None

    def handle_data(self, data):
        if self.capture:
            self.buffer += data
        elif self.selector and 'selector' in self.stack:
            self.selector[-1][1] += data


def check_torres_index(path, pages, torres_books, canon):
    raw = (WEB / 'data/torres-native-index.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == TORRES_INDEX_SHA256
    approval = (WEB.parent / 'releases/v0.11.3-torres-paratext-approval.json').read_bytes()
    assert hashlib.sha256(approval).hexdigest() == TORRES_APPROVAL_SHA256
    decision = json.loads(approval)
    assert decision['decision'] == 'S73-20261229-TORRES-PARATEXT-01'
    assert decision['artifact']['sha256'] == TORRES_INDEX_SHA256
    assert decision['artifact']['path'] == 'web/data/torres-native-index.json'
    data = json.loads(raw)
    fields = decision['artifact']['fields']
    assert data['schema'] == 's73.torres.native-index/2' and data['edition'] == 'es-torres-amat-1884'
    assert list(data) == fields['top'] and list(data['source']) == fields['source']
    assert all(list(item) == fields['volume'] for item in data['source']['volumes'])
    assert list(data['omissions']) == fields['omissions']
    assert data['omissions'] == {'printed_title': [], 'book_paratext': []}
    assert Counter(item['kind'] for book in data['books'] for item in book['paratexts']) == decision['artifact']['book_paratexts']
    assert 'data-omissions' not in path.read_text(encoding='utf-8')
    page = TorresIndexPage(path)
    assert [href for href, _ in page.selector] == ['/deep/', '/deep/torres/']
    assert [text.strip() for _, text in page.selector] == ['Sacra73 · Índice canónico', 'Torres Amat']
    deep = pages['/deep/']
    assert '/deep/torres/' in deep.links and '/deep/webc/' not in deep.links
    index_page = pages['/deep/torres/']
    assert '/deep/webc/' not in index_page.links
    assert TORRES_EXTERNAL <= set(index_page.links)
    # Canonical order comes from the published reference outline, not from the artifact.
    order = [book['code'] for book in data['books']]
    assert list(page.books) == order == canon and len(order) == 73
    rows = [chapter for book in data['books'] for chapter in book['chapters']]
    assert [chapter['locator'] for chapter in page.chapters] == [row['locator'] for row in rows]
    assert len(rows) == 1334
    assert [row['locator'] for row in rows if row['heading'] is None] == NULL_HEADINGS
    assert [row['locator'] for row in rows if row['argument'] is None] == NULL_ARGUMENTS
    rendered = dict(zip((row['locator'] for row in rows), page.chapters, strict=True))
    verses_checked = 0
    for book in data['books']:
        assert list(book) == fields['book']
        released = torres_books[book['code']]
        assert book['native'] == released['native']
        shown = page.books[book['code']]
        assert shown['printed_title'] == (book['printed_title'] and ' '.join(book['printed_title']))
        assert all(list(item) == fields['book_paratext'] for item in book['paratexts'])
        assert shown['paratexts'] == [{'kind': item['kind'], 'paragraphs': item['paragraphs']} for item in book['paratexts']]
        reader = f"/read/torres/{book['code'].lower()}/"
        reader_page = pages[reader]
        assert f"/deep/torres/#book-{book['code'].lower()}" in reader_page.links
        assert f"book-{book['code'].lower()}" in index_page.ids
        for row, corpus in zip(book['chapters'], released['chapters'], strict=True):
            assert list(row) == fields['chapter']
            verses = [f"{released['native']}.{corpus['label']}.{verse}" for verse, _ in corpus['verses']]
            verses_checked += len(verses)
            assert row['locator'] == f"{released['native']}.{corpus['label']}"
            assert row['first'] == verses[0] and row['last'] == verses[-1]
            chapter = rendered[row['locator']]
            assert (chapter['label'], chapter['first'], chapter['last']) == (corpus['label'], row['first'], row['last'])
            assert chapter['heading'] == row['heading'] and chapter['argument'] == row['argument']
            assert chapter['nulls'] == [key for key, value in (('data-null-heading', row['heading']), ('data-null-argument', row['argument'])) if value is None]
            expected = []
            assert len(chapter['parts']) == len(row['parts'])
            for part, shown_part in zip(row['parts'], chapter['parts'], strict=True):
                assert list(part) == fields['part']
                assert shown_part == {key: part[key] for key in ('kind', 'anchor', 'end', 'position', 'text')}
                assert part['anchor'] in verses and (part['end'] is None or part['end'] in verses)
                expected += [f"{reader}#{locator}" for locator in (part['anchor'], part['end']) if locator]
            expected += [f"{reader}#chapter-{corpus['label']}", f"{reader}#{row['first']}", f"{reader}#{row['last']}"]
            assert chapter['links'] == expected, row['locator']
            assert all(link.split('#')[1] in reader_page.ids for link in expected), row['locator']
    assert verses_checked == 35807
    assert [list(item) == fields['general_paratext'] for item in data['general_paratexts']] == [True, True]
    assert page.general == {item['id']: item['paragraphs'] for item in data['general_paratexts']}
    # Every New Testament row published in v0.11.0 stays identical.
    previous = (WEB / 'data/torres-nt-index.json').read_bytes()
    assert hashlib.sha256(previous).hexdigest() == NT_SHA256
    full = {row['locator']: row for row in rows}
    for row in json.loads(previous)['chapters']:
        assert {key: full[row['locator']][key] for key in row} == row, row['locator']
    print('Torres Amat native index: digest, schema, 73 books, 1334/1334 headings and arguments, native ranges, printed parts, paratexts, same-edition anchors and 260 unchanged NT rows verified.')


if __name__ == '__main__':
    main()
