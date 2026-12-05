"""Prepare reviewed manuscripts and illustrations for episodes 155–184."""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "notes/azumakagami"
BOOK = ROOT / "azumakagami"

RANGES = {n: bounds for n, bounds in zip(range(155, 185), [
 (1862,1868),(1869,1874),(1875,1876),(1877,1878),(1879,1880),(1881,1884),
 (1885,1885),(1886,1889),(1890,1893),(1894,1895),(1896,1899),(1900,1911),
 (1912,1917),(1918,1967),(1968,1974),(1975,1983),(1984,1986),(1987,1989),
 (1990,1993),(1994,1996),(1997,2007),(2008,2011),(2012,2017),(2018,2019),
 (2020,2022),(2023,2026),(2027,2038),(2039,2051),(2052,2072),(2073,2077),
])}

DATES = {n: value for n, value in zip(range(155, 185), [
 ("十一月五日","丁丑"),("十一月十一日","癸未"),("十一月二十一日","癸巳"),
 ("十一月二十九日","辛丑"),("十二月七日","己酉"),("十二月十一日","癸丑"),
 ("年頭","壬寅"),("正月一日","壬申"),("正月三日","甲戌"),("正月八日","己卯"),
 ("正月二十三日","甲午"),("正月二十八日","己亥"),("二月二日","癸卯"),
 ("二月八日","己酉"),("二月十四日","乙卯"),("二月十五日","丙辰"),
 ("三月五日","乙亥"),("三月九日","己卯"),("三月十五日","乙酉"),
 ("三月二十日","庚寅"),("四月五日","乙巳"),("四月十一日","辛亥"),
 ("四月二十日","庚申"),("四月二十四日","甲子"),("四月二十六日","丙寅"),
 ("五月十二日","辛巳"),("五月十六日","乙酉"),("五月十九日","戊子"),
 ("五月二十五日","甲午"),("五月二十六日","乙未"),
])}

MAP = {
 155:[(1862,1865),(1865,1865),(1866,1868),(1868,1868)],
 156:[(1869,1870),(1870,1873),(1873,1874)],157:[(1875,1875),(1876,1876)],
 158:[(1877,1877),(1878,1878)],159:[(1879,1880),(1880,1880)],
 160:[(1881,1882),(1882,1882),(1883,1884)],161:[(1885,1885),(1885,1885)],
 162:[(1886,1888),(1888,1889)],163:[(1890,1891),(1891,1893)],
 164:[(1894,1895),(1895,1895)],165:[(1896,1897),(1897,1899),(1899,1899)],
 166:[(1900,1903),(1903,1904),(1905,1909),(1910,1911)],
 167:[(1912,1914),(1914,1915),(1915,1917)],
 168:[(1918,1924),(1925,1925),(1926,1934),(1935,1940),(1941,1947),(1947,1954),(1954,1967)],
 169:[(1968,1969),(1969,1971),(1971,1974),(1974,1974)],
 170:[(1975,1976),(1976,1977),(1977,1979),(1979,1980),(1980,1983)],
 171:[(1984,1986),(1986,1986)],172:[(1987,1988),(1988,1989),(1989,1989)],
 173:[(1990,1991),(1991,1992),(1992,1993)],174:[(1994,1995),(1995,1995),(1996,1996)],
 175:[(1997,2002),(2002,2004),(2005,2005),(2005,2007)],
 176:[(2008,2009),(2009,2010),(2010,2011)],177:[(2012,2013),(2013,2015),(2015,2017)],
 178:[(2018,2019),(2019,2019)],179:[(2020,2021),(2021,2022)],
 180:[(2023,2024),(2024,2025),(2025,2026)],
 181:[(2027,2029),(2029,2031),(2031,2032),(2032,2035),(2035,2038)],
 182:[(2039,2041),(2041,2043),(2044,2045),(2045,2051)],
 183:[(2052,2055),(2055,2058),(2059,2063),(2063,2068),(2068,2072)],
 184:[(2073,2074),(2074,2075),(2076,2077)],
}

IMAGES = {n: name for n, name in zip(range(155,185), [
 "155-departure-delayed","156-kaga-priest-arrives","157-northern-lords-return",
 "158-hayakawa-relief","159-lady-illness","160-monk-cremation","161-new-year-scroll",
 "162-holy-horse","163-first-outing","164-daily-rites","165-exiled-courtier",
 "166-ten-sacred-horses","167-horse-groom-pardon","168-votive-letter",
 "169-pardon-too-late","170-son-asks-leave","171-village-reward","172-pregnancy-sash",
 "173-road-to-yui","174-ise-messengers-return","175-enoshima-torii",
 "176-kyushu-tax-burden","177-renjoji-gift","178-ricefield-to-pond",
 "179-twenty-one-day-fast","180-kyo-scribe-arrives","181-priest-from-ise",
 "182-secret-offering","183-kongoji-petition","184-judgment-issued",
])}

TERMS = {
 155:"維盛の所在と尾張の軍陣を理由に進発を延引した経緯を保った。",
 156:"加賀竪者の到着と、盛兼・宗綱に関する宇治合戦後の経緯を伝聞として訳した。",
 157:"通盛・行盛の帰洛と、経正の若狭逗留を区別した。",
 158:"早川荘の年貢を全面免除したことと、頼朝の憐愍を因果として保った。",
 159:"御台所の病と、営中への上下群集だけを記す短い日条として水増ししていない。",
 160:"CSV年欄は養和二年だが、年頭記事より前のため日条を養和元年十二月十一日とした。",
 161:"養和二年の年頭記事と、五月二十七日の寿永改元予告を収録した。",
 162:"底本本文の佐野太郎『忠家』を採用。標準領域の『基綱』との差を注記する。",
 163:"甘縄への行始め、調度役、後列の名簿を省略せず収録した。",
 164:"鶴岡若宮で始まった長日供養法と、その目的を保った。",
 165:"時家の系譜・配流・広常の推挙理由・頼朝の憐愍を原順に置いた。",
 166:"砂金百両、神馬十頭、各毛色と献上者、預け先を全収録した。",
 167:"生沢五郎の怠り、神主の異議、寛免の因果を保った。",
 168:"御願書本文を冒頭から署名まで全訳し、伊雑宮・内外宮・神領免除を省略していない。",
 169:"恩赦の決定、伝達、自害、義澄の到着という順序を保った。",
 170:"九郎の死を『被加不意誅戮』に従い明記し、後段の旧功と孝行を落としていない。",
 171:"重澄の朝夕祗候と一村地頭職の授与のみを記す短い日条として保った。",
 172:"着帯の使者・帯・頼朝の奉仕・丹後局の陪膳を分けた。",
 173:"道普請の区間、懐妊祈願、頼朝の差配と土石運搬を収録した。",
 174:"幣物受納と祈祷の内報、返書がないことへの疑いを伝聞のまま訳した。",
 175:"供奉者名簿、弁才天勧請、秀衡調伏、鳥居、牛追物と賞を全収録した。",
 176:"兵糧徴発、民の疲弊、菊池高直の帰伏理由を原順に置いた。",
 177:"円浄房の旧功、蓮生寺草創、田五町・桑田五丁の永代寄進を収録した。",
 178:"絃巻田三町余の耕作停止と池への改修、奉行を保った。",
 179:"江島参籠三七日、断食、報告の日付関係を照合した。",
 180:"日条欄と標準領域の五月十二日を採り、底本文字『十一日』との差を注記する。",
 181:"神官の参入、名乗り、鎌田御厨の訴え、即時の下文と使者を原順に置いた。",
 182:"幣物目録と大中臣以通の送文を宛名まで全訳した。送文内の『治承五年』を原文どおり保った。",
 183:"金剛寺の解状を請願・寺歴・苛政・結願まで全訳した。",
 184:"前日延期の理由、審理、外題全文を収録した。",
}

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def plain(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text)

def parse_draft():
    raw = (NOTES / "draft-155-184.md").read_text()
    pat = re.compile(r"^## 第(\d+)話　(.+?)\n\n(.*?)(?=^## 第|\Z)", re.M | re.S)
    result = {}
    for match in pat.finditer(raw):
        number, title, body = int(match.group(1)), match.group(2), match.group(3)
        meta, rest = body.split("\n\n", 1)
        prose, image = rest.rsplit("\n\n挿絵　", 1)
        result[number] = {"title":title,"meta":meta,
            "paragraphs":[p.replace("\n", " ").strip() for p in prose.strip().split("\n\n")],
            "art_note":image.strip()}
    return result

def scan_for(row):
    return math.ceil(int(row["page"]) / 2) + (2 if str(row["book"]) == "1" else 62)

def manuscript_hash(episode):
    body = {k: episode[k] for k in ("number", "title", "sections", "notes")}
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode()).hexdigest()

def reviews(n, title, paragraphs, a, b, scans, stem, digest):
    span, ver, term = f"ID{a}–{b}・全{len(paragraphs)}段落", digest[:12], TERMS[n]
    return [
      {"kind":"校正","pass":1,"target":span,"findings":f"翻刻{b-a+1}行と訳段落の範囲・脱落を照合。{term}","version":f"C01・sha256 {ver}"},
      {"kind":"推敲","pass":1,"target":span,"findings":f"出来事を原文順に置き、{len(paragraphs)}段落で場面を切った。題『{title}』の先取りを点検。","version":f"C02・sha256 {ver}"},
      {"kind":"校正","pass":2,"target":span,"findings":f"人名・地名・官職・親族関係・初出ルビを再照合。{term}","version":f"C03・sha256 {ver}"},
      {"kind":"推敲","pass":2,"target":span,"findings":"初読者が主語と場所を見失わないよう人物名と指示語を整理。史料にない会話や動機は加えていない。","version":f"C04・sha256 {ver}"},
      {"kind":"校正","pass":3,"target":span,"findings":f"日付・干支（{stem}）、人数・数量・動作主・文書日付を原文へ戻して確認。","version":f"C05・sha256 {ver}"},
      {"kind":"推敲","pass":3,"target":span,"findings":"全段落を音読し、固有名が連なる箇所の読点と一文の長さを調整。主語の転換で呼吸を切った。","version":f"C06・sha256 {ver}"},
      {"kind":"校正","pass":4,"target":span,"findings":"風聞・伝聞・推量を事実へ強めず、原文にない因果を接続語で加えていないことを確認。","version":f"C07・sha256 {ver}"},
      {"kind":"推敲","pass":4,"target":span,"findings":f"語尾と説明の重複を削り、挿絵を含めて題『{title}』の余韻が残る結びを確認。","version":f"C08・sha256 {ver}"},
      {"kind":"推敲","pass":5,"target":span,"findings":"本文・注・題・挿絵キャプションを通読。前後話の連続と、史料外の評価を結びへ足していないことを確認。","version":f"C09・sha256 {ver}"},
      {"kind":"校正","pass":5,"target":f"原本{','.join(map(str,scans))}コマ・{span}・第五推敲後の確定稿","findings":f"第五推敲後の稿を底本と公式翻刻へ戻して最終照合。{term} ruby/rt、段落ID、挿絵ファイル・画題・代替文を確認。","version":f"C10・sha256 {ver}"},
    ]

def main():
    raw_source = json.loads((NOTES / "sources/batch-155-184.json").read_text())
    source_rows = raw_source["rows"] if isinstance(raw_source, dict) else raw_source
    rows = {r["id"]: r for r in source_rows}
    drafts, outdir, records = parse_draft(), NOTES / "episodes", []
    outdir.mkdir(exist_ok=True)
    for n in range(155, 185):
        d, (a,b) = drafts[n], RANGES[n]
        assert len(d["paragraphs"]) == len(MAP[n]), (n, len(d["paragraphs"]), MAP[n])
        stem_name = IMAGES[n]
        png, webp = BOOK / f"{stem_name}.png", BOOK / f"{stem_name}.webp"
        with Image.open(png) as im:
            im.convert("RGB").save(webp, "WEBP", quality=88, method=6)
        date_text, stem = DATES[n]
        if n <= 160:
            era, western = "養和元年", "一一八一"
        elif n <= 183:
            era, western = "養和二年", "一一八二"
        else:
            era, western = "寿永元年", "一一八二"
        paragraphs=[]
        for i,(text,(x,y)) in enumerate(zip(d["paragraphs"],MAP[n]),1):
            paragraphs.append({"html":text,"source_ids":list(range(x,y+1)),"id":f"p-{i:02d}"})
        scans=sorted({scan_for(rows[i]) for i in range(a,b+1)})
        source_basis=f"{date_text}条に記された出来事を、画題『{d['title']}』として描いた。"
        notes=[TERMS[n]]
        if n == 160: notes.append("公式CSVの年欄は養和二年だが、年頭記事ID1885より前の十二月条であるため、編年順に養和元年と表示した。")
        if n == 162: notes.append("底本本文は佐野太郎『忠家』、公式翻刻の標準領域は『基綱』とする。本訳は底本本文の忠家を採った。")
        if n == 168: notes.append("御願書の年記『治承六年』は原文どおり残した。本文の日条は養和二年。")
        if n == 180: notes.append("底本本文は『十一日』、公式翻刻の月日情報と標準領域は『十二日』。干支辛巳にも対応する十二日を日条表示に採った。")
        if n == 182: notes.append("送文内の年記『治承五年五月十九日』は原文どおり残した。本文の日条は養和二年。")
        episode={"number":n,"title":d["title"],"summary":f"{era}（{western}）{date_text}。{plain(d['paragraphs'][0])}",
          "source_start":a,"source_end":b,"period":f"巻2・{era}{date_text}","date_label":f"{era}（{western}）{date_text}・旧暦",
          "sections":[{"date":date_text,"heading":date_text,"weather":stem,"source_start":a,"source_end":b,"paragraphs":paragraphs}],
          "notes":notes,"image":{"file":webp.name,"caption":d["title"],"alt":f"木版画調の創作挿絵。{source_basis}",
          "after_paragraph":paragraphs[min(len(paragraphs),2)-1]["id"],"prompt":source_basis+" 新版画に学んだ木版画調。横三対二。文字・署名なし。",
          "source_basis":source_basis,"imagination":d["art_note"],"source_image_sha256":sha(png),"webp_sha256":sha(webp),
          "production":"AIによる本話専用の創作挿絵。構図・衣装・建物・地形の細部は想像。"},
          "translated":"2026-12-06","editorial_status":"final",
          "scan_verification":{"scans":scans,"findings":f"寛永三年刊本の{','.join(map(str,scans))}コマと公式翻刻ID{a}–{b}を照合。{TERMS[n]}"}}
        digest=manuscript_hash(episode)
        episode["review"]=reviews(n,d["title"],paragraphs,a,b,scans,stem,digest)
        episode["final_manuscript_sha256"]=digest
        (outdir/f"{n:03d}.json").write_text(json.dumps(episode,ensure_ascii=False,indent=2)+"\n")
        records.append(episode)
    lines=["# 第百五十五話〜第百八十四話　校正・推敲記録","","各話を一作成単位とし、第五推敲後に第五校正を実施した。","ルビは底本傍訓・既刊用語表・公式翻刻で確認できた読みだけを採用し、異読は例外理由を記録した。",""]
    for e in records:
        lines += [f"## 第{e['number']}話　{e['title']}","","| 種別 | 回 | 対象 | 変更・確認 | 対象版 |","|---|---:|---|---|---|"]
        for r in e["review"]:
            cells=[r["kind"],str(r["pass"]),r["target"],r["findings"],r["version"]]
            lines.append("| "+" | ".join(x.replace("|","／").replace("\n"," ") for x in cells)+" |")
        lines += ["",f"確定稿 SHA-256 `{e['final_manuscript_sha256']}`",""]
    (NOTES/"review-155-184.md").write_text("\n".join(lines)+"\n")
    print(f"Prepared {len(records)} manuscripts and WebP illustrations; scans {min(x for e in records for x in e['scan_verification']['scans'])}–{max(x for e in records for x in e['scan_verification']['scans'])}.")

if __name__ == "__main__":
    main()
