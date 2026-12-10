#!/usr/bin/env python3
"""Explicit release dates, not build dates. Run --date YYYY-MM-DD --all or --paths ... ."""
from pathlib import Path
from functools import lru_cache
import argparse,datetime,hashlib,json,re
from azuma_hosted_assets import get_hosted_images

ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/'page-updates.json'


@lru_cache(maxsize=1)
def discovery_catalog(path, revision):
 return json.loads(path.read_text())


def hash_hosted_images(path, source, checksum):
 illustration = re.search(r'<figure class="episode-print">\s*<img\b[^>]*\ssrc="([^"]+)"', source)
 share = re.search(r'<meta property="og:image" content="([^"]+)">', source)
 remote_illustration = illustration and re.match(r'^(?:https?:)?//', illustration[1])
 remote_share = share and not share[1].startswith('https://djnaoyaman.github.io/kuranpo/azumakagami/cards/')
 if not (remote_illustration or remote_share):
  return
 name = Path(path).name
 if not re.fullmatch(r'\d{3,}\.html', name):
  raise ValueError(path + ' に話別の画像配信記録は指定できません')
 catalog_path = ROOT / 'notes/azumakagami/discovery.json'
 catalog = discovery_catalog(catalog_path, catalog_path.stat().st_mtime_ns)
 record = catalog[name]
 hosted = get_hosted_images(record, int(Path(name).stem))
 if not (hosted and illustration and share and (illustration[1], share[1]) ==
         (hosted.illustration.url, hosted.share_card.url)):
  raise ValueError(path + ' の画像URLが配信記録と不一致')
 checksum.update(b'\x00hosted-images-v1\x00')
 checksum.update(json.dumps(record['hosted_images'], sort_keys=True, separators=(',', ':')).encode())


def pages():
 folders = [ROOT, ROOT/'knowledge', ROOT/'azumakagami', ROOT/'azumakagami-studies']
 return sorted(p.relative_to(ROOT).as_posix() for folder in folders for p in folder.glob('*.html'))
def normalize(s):
 s=re.sub(r'(最終更新</dt><dd>)[^<]+',r'\1@UPDATE_DATE@',s)
 s=re.sub(r'(最終更新：)\d{4}年\d+月\d+日',r'\1@UPDATE_DATE@',s)
 return re.sub(r'("dateModified"\s*:\s*")[^"]+',r'\1@UPDATE_DATE@',s)
def fingerprint(path):
 source=(ROOT/path).read_text();h=hashlib.sha256(normalize(source).encode())
 if path.startswith('azumakagami-studies/'):
  for asset in ['azumakagami-studies/style.css', 'azumakagami-studies/app.js', 'assets/kuranpo-logo.svg']:
   h.update(asset.encode());h.update((ROOT/asset).read_bytes())
  return h.hexdigest()
 if path.startswith('azumakagami/'):
  assets = ['azumakagami/reading.css', 'azumakagami/reading.js', 'azumakagami/frame.css', 'azumakagami/frame.js',
            'assets/brand.css', 'assets/kuranpo-logo.svg', 'assets/monochrome.css', 'assets/monochrome.js']
  for image in dict.fromkeys(re.findall(r'<img\b[^>]*?\bsrc="([\w.-]+\.webp)"', source)):
   assets.append("azumakagami/"+image)
  card = re.search(r'<meta property="og:image" content="https://djnaoyaman\.github\.io/kuranpo/(azumakagami/cards/[\w.-]+\.jpg)">', source)
  if card:
   assets.append(card[1])
  for asset in assets:
   h.update(asset.encode());h.update((ROOT/asset).read_bytes())
  hash_hosted_images(path,source,h)
  return h.hexdigest()
 if 'href="assets/reading-layout.css"' in source:
  h.update(b'assets/reading-layout.css');h.update((ROOT/'assets/reading-layout.css').read_bytes())
 if 'href="assets/essay.css"' in source:
  h.update(b'assets/essay.css');h.update((ROOT/'assets/essay.css').read_bytes())
 for shared in ['assets/monochrome.css','assets/monochrome.js','assets/brand.css','assets/kuranpo-logo.svg']:
  h.update(shared.encode());h.update((ROOT/shared).read_bytes())
 if path=='index.html':
  for asset in ['assets/walk-gallery.css','assets/walk-gallery.js','assets/walk-photos.json','assets/walk-motion.js','assets/home-color-photo.css','assets/home-color-photo.js']:
   h.update(asset.encode());h.update((ROOT/asset).read_bytes())
 return h.hexdigest()
def stamp(path,date):
 d=datetime.date.fromisoformat(date);label=f'{d.year}年{d.month}月{d.day}日';p=ROOT/path;s=p.read_text()
 s=re.sub(r'(最終更新</dt><dd>)[^<]+',lambda m:m[1]+label,s)
 s=re.sub(r'(最終更新：)\d{4}年\d+月\d+日',lambda m:m[1]+label,s)
 s=re.sub(r'("dateModified"\s*:\s*")[^"]+',lambda m:m[1]+date,s);p.write_text(s)
def check(paths=None):
 data=json.loads(MANIFEST.read_text())['pages'];assert set(data)==set(pages()),'Update manifest route set'
 for path in (data if paths is None else paths):
  entry=data[path]
  s=(ROOT/path).read_text();d=datetime.date.fromisoformat(entry['modified']);label=f'{d.year}年{d.month}月{d.day}日'
  assert re.findall(r'最終更新</dt><dd>([^<]+)',s)==[label],path+' visible date mismatch'
  assert all(v==label for v in re.findall(r'最終更新：(\d{4}年\d+月\d+日)',s)),path+' secondary date mismatch'
  assert all(v==entry['modified'] for v in re.findall(r'"dateModified"\s*:\s*"([^"]+)"',s)),path+' JSON-LD date mismatch'
  assert fingerprint(path)==entry['source_sha256'],path+' changed: stamp its real release date before publication'
 print(f'PASS: {len(data) if paths is None else len(paths)} page dates, existing JSON-LD and source fingerprints agree')
def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--check',action='store_true');a.add_argument('--date');g=a.add_mutually_exclusive_group();g.add_argument('--all',action='store_true');g.add_argument('--paths',nargs='+');args=a.parse_args()
 if args.check:return check(args.paths)
 if not args.date or not (args.all or args.paths):a.error('Explicit --date and --all / --paths required; dates never advance merely on build')
 datetime.date.fromisoformat(args.date)
 data=json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {'schema':1,'pages':{}}
 for path in (pages() if args.all else args.paths):
  if path not in pages():a.error('Not a public page: '+path)
  stamp(path,args.date);data['pages'][path]={'modified':args.date,'source_sha256':fingerprint(path)}
 MANIFEST.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n');check(args.paths)
if __name__=='__main__':main()

