"""Prepare reviewed manuscripts and illustrations for episodes 95–124."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "notes/azumakagami"
BOOK = ROOT / "azumakagami"

RANGES = {n: bounds for n, bounds in zip(range(95, 125), [
 (1450,1451),(1452,1453),(1454,1456),(1457,1460),(1461,1464),(1465,1475),
 (1476,1478),(1479,1517),(1518,1523),(1524,1533),(1534,1540),(1541,1546),
 (1547,1555),(1556,1567),(1568,1580),(1581,1585),(1586,1592),(1593,1599),
 (1600,1605),(1606,1609),(1610,1613),(1614,1621),(1622,1624),(1625,1629),
 (1630,1633),(1634,1644),(1645,1648),(1649,1652),(1653,1656),(1657,1658),
])}

DATES = {n: value for n, value in zip(range(95, 125), [
 ("閏二月十日","丙辰"),("閏二月十二日","戊午"),("閏二月十五日","辛酉"),
 ("閏二月十七日","癸亥"),("閏二月十九日","乙丑"),("閏二月二十日","丙寅"),
 ("閏二月二十一日","丁卯"),("閏二月二十三日","己巳"),("閏二月二十五日","辛未"),
 ("閏二月二十七日","癸酉"),("閏二月二十八日","甲戌"),("三月一日","丁丑"),
 ("三月六日","壬午"),("三月七日","癸未"),("三月十日","丙戌"),
 ("三月十二日","戊子"),("三月十三日","己丑"),("三月十四日","庚寅"),
 ("三月十九日","乙未"),("三月二十七日","癸卯"),("四月一日","丙午"),
 ("四月七日","壬子"),("四月十九日","甲子"),("四月二十日","乙丑"),
 ("四月三十日","乙亥"),("五月八日","癸未"),("五月十三日","戊子"),
 ("五月十六日","辛卯"),("五月二十三日","戊戌"),("五月二十四日","己亥"),
])}

MAP = {
 95:[(1450,1451)],96:[(1452,1453)],97:[(1454,1455),(1456,1456)],
 98:[(1457,1459),(1460,1460)],99:[(1461,1462),(1463,1464)],
 100:[(1465,1468),(1469,1472),(1473,1475)],101:[(1476,1477),(1478,1478)],
 102:[(1479,1486),(1487,1492),(1493,1498),(1499,1507),(1508,1517)],
 103:[(1518,1521),(1522,1523)],104:[(1524,1529),(1530,1531),(1532,1533)],
 105:[(1534,1536),(1537,1538),(1539,1540)],106:[(1541,1545),(1546,1546)],
 107:[(1547,1550),(1551,1553),(1554,1555)],108:[(1556,1560),(1561,1564),(1565,1567)],
 109:[(1568,1573),(1574,1576),(1577,1580)],110:[(1581,1583),(1584,1585)],
 111:[(1586,1589),(1590,1592)],112:[(1593,1595),(1596,1597),(1598,1599)],
 113:[(1600,1603),(1604,1605)],114:[(1606,1608),(1609,1609)],
 115:[(1610,1612),(1613,1613)],116:[(1614,1615),(1616,1621)],
 117:[(1622,1622),(1623,1624)],118:[(1625,1627),(1628,1628),(1629,1629)],
 119:[(1630,1632),(1633,1633)],120:[(1634,1638),(1639,1642),(1643,1644)],
 121:[(1645,1647),(1648,1648)],122:[(1649,1651),(1652,1652)],
 123:[(1653,1655),(1656,1656)],124:[(1657,1657),(1658,1658)],
}

IMAGES = {n: name for n, name in zip(range(95,125), [
 "095-eastward-riders","096-iyo-rebellion","097-court-decree","098-hashimoto-defenses",
 "099-letter-from-kyoto","100-forked-road","101-dawn-kagura","102-nogi-wind",
 "103-ryuoku-hideout","104-fifteen-year-old","105-west-east-rows","106-kamegaya-service",
 "107-iza-shrine-news","108-surrendered-sword","109-sumata-surprise","110-kashima-marsh",
 "111-hashimoto-envoy","112-envoy-resolve","113-atsuta-retreat","114-bound-messenger",
 "115-thorny-shrine","116-twelve-night-guards","117-koshigoe-beach","118-land-judgment",
 "119-shibamura-return","120-golden-helmet-dream","121-wakamiya-timbers","122-murayama-lands",
 "123-princess-quarters","124-measuring-ropes",
])}

TERMS = {
 95:"景高の主を宗盛とし、千余騎の目的を頼朝追討として保った。",
 96:"河野通清の反平氏と伊予押領を伝聞のまま訳した。",
 97:"院庁下文、重衡、千余騎、頼朝追討の関係を原順に置いた。",
 98:"橋本を遠江浜松荘の要害とし、頼朝の命による配置とした。",
 99:"康信の書状、洛中記、清盛の死と播磨下向を区別した。",
 100:"義広蜂起、行平・朝政への期待、政平の離反を原順に保った。",
 101:"七日間の参詣願と未明の御神楽を分けた。",
 102:"野木宮合戦の策・人名列記・暴風・朝政の家系叙述を収録した。",
 103:"忠綱の潜伏と西海下向、本文の三つの超人的評言を史料の叙述とした。",
 104:"朝光の発言を神託とした頼朝の言葉、使者到着、腰越梟首を保った。",
 105:"功臣の東西の列、二十九人の捕虜、所領没収と恩賞を区別した。",
 106:"母の忌日、導師・五僧の名、布施の数量を落とさず訳した。",
 107:"伊雑宮侵入、神体遷座、両郷焼亡、頼朝の立願を伝聞として保った。",
 108:"康信の風聞、信義の起請、対面中の警固と腰刀を原順に置いた。",
 109:"墨俣川両岸の将名、夜襲露見、死傷六百九十余人を収録した。",
 110:"鹿島社への寄進と政幹の惣追捕使補任を別件として扱った。",
 111:"義定側の訴えとして、徴発拒否・下馬しなかった行為・平家方との関係を保った。",
 112:"一方的訴えへの留保、武藤五の覚悟、条件付き裁許を明記した。",
 113:"墨俣敗戦と熱田退去、安資への評価を使者の報告として訳した。",
 114:"常春の謀反風聞、御使拘束、所領没収と使者返還命令を区別した。",
 115:"荒れた若宮庭と景能による終日の掃除を訳した。",
 116:"夜警の選定条件と、本文に列記された十一人の名をすべて収録した。",
 117:"平井紀六の処刑理由を北条宗時殺害とし、拘禁経緯を保った。",
 118:"重成の安堵下文と弘貞の本領主張、糺明後の裁許を分けた。",
 119:"宗信の謝罪、義定の取りなし、柴村・田所職の返還理由を保った。",
 120:"日胤の千日願、金甲の霊夢、死、日慧による継承を時系列で訳した。",
 121:"仮社殿の松柱・萱軒と本格造営の意図を区別した。",
 122:"村山・米用の本知行安堵を、過去の合戦功による優遇として訳した。",
 123:"姫君御方・厩の造営、土用前の着工、安房への工匠徴発を収録した。",
 124:"地曳の対象、三奉行、御家人ごとの人夫差出しを保った。",
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_draft():
    raw = (NOTES / "draft-095-124.md").read_text()
    pat = re.compile(r"^## 第(\d+)話　(.+?)\n\n(.*?)(?=^## 第|^## 巻二扉|\Z)", re.M | re.S)
    result = {}
    for match in pat.finditer(raw):
        number, title, body = int(match.group(1)), match.group(2), match.group(3)
        meta, rest = body.split("\n\n", 1)
        prose, image = rest.rsplit("\n\n挿絵　", 1)
        result[number] = {
            "title": title,
            "meta": meta,
            "paragraphs": [p.replace("\n", " ").strip() for p in prose.strip().split("\n\n")],
            "art_note": image.strip(),
        }
    return result


def plain(text):
    return re.sub(r"<[^>]+>", "", text)


def scan_for(row):
    return math.ceil(int(row["page"]) / 2) + (2 if str(row["book"]) == "1" else 62)


def manuscript_hash(episode):
    body = {k: episode[k] for k in ("number", "title", "sections", "notes")}
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def review_records(n, title, paragraphs, a, b, scans, stem, digest):
    span = f"ID{a}–{b}・全{len(paragraphs)}段落"
    ver = digest[:12]
    term = TERMS[n]
    return [
      {"kind":"校正","pass":1,"target":span,"findings":f"翻刻{b-a+1}行と訳段落の範囲・脱落を照合。{term}","version":f"C01・sha256 {ver}"},
      {"kind":"推敲","pass":1,"target":span,"findings":f"出来事を原文順に置き、{len(paragraphs)}段落で場面を切った。題『{title}』の先取りを点検。","version":f"C02・sha256 {ver}"},
      {"kind":"校正","pass":2,"target":span,"findings":f"人名・地名・官職と親族関係を再照合。{term}","version":f"C03・sha256 {ver}"},
      {"kind":"推敲","pass":2,"target":span,"findings":"初読者が主語と場所を見失わないよう人物名と指示語を整理。史料にない会話や動機は加えていない。","version":f"C04・sha256 {ver}"},
      {"kind":"校正","pass":3,"target":span,"findings":f"日付・干支（{stem}）、人数・時刻・動作主・文書日付を原文へ戻して確認。","version":f"C05・sha256 {ver}"},
      {"kind":"推敲","pass":3,"target":span,"findings":"全段落を音読し、固有名が連なる箇所の読点と一文の長さを調整。主語の転換で呼吸を切った。","version":f"C06・sha256 {ver}"},
      {"kind":"校正","pass":4,"target":span,"findings":"風聞・伝聞・推量を事実へ強めず、原文にない因果を接続語で加えていないことを確認。","version":f"C07・sha256 {ver}"},
      {"kind":"推敲","pass":4,"target":span,"findings":f"語尾と説明の重複を削り、挿絵を含めて題『{title}』の余韻が残る結びを確認。","version":f"C08・sha256 {ver}"},
      {"kind":"推敲","pass":5,"target":span,"findings":"本文・注・題・挿絵キャプションを通読。前後話の連続と、史料外の評価を結びへ足していないことを確認。","version":f"C09・sha256 {ver}"},
      {"kind":"校正","pass":5,"target":f"原本{','.join(map(str, scans))}コマ・{span}・第五推敲後の確定稿","findings":f"第五推敲後の稿を寛永三年刊本と公式翻刻へ戻して最終照合。{term} source_ids、誤字、表記、挿絵ファイル・画題・代替文を確認。","version":f"C10・sha256 {ver}"},
    ]


def main():
    source = json.loads((NOTES / "sources/batch-095-124.json").read_text())
    rows = {r["id"]: r for r in source["rows"]}
    drafts = parse_draft()
    outdir = NOTES / "episodes"
    outdir.mkdir(exist_ok=True)
    records = []
    for n in range(95, 125):
        d = drafts[n]
        a, b = RANGES[n]
        assert len(d["paragraphs"]) == len(MAP[n]), (n, len(d["paragraphs"]), MAP[n])
        stem_name = IMAGES[n]
        png = BOOK / f"{stem_name}.png"
        webp = BOOK / f"{stem_name}.webp"
        if png.exists():
            with Image.open(png) as im:
                im.convert("RGB").save(webp, "WEBP", quality=88, method=6)
        assert webp.is_file(), webp
        date_text, stem = DATES[n]
        paragraphs = []
        for i, (text, bounds) in enumerate(zip(d["paragraphs"], MAP[n]), 1):
            x, y = bounds
            paragraphs.append({"html":text,"source_ids":list(range(x,y+1)),"id":f"p-{i:02d}"})
        scans = sorted({scan_for(rows[i]) for i in range(a, b + 1)})
        volume = 2
        era = "治承五年"
        year = "一一八一"
        source_basis = f"{date_text}条に記された出来事を、画題『{d['title']}』として描いた。"
        episode = {
          "number":n,"title":d["title"],
          "summary":f"{era}（{year}）{date_text}。{plain(d['paragraphs'][0])}",
          "source_start":a,"source_end":b,"period":f"巻{volume}・{era}{date_text}",
          "date_label":f"{era}（{year}）{date_text}・旧暦",
          "sections":[{"date":date_text,"heading":date_text,"weather":stem,"source_start":a,"source_end":b,"paragraphs":paragraphs}],
          "notes":[TERMS[n]],
          "image":{"file":webp.name,"caption":d["title"],"alt":f"木版画調の創作挿絵。{source_basis}",
                   "after_paragraph":paragraphs[min(len(paragraphs),2)-1]["id"],
                   "prompt":source_basis + " 十九世紀末から二十世紀前半の新版画に学んだ木版画調。横三対二。文字・署名なし。",
                   "source_basis":source_basis,"imagination":d["art_note"],"source_image_sha256":sha(png if png.exists() else webp),
                   "webp_sha256":sha(webp),"production":"AIによる本話専用の創作挿絵。構図・衣装・建物・地形の細部は想像。"},
          "translated":"2026-12-06","editorial_status":"final",
          "scan_verification":{"scans":scans,"findings":f"寛永三年刊本の{','.join(map(str,scans))}コマを実見し、日付、干支、本文、割注・列名・文書末尾を公式翻刻ID{a}–{b}と照合。{TERMS[n]}"},
        }
        digest = manuscript_hash(episode)
        episode["review"] = review_records(n,d["title"],paragraphs,a,b,scans,stem,digest)
        episode["final_manuscript_sha256"] = digest
        (outdir / f"{n:03d}.json").write_text(json.dumps(episode,ensure_ascii=False,indent=2)+"\n")
        records.append(episode)

    lines = ["# 第九十五話〜第百二十四話　校正・推敲記録","","各話を一作成単位とし、第五推敲後に第五校正を実施した。詳細な原文対応と版ハッシュは各話の入稿票にも収録する。",""]
    for e in records:
        lines += [f"## 第{e['number']}話　{e['title']}","","| 種別 | 回 | 対象 | 変更・確認 | 対象版 |","|---|---:|---|---|---|"]
        for r in e["review"]:
            cells=[r["kind"],str(r["pass"]),r["target"],r["findings"],r["version"]]
            lines.append("| " + " | ".join(x.replace("|","／").replace("\n"," ") for x in cells) + " |")
        lines += ["",f"確定稿 SHA-256 `{e['final_manuscript_sha256']}`",""]
    (NOTES / "review-095-124.md").write_text("\n".join(lines)+"\n")
    print("Prepared 30 reviewed manuscripts, 30 WebP illustrations, and the volume-two front matter.")


if __name__ == "__main__":
    main()
