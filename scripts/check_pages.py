"""Check that every submitted result resolves to a complete, source-linked HTML page."""
from pathlib import Path
from lxml import html
from xml.etree import ElementTree as ET
from urllib.parse import urlsplit
import json
import re
from model import PAUSED, read, edition
root=Path(__file__).resolve().parents[1]/"dist"
site="https://coolcode.ca/gamblingregulatorwatch/"
ed=json.loads((root/"data/edition.json").read_text())
sitemap=[item.text for item in ET.parse(root/"sitemap.xml").findall('.//{*}loc')]
assert len(sitemap)==len(set(sitemap))
if "tobique" in PAUSED:
 status=read(root/"data/status.json")
 assert status["paused_sources"]["tobique"]["homepage"] == "https://thetgc.ca/"
 assert "tobique" not in status["source_checks"] and "tobique" not in read(root/"data/warnings.json")
 assert all(reg["id"] != "tobique" for reg in ed["regulators"])
 assert not (root/"tobique.js").exists()
 archive = edition([read(root.parent/"sources/tobique.json")], read(root.parent/"sources/identities.json"))
 live = {op["slug"] for op in ed["operators"]}
 paths = ["regulators/tobique/", "records/warnings/tobique/"]
 paths.extend("records/"+op["slug"]+"/" for op in archive["operators"] if op["slug"] not in live)
 for path in paths:
  doc = html.fromstring((root/path/"index.html").read_text())
  assert site+path not in sitemap and doc.xpath('//meta[@name="robots" and @content="noindex"]'), path
  assert doc.xpath('//a[@href="https://thetgc.ca/"]'), path
 for path in root.rglob("*"):
  if path.suffix in {".json", ".html", ".js", ".mjs", ".xml"}:
   text = path.read_text()
   if "thetgc.ca" in text:
    assert not re.search(r"""thetgc\.ca(?!/["'])""", text, re.I), path
# Individual profiles can be opened directly, including ones outside the sitemap.
icon = root / "favicon.svg"
assert icon.is_file() and ET.parse(icon).getroot().tag == "{http://www.w3.org/2000/svg}svg"
seen = {}
for page in root.rglob("*.html"):
 head = html.fromstring(page.read_text().partition("</head>")[0])
 for field in ("//title", '//meta[@name="description"]/@content'):
  value = head.xpath("string("+field+")").strip().casefold()
  assert value, (page,field)
  key = (field, value)
  assert key not in seen, (field, page, seen.get(key))
  seen[key] = page

 links = head.xpath('//link[@rel="icon"]/@href')
 assert len(links) == 1 and (page.parent / urlsplit(links[0]).path).resolve() == icon, page
n=0
for u in sitemap:
 p=root/u.removeprefix(site)/"index.html"
 d=html.fromstring(p.read_bytes().decode())
 assert d.xpath('count(//h1)') == 1, u
 assert d.xpath('string(//link[@rel="canonical"]/@href)') == u,u
 assert len(d.xpath('string(//title)'))>12,u
 assert len(d.xpath('string(//meta[@name="description"]/@content)'))>15,u
 for href in d.xpath('//a[@href]/@href'):
  s=urlsplit(href)
  if s.netloc or s.scheme or not s.path:continue
  dest=(p.parent/s.path).resolve()
  assert dest.is_relative_to(root),str(dest)
  assert dest.is_file() or (dest/"index.html").is_file(), str(dest)
 n+=1
directory=html.fromstring((root/'records/index.html').read_text())
assert len(directory.xpath('//ul[@class="record-index"]/li/a'))==len(ed["operators"])
assert all((root/'records'/op['slug']/'index.html').is_file() for op in ed['operators'])
# Each record should be reachable from every authority whose evidence it cites.
for reg in ed['regulators']:
 rid=reg['id']
 authority=html.fromstring((root/'regulators'/rid/'index.html').read_text())
 linked=set(authority.xpath('//a/@href'))
 for op in ed['operators']:
  if any(row['regulator']==rid for row in op['licences']+op['actions']):
   expected='../../records/'+op['slug']+'/'
   assert expected in linked,(rid,expected)
print('Verified',n,'sitemap entries and',len(ed['operators']),'directory links; stats',ed['stats'])
