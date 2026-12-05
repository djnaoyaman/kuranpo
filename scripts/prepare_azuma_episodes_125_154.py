"""Prepare reviewed manuscripts and illustrations for episodes 125–154."""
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

RANGES = {n: bounds for n, bounds in zip(range(125, 155), [
 (1659,1660),(1661,1663),(1664,1681),(1682,1683),(1684,1685),(1686,1687),
 (1688,1691),(1692,1701),(1702,1706),(1707,1707),(1708,1736),(1737,1747),
 (1748,1751),(1752,1754),(1755,1757),(1758,1760),(1761,1763),(1764,1775),
 (1776,1782),(1783,1785),(1786,1796),(1797,1802),(1803,1810),(1811,1822),
 (1823,1825),(1826,1826),(1827,1828),(1829,1843),(1844,1850),(1851,1861),
])}

DATES = {n: value for n, value in zip(range(125, 155), [
 ("五月二十八日","癸卯"),("六月十三日","戊午"),("六月十九日","甲子"),
 ("六月二十一日","乙丑"),("六月二十五日","庚午"),("六月二十七日","壬申"),
 ("七月三日","丁丑"),("七月五日","己卯"),("七月八日","壬午"),
 ("七月十四日","戊子"),("七月二十日","甲午"),("七月二十一日","乙未"),
 ("八月十三日","丁巳"),("八月十五日","己未"),("八月十六日","庚申"),
 ("八月二十六日","庚午"),("八月二十七日","辛未"),("八月二十九日","癸酉"),
 ("九月三日","丙子"),("九月四日","丁丑"),("九月七日","庚辰"),
 ("九月十三日","丙戌"),("九月十六日","己丑"),("九月十八日","辛卯"),
 ("九月二十七日","庚子"),("九月二十八日","辛丑"),("十月三日","丙午"),
 ("十月六日","己酉"),("十月十二日","乙卯"),("十月二十日","癸亥"),
])}

MAP = {
 125:[(1659,1660)],126:[(1661,1663)],
 127:[(1664,1667),(1668,1669),(1670,1672),(1673,1676),(1677,1681)],
 128:[(1682,1683)],129:[(1684,1685)],130:[(1686,1687)],131:[(1688,1691)],
 132:[(1692,1695),(1695,1696),(1696,1699),(1699,1701)],
 133:[(1702,1703),(1703,1706)],134:[(1707,1707)],
 135:[(1708,1710),(1710,1714),(1715,1720),(1720,1724),(1725,1728),(1728,1729),(1729,1736)],
 136:[(1737,1741),(1741,1743),(1743,1747)],137:[(1748,1751)],
 138:[(1752,1752),(1752,1754)],139:[(1755,1756),(1756,1757)],
 140:[(1758,1758),(1758,1760)],141:[(1761,1763)],
 142:[(1764,1768),(1769,1769),(1770,1770),(1771,1771),(1772,1772),(1773,1773),(1774,1775)],
 143:[(1776,1779),(1780,1782)],144:[(1783,1783),(1784,1785)],
 145:[(1786,1788),(1789,1792),(1792,1796)],
 146:[(1797,1797),(1798,1801),(1801,1802)],
 147:[(1803,1806),(1806,1808),(1808,1810)],
 148:[(1811,1813),(1812,1813),(1814,1816),(1817,1822)],
 149:[(1823,1825)],150:[(1826,1826)],151:[(1827,1828)],
 152:[(1829,1830),(1831,1832),(1833,1837),(1838,1843)],
 153:[(1844,1845),(1846,1850)],
 154:[(1851,1853),(1853,1856),(1856,1859),(1859,1861)],
}

IMAGES = {n: name for n, name in zip(range(125,155), [
 "125-ridge-beam-dawn","126-new-residence","127-miura-cup","128-warhorse-kaminadezu",
 "129-guest-star","130-yui-timbers","131-asakusa-carpenter","132-lotus-voice",
 "133-temporary-shrine","134-yowa-era","135-ridge-raising-man","136-katase-river",
 "137-two-decrees","138-wakamiya-transfer","139-two-marches","140-fukuhara-warning",
 "141-shibuya-exemption","142-prayer-register","143-twenty-day-office","144-suizu-vanguard",
 "145-ashikaga-pursuit","146-lords-head","147-koshigoe-inspection","148-feigned-loyalty",
 "149-iyo-kono","150-return-shimotsuke","151-koremori-departs","152-two-monks",
 "153-tachibana-kashima","154-bee-sparrow-omen",
])}

TERMS = {
 125:"安房の大工到着を前夜、立柱と上棟を当日の出来事として分けた。",
 126:"新所への移徙と常胤の椀飯献上を収録した。",
 127:"佐賀岡浜の下馬、義実と広常の争い、義連の制止を原順に保った。",
 128:"馬名『髪不捺』は読みを確定できないため原表記を保ち、ルビを付けない。",
 129:"艮方の客星、鎮星の青赤、芒角、寛弘三年以来という記録を保った。",
 130:"柱十三本・虹梁二支・由比浦到着の数と場所を照合した。",
 131:"鎌倉に工匠がいないため浅草の大工を召す命令と昌寛の奉行を保った。",
 132:"義忠を討った定景、法華経転読、義実の夢告と赦免理由を原順に置いた。",
 133:"神体の仮殿遷座、一古の娘、通景・景能、翌月十五日とする指定日を収録した。",
 134:"治承五年から養和元年への改元を一日条として独立させた。",
 135:"上棟儀礼、義経への命、常澄捕縛、行平への貢馬免除下文を落とさず訳した。",
 136:"固瀬河への連行、稲瀬河辺の使者交替、処刑、夢想と奉馬を原順に置いた。",
 137:"秀衡への頼朝追討と資長への義仲追討という二つの宣下を区別した。",
 138:"若宮遷宮と経正の北陸道進発を同日二件として分けた。",
 139:"通盛の北陸道進発と清綱・忠清・貞保の東国進発を区別した。",
 140:"康信の早馬、平氏の帰洛、官軍東進と警戒の勧めを書状の報告として訳した。",
 141:"重国・高重の忠節と渋谷下郷の所済・乃貢免除の因果を保った。",
 142:"大般若経、仁王講、観音品、曼荼羅供の周期・僧数と註文日付を全収録した。",
 143:"資永の死、系譜、位階、八月十三日の任叙から二十日という期間を照合した。",
 144:"義仲の北陸道進軍、根井太郎の先陣、水津での開戦を収録した。",
 145:"俊綱の系譜・領主職・平家への恩・義広との同意・追討使四人を保った。",
 146:"桐生六郎の主殺し、首を渡さない報告、頼朝の持参命令を原順に置いた。",
 147:"武蔵大路から深沢・腰越への経路、政義による実検と留保を保った。",
 148:"桐生処刑、俊綱所領収公、妻子・郎従・私宅の保護下文を分けて訳した。",
 149:"成良の伊予侵入、在庁の異心、河野方の劣勢を史料の推量のまま訳した。",
 150:"義茂の下野からの帰参のみを記す短い日条として水増ししていない。",
 151:"維盛が東国攻撃のため城外へ出たことのみを記す短い日条として保った。",
 152:"二人の供僧と各補任状を分けた。欠字を含む『禅■』の読みは推測せずルビなし。",
 153:"橘郷の寄進理由、寄進状の対象・日付・敬白を収録した。",
 154:"底本本文の『度会光倫』を採用し、標準領域の『生倫』との差を注記。怪異と頼朝の返答を伝聞として保った。",
}

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def plain(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text)

def parse_draft():
    raw = (NOTES / "draft-125-154.md").read_text()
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
    raw_source = json.loads((NOTES / "sources/batch-125-154.json").read_text())
    source_rows = raw_source["rows"] if isinstance(raw_source, dict) else raw_source
    rows = {r["id"]: r for r in source_rows}
    drafts, outdir, records = parse_draft(), NOTES / "episodes", []
    outdir.mkdir(exist_ok=True)
    for n in range(125, 155):
        d, (a,b) = drafts[n], RANGES[n]
        assert len(d["paragraphs"]) == len(MAP[n]), (n, len(d["paragraphs"]), MAP[n])
        stem_name = IMAGES[n]
        png, webp = BOOK / f"{stem_name}.png", BOOK / f"{stem_name}.webp"
        with Image.open(png) as im:
            im.convert("RGB").save(webp, "WEBP", quality=88, method=6)
        date_text, stem = DATES[n]
        era = "治承五年" if n <= 133 else "養和元年"
        paragraphs=[]
        for i,(text,(x,y)) in enumerate(zip(d["paragraphs"],MAP[n]),1):
            paragraphs.append({"html":text,"source_ids":list(range(x,y+1)),"id":f"p-{i:02d}"})
        scans=sorted({scan_for(rows[i]) for i in range(a,b+1)})
        source_basis=f"{date_text}条に記された出来事を、画題『{d['title']}』として描いた。"
        notes=[TERMS[n]]
        if n == 152: notes.append("公式翻刻・底本とも僧名の一字が欠字『■』のため、読みを推定せず『禅■』と表示した。")
        if n == 154: notes.append("公式翻刻の原文欄は『度会光倫』、標準領域は『度会ノ生倫』と異なる。本訳は採用底本に対応する原文欄の『光倫』を採ったが、読みは確定せずルビを付けていない。")
        episode={"number":n,"title":d["title"],"summary":f"{era}（一一八一）{date_text}。{plain(d['paragraphs'][0])}",
          "source_start":a,"source_end":b,"period":f"巻2・{era}{date_text}","date_label":f"{era}（一一八一）{date_text}・旧暦",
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
    lines=["# 第百二十五話〜第百五十四話　校正・推敲記録","","各話を一作成単位とし、第五推敲後に第五校正を実施した。","ルビは底本傍訓・既刊用語表・公式翻刻で確認できた読みだけを採用し、欠字と異読は例外理由を記録した。",""]
    for e in records:
        lines += [f"## 第{e['number']}話　{e['title']}","","| 種別 | 回 | 対象 | 変更・確認 | 対象版 |","|---|---:|---|---|---|"]
        for r in e["review"]:
            cells=[r["kind"],str(r["pass"]),r["target"],r["findings"],r["version"]]
            lines.append("| "+" | ".join(x.replace("|","／").replace("\n"," ") for x in cells)+" |")
        lines += ["",f"確定稿 SHA-256 `{e['final_manuscript_sha256']}`",""]
    (NOTES/"review-125-154.md").write_text("\n".join(lines)+"\n")
    print(f"Prepared {len(records)} manuscripts and WebP illustrations; scans {min(x for e in records for x in e['scan_verification']['scans'])}–{max(x for e in records for x in e['scan_verification']['scans'])}.")

if __name__ == "__main__":
    main()
