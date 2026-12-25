from pathlib import Path
from html.parser import HTMLParser
import subprocess,os,re,json,hashlib
ROOT=Path(__file__).resolve().parents[1];BASE=os.environ.get('BASE_REF','65fd428ac08878258ee3bcbbdd1d7b5ec225978a')
def normalize_update_dates(s):
 s=re.sub(r'(最終更新</dt><dd>)[^<]+',r'\1@UPDATE_DATE@',s)
 s=re.sub(r'(最終更新：)\d{4}年\d+月\d+日',r'\1@UPDATE_DATE@',s)
 return re.sub(r'("dateModified"\s*:\s*")[^"]+',r'\1@UPDATE_DATE@',s)
# Published changes missing from the historical positional ledger use a
# stricter byte comparison with a pinned, source-linked public release.
PUBLISHED_PRESERVATION=json.loads((ROOT/'notes/editorial/published-preservation-20261206.json').read_text())['pages']
# Each authorized editorial replacement is reversible, scoped and source-linked.
EDITS=json.loads((ROOT/'notes/editorial/edits.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/profile-footer-edits.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/po-brand-edits.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/access-corrections.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/route-corrections.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/course-inventory-corrections.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/sharing-metadata.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/walk-gallery-edits.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/goryo-context-link.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/release-changelog-20261102.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/c7-kaido-source-20261102.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/walk-brake-20261102.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/c6-visit-sources-20261102.json').read_text())['changes']
EDITS+=json.loads((ROOT/'notes/editorial/c7-season-drill-20261102.json').read_text())['changes']
EDITS+=json.loads((ROOT/'notes/editorial/walk-ux-20261105.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/local-events.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/profile-origin.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/reading-accessibility-20261204.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/home-color-photo-20261204.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/home-season-photo-20261204.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/home-photo-parallax-20261204.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/home-photo-parallax-strong-20261204.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/dec04-public-notices-and-layout-ledger.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/essay-hojo-gumi.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/course-selection-background.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/essay-yoritomo-house.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/course-selection-colors.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/essay-five-views.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/essay-byline.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/azumakagami-discovery.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/azumakagami-frame.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/azumakagami-mobile.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/essay-azumakagami-mirror.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/essay-voice.json').read_text())
EDITS+=json.loads((ROOT/'notes/editorial/azumakagami-bookmarks.json').read_text())
# The current list is verified from the manuscripts by render_essays.py --check.
# Replay the original single-entry list before reversing the historical ledger.
first_section=next(e['after'] for e in EDITS if e['after'].startswith('<section class="read" id="essays"'))
essay_list=re.compile(r'(<section class="read" id="essays"[^>]*>.*?<ul class="read-list">)(.*?)(</ul>)',re.S)
first_entries=essay_list.search(first_section)[2]
# Reverse the explicit operator-information additions before using the
# existing pinned public hashes or the historical position-based ledger.
OPERATOR_EDITS=json.loads((ROOT/'notes/editorial/operator-information-20261225.json').read_text())
def before_editorial(path,s):
 for e in reversed(OPERATOR_EDITS):
  if e['path']!=path:continue
  assert e['sources'] and e['reason'] and e['occurrences']==1
  assert s.count(e['after'])==1, 'Operator information ledger mismatch: '+path
  s=s.replace(e['after'],e['before'],1)
 if path in PUBLISHED_PRESERVATION:
  normalized=normalize_update_dates(s)
  assert hashlib.sha256(normalized.encode()).hexdigest()==PUBLISHED_PRESERVATION[path]['sha256'], 'Published preservation mismatch: '+path
  return normalized
 if path=='index.html':
  s=essay_list.sub(lambda m:m[1]+first_entries+m[3],s,count=1)
 # Ledgers were recorded against the 2026-10-31 release-date rendering.
 # Date content is checked separately by the date contract; stabilize its
 # length before replaying positional edits, without touching historical dates.
 s=re.sub(r'("dateModified"\s*:\s*")[^"]+',r'\g<1>2026-10-31',s)
 s=re.sub(r'(最終更新</dt><dd>)[^<]+',r'\g<1>2026年10月31日',s)
 s=re.sub(r'(最終更新：)\d{4}年\d+月\d+日',r'\g<1>2026年10月31日',s)
 for e in reversed(EDITS):
  if e['path']!=path:continue
  assert e['sources'] and e['reason'], 'Unexplained editorial change: '+path
  assert len(e['before_offsets'])==e['occurrences'], 'Editorial scope count: '+path
  before=e.get('before')
  if before is None:
   source=subprocess.check_output(['git','show',e['before_ref']+':'+path],cwd=ROOT,text=True)
   before=source[e['before_source_start']:e['before_source_start']+e['before_length']]
   assert hashlib.sha256(before.encode()).hexdigest()==e['before_sha256'], 'Historical reference mismatch: '+path
  delta=len(e['after'])-len(before)
  for i,pos in reversed(list(enumerate(e['before_offsets']))):
   start=pos+i*delta; end=start+len(e['after'])
   assert s[start:end]==e['after'], 'Editorial ledger position mismatch: '+path
   s=s[:start]+before+s[end:]
 return s
class Audit(HTMLParser):
 def __init__(self,s):super().__init__(convert_charrefs=True);self.tokens=[];self.skip=0;self.feed(normalize_update_dates(s))
 def handle_starttag(self,t,a):
  a=dict(a)
  if t=='script' and ('data-theme-bootstrap'in a or a.get('src','').endswith('assets/monochrome.js')):self.skip=1;return
  if t=='link' and a.get('href','').endswith('assets/monochrome.css'):return
  if self.skip:return
  if t=='body':a.pop('data-page',None)
  self.tokens.append(('open',t,tuple(sorted(a.items()))))
 def handle_endtag(self,t):
  if self.skip:
   if t=='script':self.skip=0
   return
  self.tokens.append(('close',t))
 def handle_data(self,s):
  if not self.skip and s.strip():self.tokens.append(('text',s.strip()))
files=sorted(ROOT.glob('*.html'))+sorted((ROOT/'knowledge').glob('*.html'))
baseline_routes={p for p in subprocess.check_output(['git','ls-tree','-r','--name-only',BASE],cwd=ROOT,text=True).splitlines() if re.fullmatch(r'(?:knowledge/)?[^/]+\.html',p)}
assert baseline_routes=={f.relative_to(ROOT).as_posix() for f in files if not f.name.startswith('essay-')}
for f in files:
 if f.relative_to(ROOT).as_posix() not in baseline_routes:continue
 old=subprocess.check_output(['git','show',BASE+':'+str(f.relative_to(ROOT))],cwd=ROOT,text=True);new=f.read_text()
 path=f.relative_to(ROOT).as_posix()
 protected=before_editorial(path,new)
 if path not in PUBLISHED_PRESERVATION:
  assert Audit(old).tokens==Audit(protected).tokens,f
 assert new.count('assets/monochrome.css')==new.count('assets/monochrome.js')==1
print('PASS: historical editorial ledger and source-linked published HTML; managed update dates checked separately.')
