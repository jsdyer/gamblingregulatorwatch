"""Collect four public directories. Never follow commercial site links."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from lxml import html
from public_register_io import download, write_output

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    'aglc': dict(
        name='Alberta Gaming, Liquor and Cannabis (AGLC)', jurisdiction='Alberta, Canada',
        role='AGLC registers and regulates operators. Alberta iGaming Corporation (AiGC) signs operating agreements and publishes the site directory.',
        register_url='https://www.abigaming.ca/operators/registered-igaming-sites',
        context_url='https://aglc.ca/igaming', context_label='How Alberta registration works',
        listing_label='Online site listings', lookup='Who operates each Alberta site?',
        coverage='Each row is a site in the AiGC directory. Search by site, published host or operator. Several sites can name one operator or share a host. We preserve the operator wording, so spelling variants can count separately. The directory does not establish individual licence numbers, fees paid or enforcement history.'),
    'mgcb': dict(
        name='Michigan Gaming Control Board', jurisdiction='Michigan, United States',
        role='The board pairs casinos with authorized online platforms. A casino, a tribal community and a technology provider can have different names.',
        register_url='https://www.michigan.gov/mgcb/internet-gaming-and-fantasy-contests/authorized-online-gaming-and-sports-betting-platform-providers-in-michigan',
        listing_label='Casino listings', lookup='Which casino is behind a Michigan platform?',
        coverage='Each row follows a casino heading in the board’s online directory. It shows the platform, activities and tribe where listed. The casino heading can be a public name. This list cannot establish the legal owner of every brand or permission outside Michigan.'),
    'ngc': dict(
        name='Nevada Gaming Commission', jurisdiction='Nevada, United States',
        role='The Commission publishes a short list of licensed interactive gaming operators.',
        register_url='https://www.gaming.nv.gov/gaming-commission/online-gaming',
        listing_label='Interactive gaming listings', lookup='Which interactive gaming operators does Nevada list?',
        coverage='Each row pairs the listed brand and company. This narrow directory excludes the broader population of physical casinos and sports books. A listed website does not establish which services are operating today.'),
    'njccc': dict(
        name='New Jersey Casino Control Commission', jurisdiction='New Jersey, United States',
        role='The Commission lists Atlantic City casino hotels, their licensees and a separate category for internet gaming affiliates.',
        register_url='https://nj.gov/casinos/services/info/',
        context_url='https://www.njoag.gov/about/divisions-and-offices/division-of-gaming-enforcement-home/internet-gaming-sites/',
        context_label='Check approved New Jersey internet gaming sites with the Division of Gaming Enforcement',
        listing_label='Licensee and affiliate entries', lookup='Who holds the Atlantic City casino licences?',
        coverage='Each hotel entry identifies a physical casino licensee. A hotel can have separate management and owner licences. Parent companies have their own labels. Internet affiliates appear separately. Check approved online sites separately with the Division of Gaming Enforcement.'),
}


def clean(value):
    return ' '.join(value.split())


def one(values):
    if len(values) != 1 or not clean(values[0]):
        raise ValueError('Missing or ambiguous directory field')
    return clean(values[0])


def alberta(doc):
    for card in doc.xpath('//article[contains(concat(" ", normalize-space(@class), " "), " operator-card ")]'):
        name = one(card.xpath('.//template//h3/text()'))
        body = clean(' '.join(card.xpath('.//template//*[contains(@class,"operator-details_about-body")]//text()')))
        # Prefer the labelled credit when marketing text also mentions an operator.
        parts = re.split(r'\bOperated by\s*:\s*', body, flags=re.I)
        if len(parts) == 1:
            parts = re.split(r'\bOperated by\s+', body, flags=re.I)
        if len(parts) != 2 or not 1 <= len(parts[1]) <= 180:
            raise ValueError('Review Alberta operator attribution for '+name)
        host = urlsplit(one(card.xpath('.//template//a[not(ancestor::p)]/@href'))).hostname
        if not host or '.' not in host:
            raise ValueError('Missing published host')
        yield dict(entity=parts[1], name=name, domain=host, status='AiGC site listing',
                   scope='Published host · '+host)


def michigan(doc):
    for card in doc.xpath('//*[contains(concat(" ",normalize-space(@class)," ")," accordion-item ")]'):
        casino = one(card.xpath('.//h3/text()'))
        fields = {}
        for item in card.xpath('.//li'):
            label, _, value = clean(item.text_content()).partition(':')
            if label in ('Platform Provider','Platform Providers','Authorized Activities','Tribe'):
                key = label.removesuffix('s') if label == 'Platform Providers' else label
                if key in fields or not value.strip():
                    raise ValueError('Ambiguous Michigan entry')
                fields[key] = value.strip()
        tribe = fields.get('Tribe')
        yield dict(entity=casino, name=fields['Platform Provider'], tribe=tribe,
                   status='Online platform listed for this casino', operator_licence=False,
                   scope='Activities · '+fields['Authorized Activities']+(' · Tribe · '+tribe if tribe else ''))


def nevada(doc):
    table, = doc.xpath('//table[caption[contains(.,"Operators of Interactive Gaming")]]')
    for row in table.xpath('./tbody/tr'):
        match = re.fullmatch(r'(.+) \(([^()]+)\)', clean(row.xpath('./td')[0].text_content()))
        if not match:
            raise ValueError('Review Nevada licensee wording')
        host = urlsplit(one(row.xpath('./td[2]//a/@href'))).hostname
        if not host:
            raise ValueError('Missing Nevada host')
        yield dict(entity=match[2], name=match[1], domain=host,
                   status='Listed interactive gaming operator', scope='Published host · '+host)


def new_jersey(doc):
    for card in doc.xpath('//*[@class="CollapsiblePanel"]'):
        name = one([''.join(card.xpath('./div[@class="CollapsiblePanelTab"]/text()'))])
        content, = card.xpath('./div[@class="CollapsiblePanelContent"]')
        for br in content.xpath('.//br'):
            br.tail = '\n'+(br.tail or '')
        lines = [clean(line) for line in content.text_content().splitlines() if clean(line)]
        if lines and lines[0].startswith('Affiliate of:'):
            yield dict(entity=name, name=one([lines[0].partition(':')[2]]),
                       status='Internet gaming affiliate', scope='Affiliated Atlantic City hotels',
                       operator_licence=False)
            continue
        matches = 0
        for i, line in enumerate(lines):
            if not line.startswith('Casino Licensee'):
                continue
            role, _, entity = line.partition(':')
            parent = next((v for v in lines[i+1:] if v.startswith(('Parent Company','Casino Licensee'))), '')
            if not parent.startswith('Parent Company:'):
                raise ValueError('Missing New Jersey parent attribution')
            company = one([parent.partition(':')[2]])
            matches += 1
            yield dict(entity=one([entity]), name=name, parent_company=company,
                       status='Physical casino · '+role, scope='Parent company · '+company)
        if not matches:
            raise ValueError('Unrecognized New Jersey entry')


def capture(rid, raw, observed, previous=0):
    doc = html.fromstring(raw, parser=html.HTMLParser(encoding='utf-8'))
    rows = list({'aglc':alberta, 'mgcb':michigan, 'njccc':new_jersey, 'ngc':nevada}[rid](doc))
    if not rows or len(rows) < previous * .75:
        raise ValueError('Empty directory or large drop. Review the source before replacing the snapshot.')
    if len({(r['entity'], r['name'], r['status']) for r in rows}) != len(rows):
        raise ValueError('Duplicate directory entry')
    meta = SOURCES[rid]
    for row in rows:
        row.update(date=observed, date_basis='observed', url=meta['register_url'])
    return dict(id=rid, **meta, checked_at=observed, licences=rows, actions=[],
                source_versions={'licences':dict(observed=observed, sha256=hashlib.sha256(raw).hexdigest())})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('id', choices=SOURCES)
    args = parser.parse_args()
    path = ROOT/'sources'/(args.id+'.json')
    old = len(json.loads(path.read_text())['licences']) if path.exists() else 0
    raw = download(SOURCES[args.id]['register_url'])
    result = capture(args.id, raw, datetime.now(timezone.utc).date().isoformat(), old)
    write_output(result, path)
    print(args.id, len(result['licences']))
