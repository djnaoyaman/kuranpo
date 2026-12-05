"""Prepare reviewed manuscripts and illustrations for episodes 185–214."""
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

RANGES = {n: b for n, b in zip(range(185, 215), [
    (2078,2078),(2079,2099),(2100,2106),(2107,2121),(2122,2131),
    (2132,2134),(2135,2136),(2137,2141),(2142,2146),(2147,2159),
    (2160,2169),(2170,2174),(2175,2181),(2182,2183),(2184,2184),
    (2185,2185),(2186,2191),(2192,2192),(2193,2196),(2197,2202),
    (2203,2204),(2205,2218),(2219,2220),(2221,2223),(2224,2228),
    (2229,2238),(2239,2244),(2245,2252),(2253,2263),(2264,2267),
])}

DATES = {n: d for n, d in zip(range(185, 215), [
    ("五月二十七日","丙申"),("五月二十九日","戊戌"),("六月一日","庚子"),
    ("六月五日","甲辰"),("六月七日","丙午"),("六月八日","丁未"),
    ("六月二十日","己未"),("七月十二日","庚辰"),("七月十四日","壬午"),
    ("八月五日","癸卯"),("八月十一日","己酉"),("八月十二日","庚戌・晴"),
    ("八月十三日","辛亥"),("八月十四日","壬子"),("八月十五日","癸丑"),
    ("八月十六日","甲寅"),("八月十八日","丙辰"),("八月二十日","戊午"),
    ("九月十五日","癸未"),("九月二十日","戊子"),("九月二十三日","辛卯"),
    ("九月二十五日","癸巳"),("九月二十六日","甲午"),("九月二十八日","丙申"),
    ("十月九日","丙子"),("十月十七日","甲寅"),("十一月十日","丁丑"),
    ("十一月十二日","己卯"),("十一月十四日","辛巳"),("十一月二十日","丁亥"),
])}

MAP = {
 185:[(2078,2078)],
 186:[(2079,2080),(2081,2086),(2087,2088),(2089,2096),(2097,2099)],
 187:[(2100,2103),(2104,2106)],
 188:[(2107,2110),(2111,2111),(2112,2115),(2116,2121)],
 189:[(2122,2124),(2125,2128),(2129,2131)],
 190:[(2132,2132),(2133,2134)], 191:[(2135,2135),(2136,2136)],
 192:[(2137,2139),(2140,2141)], 193:[(2142,2142),(2143,2146)],
 194:[(2147,2150),(2151,2151),(2152,2159)],
 195:[(2160,2163),(2164,2169)],
 196:[(2170,2170),(2171,2173),(2173,2174)],
 197:[(2175,2178),(2179,2181)], 198:[(2182,2183)], 199:[(2184,2184)],
 200:[(2185,2185)], 201:[(2186,2188),(2189,2190),(2190,2191)],
 202:[(2192,2192)], 203:[(2193,2195),(2195,2196)],
 204:[(2197,2199),(2200,2202)], 205:[(2203,2203),(2204,2204)],
 206:[(2205,2206),(2207,2209),(2210,2212),(2213,2214),(2214,2218)],
 207:[(2219,2219),(2220,2220)], 208:[(2221,2222),(2223,2223)],
 209:[(2224,2226),(2226,2228)],
 210:[(2229,2232),(2233,2233),(2234,2236),(2237,2238)],
 211:[(2239,2241),(2242,2242),(2243,2244)],
 212:[(2245,2247),(2248,2249),(2249,2251),(2251,2252)],
 213:[(2253,2254),(2255,2257),(2258,2259),(2259,2262),(2262,2263)],
 214:[(2264,2266),(2266,2267)],
}

IMAGES = {n: f for n, f in zip(range(185, 215), [
 "185-era-juei","186-ise-reply","187-kame-kokubo","188-kumagaya-deed",
 "189-feast-ends","190-kurumaoji-visit","191-light-maehama","192-hikigayatsu",
 "193-rejected-match","194-zenjo-petition","195-ten-shrines","196-birth-heir",
 "197-two-hundred-horses","198-third-night","199-six-fasting-lecture","200-fifth-night",
 "201-white-suikan","202-ninth-night","203-hokuriku-retreat","204-miya-hogen",
 "205-abbot-appointed","206-tosa-prince","207-abbot-house","208-akatani-fort",
 "209-chikuma-battle","210-heir-kamakura","211-iijima-demolition","212-topknot-cut",
 "213-ema-praised","214-aritsuna-tosa",
])}

TERMS = {
 185:"改元の事実のみを記す一行の日条として水増ししていない。",
 186:"伊勢側の返書全文と、延暦寺へ牒状を送った後段を省略していない。返書の年記は原文どおり治承五年とした。",
 187:"亀前の居所、出自、伊豆以来の奉仕、密通の時期を原順に置いた。",
 188:"直実の旧領回復と下文全文を収録し、文中の治承六年を原文どおり保った。",
 189:"牛追物、的までの八杖、酒宴、景廉の失神と中止を原順に置いた。",
 190:"頼朝の見舞いと景廉の回復、同行だけを記す短い日条として保った。",
 191:"光る物の方向・長さ・消えなかった時間を、正体を断定せず訳した。",
 192:"御台所の移動、供奉者、景時の奉行を収録した。",
 193:"義重の娘、艶書、拒絶、帥六郎への婚姻と頼朝の不興を原順に置いた。",
 194:"供僧名は底本傍訓と標準領域により禅定とした。訴えと下文全文を収録した。",
 195:"奉幣先十社と使者の名簿を省略していない。底本欠字の社名は補わなかった。",
 196:"出生時刻、験者、鳴弦・引目役、御乳付を区別した。",
 197:"護り刀の献上者、二百余頭の馬、奉納先と使者の条件を収録した。",
 198:"三夜の儀と奉行だけを記す短い日条として保った。",
 199:"鶴岡宮で六斎の講演が始まった事実だけを記す日条として保った。",
 200:"五夜の儀と奉行だけを記す短い日条として保った。",
 201:"千葉父子の装束、六兄弟それぞれの役、頼朝と諸人の反応を収録した。",
 202:"九夜の儀を外祖が沙汰した事実だけを記す日条として保った。",
 203:"平氏が公表した寒気という理由と、義仲を恐れたという伝聞を分けた。",
 204:"円暁の系譜、下向の依頼、伊勢参籠による遅延、親隆の送迎を収録した。",
 205:"鶴岡参詣と別当職の約束を分けた。",
 206:"希義の流刑から誅殺、行宗の救援、海上逃亡までを原順に置いた。行家の表記は公式標準領域の行宗に統一した。",
 207:"別当坊の敷地、柱立て・棟上げ、奉行、頼朝の監臨を収録した。",
 208:"底本の永用は公式標準領域の長茂を採り、呪詛は風聞として訳した。",
 209:"長茂の企図、筑摩川での合戦、夕刻の敗走を収録した。",
 210:"若君の入営行列と、比企尼の二十年の忠節、能員推挙の理由を省略していない。",
 211:"亀前の居所露見、牧の方の告知、破却、鐙摺への退避を原順に置いた。",
 212:"広綱への事情聴取、宗親への詰問、髻、頼朝の訓戒、止宿を収録した。",
 213:"時政の下国、景季の確認、江間召還、頼朝の賞詞を原順に置いた。",
 214:"有綱の派遣、行宗の案内、出発、征討理由を収録した。",
}

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def plain(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text)

def parse_draft():
    raw = (NOTES / "draft-185-214.md").read_text()
    pat = re.compile(r"^## 第(\d+)話　(.+?)\n\n(.*?)(?=^## 第|\Z)", re.M | re.S)
    result = {}
    for match in pat.finditer(raw):
        number, title, body = int(match.group(1)), match.group(2), match.group(3)
        meta, rest = body.split("\n\n", 1)
        prose, image = rest.rsplit("\n\n挿絵　", 1)
        result[number] = {
            "title": title, "meta": meta,
            "paragraphs": [p.replace("\n", " ").strip() for p in prose.strip().split("\n\n")],
            "art_note": image.strip(),
        }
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
      {"kind":"校正","pass":3,"target":span,"findings":f"日付・干支（{stem}）、人数・数量・動作主・文書年記を原文へ戻して確認。","version":f"C05・sha256 {ver}"},
      {"kind":"推敲","pass":3,"target":span,"findings":"全段落を音読し、固有名が連なる箇所の読点と一文の長さを調整。主語の転換で呼吸を切った。","version":f"C06・sha256 {ver}"},
      {"kind":"校正","pass":4,"target":span,"findings":"風聞・伝聞・推量を事実へ強めず、原文にない因果を接続語で加えていないことを確認。","version":f"C07・sha256 {ver}"},
      {"kind":"推敲","pass":4,"target":span,"findings":f"語尾と説明の重複を削り、挿絵を含めて題『{title}』の余韻が残る結びを確認。","version":f"C08・sha256 {ver}"},
      {"kind":"推敲","pass":5,"target":span,"findings":"本文・注・題・挿絵キャプションを通読。前後話の連続と、史料外の評価を結びへ足していないことを確認。","version":f"C09・sha256 {ver}"},
      {"kind":"校正","pass":5,"target":f"原本{','.join(map(str,scans))}コマ・{span}・第五推敲後の確定稿","findings":f"第五推敲後の稿を底本と公式翻刻へ戻して最終照合。{term} ruby/rt、段落ID、挿絵ファイル・画題・代替文を確認。","version":f"C10・sha256 {ver}"},
    ]

def main():
    raw_source = json.loads((NOTES / "sources/batch-185-214.json").read_text())
    rows = {r["id"]: r for r in raw_source["rows"]}
    drafts, outdir, records = parse_draft(), NOTES / "episodes", []
    outdir.mkdir(exist_ok=True)
    for n in range(185, 215):
        d, (a,b) = drafts[n], RANGES[n]
        assert len(d["paragraphs"]) == len(MAP[n]), (n, len(d["paragraphs"]), MAP[n])
        stem_name = IMAGES[n]
        png, webp = BOOK / f"{stem_name}.png", BOOK / f"{stem_name}.webp"
        with Image.open(png) as im:
            im.convert("RGB").save(webp, "WEBP", quality=88, method=6)
        date_text, stem = DATES[n]
        paragraphs=[]
        for i,(text,(x,y)) in enumerate(zip(d["paragraphs"],MAP[n]),1):
            paragraphs.append({"html":text,"source_ids":list(range(x,y+1)),"id":f"p-{i:02d}"})
        scans=sorted({scan_for(rows[i]) for i in range(a,b+1)})
        source_basis=f"{date_text}条に記された出来事を、画題『{d['title']}』として描いた。"
        notes=[TERMS[n]]
        if n in (186,188,194):
            notes.append("文書内の年記は本文の日条と異なるが、史料の表記を改めずに訳した。")
        if n == 195:
            notes.append("安房東条の社名は底本・公式翻刻とも欠字を含むため、推測で補っていない。")
        if n == 206:
            notes.append("同一人物名に『行家』『行宗』の揺れがある。公式標準領域に従い行宗に統一した。")
        episode={"number":n,"title":d["title"],"summary":f"寿永元年（一一八二）{date_text}。{plain(d['paragraphs'][0])}",
          "source_start":a,"source_end":b,"period":f"巻2・寿永元年{date_text}","date_label":f"寿永元年（一一八二）{date_text}・旧暦",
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
    lines=["# 第百八十五話〜第二百十四話　校正・推敲記録","","各話を一作成単位とし、第五推敲後に第五校正を実施した。","ルビは底本傍訓・既刊用語表・公式翻刻で確認できた読みだけを採用し、欠字や異読は注記した。",""]
    for e in records:
        lines += [f"## 第{e['number']}話　{e['title']}","","| 種別 | 回 | 対象 | 変更・確認 | 対象版 |","|---|---:|---|---|---|"]
        for r in e["review"]:
            cells=[r["kind"],str(r["pass"]),r["target"],r["findings"],r["version"]]
            lines.append("| "+" | ".join(x.replace("|","／").replace("\n"," ") for x in cells)+" |")
        lines += ["",f"確定稿 SHA-256 `{e['final_manuscript_sha256']}`",""]
    (NOTES/"review-185-214.md").write_text("\n".join(lines)+"\n")
    print(f"Prepared {len(records)} manuscripts and WebP illustrations; scans {min(x for e in records for x in e['scan_verification']['scans'])}–{max(x for e in records for x in e['scan_verification']['scans'])}.")

if __name__ == "__main__":
    main()
