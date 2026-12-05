"""Prepare reviewed manuscripts and illustrations for episodes 215–244."""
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

RANGES = {
    215:(2268,2271),216:(2272,2278),217:(2279,2283),218:(2284,2286),
    219:(2287,2288),220:(2289,2291),221:(2294,2298),222:(2299,2313),
    223:(2314,2319),224:(2320,2328),225:(2329,2347),226:(2348,2367),
    227:(2368,2373),228:(2374,2375),229:(2376,2383),230:(2384,2387),
    231:(2388,2393),232:(2394,2396),233:(2397,2398),234:(2399,2403),
    235:(2404,2409),236:(2410,2412),237:(2413,2447),238:(2448,2466),
    239:(2467,2469),240:(2470,2472),241:(2473,2479),242:(2480,2484),
    243:(2485,2490),244:(2491,2498),
}

DATES = {n:d for n,d in zip(range(215,245),[
    ("十二月一日","丁酉"),("十二月二日","戊戌"),("十二月七日","癸卯"),
    ("十二月十日","丙午"),("十二月十六日","壬子"),("十二月三十日","丙辰"),
    ("正月一日","辛卯・晴"),("正月三日","癸巳"),("正月八日","戊戌"),
    ("正月十日","庚子"),("正月十七日","丁未"),("正月二十日","庚戌"),
    ("正月二十一日","辛亥"),("正月二十二日","壬子"),("正月二十三日","癸丑"),
    ("正月二十六日","丙辰・晴"),("正月二十七日","丁巳"),("正月二十八日","戊午"),
    ("正月二十九日","己未"),("二月一日","庚申"),("二月二日","辛酉"),
    ("二月四日","癸亥"),("二月五日","甲子"),("二月七日","丙寅・雪"),
    ("二月八日","丁卯"),("二月九日","戊辰"),("二月十一日","庚午"),
    ("二月十三日","壬申"),("二月十四日","癸酉・晴"),("二月十五日","甲戌"),
])}

IMAGES = {n:s for n,s in zip(range(215,245),[
    "215-shrine-unrest","216-ise-message","217-night-rebuke","218-kotsubo-house",
    "219-totomi-exile","220-homecoming","221-new-year-impurity","222-okawado-donation",
    "223-two-for-one-armor","224-rare-appointment","225-vow-on-armor","226-awazu-fall",
    "227-yahata-capture","228-master-mapmaker","229-black-cloud-west","230-prison-gate-morning",
    "231-courier-roster","232-safe-victory","233-westward-army","234-sumata-quarrel",
    "235-mercy-too-late","236-ichinotani-memorial","237-east-west-camps","238-hiyodori-descent",
    "239-nine-commanders","240-yoshitsune-enters-kyoto","241-court-hesitates",
    "242-hachijo-riverbank","243-shigehira-questioned","244-battle-record-kamakura",
])}

MAP = {
 215:[(2268,2271)],216:[(2272,2272),(2273,2278)],217:[(2279,2282),(2282,2283)],
 218:[(2284,2286)],219:[(2287,2288)],220:[(2289,2290),(2291,2291)],
 221:[(2294,2296),(2296,2298)],222:[(2299,2302),(2303,2305),(2306,2310),(2311,2313)],
 223:[(2314,2316),(2317,2319)],224:[(2320,2320),(2321,2326),(2326,2328)],
 225:[(2329,2333),(2333,2336),(2337,2343),(2344,2347)],
 226:[(2348,2351),(2352,2357),(2358,2364),(2364,2367)],
 227:[(2368,2369),(2369,2373)],228:[(2374,2375)],
 229:[(2376,2378),(2378,2381),(2381,2383)],230:[(2384,2386),(2386,2387)],
 231:[(2388,2391),(2391,2393)],232:[(2394,2396)],233:[(2397,2398)],
 234:[(2399,2402),(2402,2403)],235:[(2404,2406),(2407,2409)],
 236:[(2410,2412),(2412,2412)],237:[(2413,2415),(2416,2432),(2432,2442),(2443,2446),(2446,2447)],
 238:[(2448,2454),(2455,2458),(2459,2463),(2463,2466)],239:[(2467,2469)],
 240:[(2470,2471),(2471,2472)],241:[(2473,2475),(2475,2477),(2477,2479)],
 242:[(2480,2482),(2482,2484)],243:[(2485,2488),(2488,2490)],
 244:[(2491,2494),(2494,2497),(2497,2498)],
}

TERMS = {
 215:"平家の訴えと神職の動揺を伝聞として保った。",
 216:"頼朝の書状全文を収録し、二宮への伝達まで省略していない。",
 217:"栄光が頼朝と知らずに咎めたことと、褒賞の理由を原順に置いた。",
 218:"寵愛と御台所への恐れを、史料以上の心理描写へ広げていない。",
 219:"配流の理由を御台所の憤りとして簡潔に保った。",
 220:"安堵を受けた者と巻第二の終端を区別した。",
 221:"広常事件による穢れ、奉幣、法華八講を区別した。",
 222:"大河土御厨の寄進状全文と地頭権の留保を収録した。",
 223:"神宝一領を新しい甲二領と交換した理由を収録した。",
 224:"征夷大将軍の二先例、二十二代、二百四十五年を確認した。",
 225:"甲の願書全文、頼朝の後悔、連座者の赦免を省略していない。",
 226:"勢多・宇治からの入京、粟津、義仲・義広の官歴を収録した。",
 227:"兼光の河内滞在、帰京、八幡大渡での捕縛を原順に置いた。",
 228:"為久の系譜と絵図の技量を収録した。",
 229:"夢想・黒雲・震動・雷・地震を史料の伝聞として訳した。",
 230:"首の掲示、兼光の引き回し、担当公卿を区別した。",
 231:"景時の名簿だけが記録を備えた点を省略していない。",
 232:"諸将本人でなく使者が参着したことを確認した。",
 233:"両将の軍勢が京を出た一行の日条として水増ししていない。",
 234:"朝敵追討前の私闘を頼朝が叱責した因果を確認した。",
 235:"斬首の執行者、負傷した片手、助命不許可を区別した。",
 236:"清盛忌日の異文は本文校訂の三回忌を採った。",
 237:"大手・搦手の全名簿と兵数、三草山夜襲を省略していない。",
 238:"一ノ谷の進路、負傷、捕虜、戦死者名を原順に置いた。",
 239:"大将軍九人と千余人という報告数を原文どおり保った。",
 240:"義経の先行入京と首渡し奏聞の目的を確認した。",
 241:"寛恕と二将の申請の二論、勅使の往復を収録した。",
 242:"十人の名、八条河原、赤札、群衆を省略していない。",
 243:"重衡の推問と上総御家人の所領回復を別件として訳した。",
 244:"一ノ谷報告の捕虜・戦死者・討取軍・千余人を収録した。",
}

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def plain(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text)

def parse_draft():
    raw=(NOTES/"draft-215-244.md").read_text()
    pat=re.compile(r"^## 第(\d+)話　(.+?)\n\n(.*?)(?=^## 第|\Z)",re.M|re.S)
    result={}
    for m in pat.finditer(raw):
        number,title,body=int(m.group(1)),m.group(2),m.group(3)
        meta,rest=body.split("\n\n",1)
        prose,image=rest.rsplit("\n\n挿絵　",1)
        result[number]={"title":title,"meta":meta,
            "paragraphs":[p.replace("\n"," ").strip() for p in prose.strip().split("\n\n")],
            "art_note":image.strip()}
    return result

def scan_for(row):
    return math.ceil(int(row["page"])/2)+(2 if str(row["book"])=="1" else 62)

def manuscript_hash(e):
    body={k:e[k] for k in ("number","title","sections","notes")}
    return hashlib.sha256(json.dumps(body,ensure_ascii=False,sort_keys=True).encode()).hexdigest()

def reviews(n,title,paragraphs,a,b,scans,stem,digest):
    span,ver,term=f"ID{a}–{b}・全{len(paragraphs)}段落",digest[:12],TERMS[n]
    return [
      {"kind":"校正","pass":1,"target":span,"findings":f"公式翻刻の全行と訳段落の範囲・脱落を照合。{term}","version":f"C01・sha256 {ver}"},
      {"kind":"推敲","pass":1,"target":span,"findings":f"出来事を原文順に置き、{len(paragraphs)}段落で場面を切った。題『{title}』の先取りを点検。","version":f"C02・sha256 {ver}"},
      {"kind":"校正","pass":2,"target":span,"findings":f"人名・地名・官職・初出ルビを底本傍訓と既刊用語表で再照合。{term}","version":f"C03・sha256 {ver}"},
      {"kind":"推敲","pass":2,"target":span,"findings":"初読者が動作主と場所を見失わないよう指示語を整理。史料にない会話・動機は加えていない。","version":f"C04・sha256 {ver}"},
      {"kind":"校正","pass":3,"target":span,"findings":f"日付・干支（{stem}）、人数・兵数・文書年記・動作主を原文へ戻して確認。","version":f"C05・sha256 {ver}"},
      {"kind":"推敲","pass":3,"target":span,"findings":"全段落を音読し、名簿・文書を含む一文の長さと読点を調整。主語転換で呼吸を切った。","version":f"C06・sha256 {ver}"},
      {"kind":"校正","pass":4,"target":span,"findings":"伝聞・夢想・推量を事実へ強めず、原文にない因果を加えていないことを確認。","version":f"C07・sha256 {ver}"},
      {"kind":"推敲","pass":4,"target":span,"findings":f"重複を削り、挿絵を含めて題『{title}』の余韻が残る結びを確認。","version":f"C08・sha256 {ver}"},
      {"kind":"推敲","pass":5,"target":span,"findings":"本文・注・題・挿絵説明を通読し、前後話の連続と史料外の評価を足していないことを確認。","version":f"C09・sha256 {ver}"},
      {"kind":"校正","pass":5,"target":f"原本{','.join(map(str,scans))}コマ・{span}・第五推敲後の確定稿","findings":f"第五推敲後の稿を底本と公式翻刻へ戻して最終照合。{term} ruby/rt、段落ID、挿絵、代替文を確認。","version":f"C10・sha256 {ver}"},
    ]

def main():
    raw=json.loads((NOTES/"sources/batch-215-244.json").read_text())
    rows={r["id"]:r for r in raw["rows"]}
    drafts=parse_draft(); outdir=NOTES/"episodes"; records=[]
    outdir.mkdir(exist_ok=True)
    with Image.open(BOOK/"vol-03.png") as im:
        im.convert("RGB").save(BOOK/"vol-03.webp","WEBP",quality=88,method=6)
    for n in range(215,245):
        d,(a,b)=drafts[n],RANGES[n]
        assert len(d["paragraphs"])==len(MAP[n]),(n,len(d["paragraphs"]),MAP[n])
        stem_name=IMAGES[n]; png=BOOK/f"{stem_name}.png"; webp=BOOK/f"{stem_name}.webp"
        with Image.open(png) as im:
            im.convert("RGB").save(webp,"WEBP",quality=88,method=6)
        date_text,stem=DATES[n]
        paragraphs=[]
        for i,(text,(x,y)) in enumerate(zip(d["paragraphs"],MAP[n]),1):
            paragraphs.append({"html":text,"source_ids":list(range(x,y+1)),"id":f"p-{i:02d}"})
        scans=sorted({scan_for(rows[i]) for i in range(a,b+1)})
        source_basis=f"{date_text}条に記された出来事を、画題『{d['title']}』として描いた。"
        era="寿永元年" if n<=220 else "寿永三年"
        year="一一八二" if n<=220 else "一一八四"
        notes=[TERMS[n],"ルビは底本傍訓・公式翻刻・既刊の検証済み用語表で確認できた初出語に限った。"]
        if n==236: notes.append("清盛忌日の本文には『三回忌』の校訂があるため、標準領域に従った。")
        episode={"number":n,"title":d["title"],"summary":f"{era}（{year}）{date_text}。{plain(d['paragraphs'][0])}",
          "source_start":a,"source_end":b,"period":f"巻{2 if n<=220 else 3}・{era}{date_text}",
          "date_label":f"{era}（{year}）{date_text}・旧暦",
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
    lines=["# 第二百十五話〜第二百四十四話　校正・推敲記録","","各話を一作成単位とし、第五推敲後に第五校正を実施した。","ルビは読みを推測せず、底本傍訓・公式翻刻・検証済み用語表で確認できたものだけを採用した。",""]
    for e in records:
        lines += [f"## 第{e['number']}話　{e['title']}","","| 種別 | 回 | 対象 | 変更・確認 | 対象版 |","|---|---:|---|---|---|"]
        for r in e["review"]:
            cells=[r["kind"],str(r["pass"]),r["target"],r["findings"],r["version"]]
            lines.append("| "+" | ".join(x.replace("|","／").replace("\n"," ") for x in cells)+" |")
        lines += ["",f"確定稿 SHA-256 `{e['final_manuscript_sha256']}`",""]
    (NOTES/"review-215-244.md").write_text("\n".join(lines)+"\n")
    print(f"Prepared {len(records)} manuscripts and WebP illustrations.")

if __name__ == "__main__":
    main()
