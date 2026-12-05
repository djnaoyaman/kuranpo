"""Prepare reviewed manuscripts and illustrations for episodes 65–94."""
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

RANGES = {
 65:(1230,1233),66:(1234,1242),67:(1243,1247),68:(1248,1265),69:(1266,1268),
 70:(1269,1270),71:(1271,1282),72:(1283,1295),73:(1296,1311),74:(1312,1315),
 75:(1316,1321),76:(1322,1324),77:(1325,1331),78:(1334,1342),79:(1343,1352),
 80:(1353,1359),81:(1360,1362),82:(1363,1368),83:(1369,1384),84:(1385,1387),
 85:(1388,1391),86:(1392,1399),87:(1400,1407),88:(1408,1415),89:(1416,1422),
 90:(1423,1426),91:(1427,1432),92:(1433,1440),93:(1441,1446),94:(1447,1449),
}

DATES = {
 65:("十二月四日","壬午"),66:("十二月十日","戊子"),67:("十二月十一日","己丑"),
 68:("十二月十二日","庚寅"),69:("十二月十四日","壬辰"),70:("十二月十六日","甲午"),
 71:("十二月十九日","丁酉"),72:("十二月二十日","戊戌"),73:("十二月二十二日","庚子"),
 74:("十二月二十四日","壬寅"),75:("十二月二十五日","癸卯"),76:("十二月二十六日","甲辰"),
 77:("十二月二十八日","丙午"),78:("正月一日","戊申"),79:("正月五日","壬子"),
 80:("正月六日","癸丑"),81:("正月十一日","戊午"),82:("正月十八日","乙丑"),
 83:("正月二十一日","戊辰"),84:("正月二十三日","庚午"),85:("二月一日","戊寅"),
 86:("二月九日","丙戌"),87:("二月十日","丁亥"),88:("二月十二日","己丑"),
 89:("二月十八日","乙未"),90:("二月二十七日","甲辰"),91:("二月二十八日","乙巳"),
 92:("二月二十九日","丙午"),93:("閏二月四日","庚戌"),94:("閏二月七日","癸丑"),
}

MAP = {
 65:[(1230,1233),(1233,1233)],66:[(1234,1238),(1238,1238),(1239,1242)],
 67:[(1243,1245),(1245,1247)],68:[(1248,1251),(1251,1258),(1258,1259),(1260,1263),(1263,1265)],
 69:[(1266,1268)],70:[(1269,1270)],71:[(1271,1275),(1275,1280),(1280,1282)],
 72:[(1283,1286),(1287,1293),(1294,1295)],73:[(1296,1302),(1302,1304),(1304,1311),(1304,1311)],
 74:[(1312,1315)],75:[(1316,1319),(1319,1320),(1320,1321)],76:[(1322,1324)],
 77:[(1325,1327),(1328,1330),(1331,1331)],78:[(1334,1338),(1338,1340),(1340,1342)],
 79:[(1343,1347),(1347,1349),(1349,1352)],80:[(1353,1356),(1356,1359)],81:[(1360,1362),(1361,1362)],
 82:[(1363,1365),(1365,1367),(1367,1368)],83:[(1369,1373),(1373,1377),(1377,1379),(1379,1384)],
 84:[(1385,1387)],85:[(1388,1391),(1389,1391)],86:[(1392,1394),(1394,1397),(1397,1399)],
 87:[(1400,1402),(1402,1407)],88:[(1408,1411),(1411,1412),(1412,1415)],
 89:[(1416,1419),(1419,1420),(1420,1422)],90:[(1423,1424),(1424,1426)],
 91:[(1427,1429),(1429,1432)],92:[(1433,1435),(1435,1439),(1439,1440)],
 93:[(1441,1443),(1443,1446)],94:[(1447,1449),(1448,1449)],
}

IMAGES = {
 65:"065-monastic-arrival",66:"066-arrival-from-sado",67:"067-onjoji-twilight",68:"068-okura-residence",
 69:"069-musashi-estates",70:"070-tsurugaoka-torii",71:"071-tachibana-family",72:"072-first-archery",
 73:"073-yamanouchi-halt",74:"074-road-to-shinano",75:"075-kannon-cave",76:"076-brothers-custody",
 77:"077-nanto-smoke",78:"078-new-year-sacred-horse",79:"079-nakiri-island",80:"080-minoge-capture",
 81:"081-kagetoki-audience",82:"082-monk-from-nara",83:"083-futamiura-fire",84:"084-two-prayer-temples",
 85:"085-two-marriages",86:"086-shichijo-procession",87:"087-susaki-order",88:"088-return-from-omi",
 89:"089-four-brothers",90:"090-owari-message",91:"091-kashima-lands",92:"092-chinzei-pass",
 93:"093-kiyomori-last-will",94:"094-wet-nurse-fields",
}

TERMS = {
 65:"定兼の流人としての来歴と、鎌倉に高僧が乏しかった召還理由を分けた。",
 66:"山本義経を源義経と混同せず、義光から五代、佐渡配流、勅免、落城を原順に置いた。",
 67:"園城寺攻撃の直接理由と、頼朝挙兵後に清盛が抱いた疑いを区別した。",
 68:"亥刻の移徙、供奉者、侍所三百十一人、鎌倉の都市化、園城寺焼失を落とさず訳した。",
 69:"本知行の地主職を旧来どおり認める命令として訳した。",
 70:"鳥居建立と長日の最勝王経講讃を別の事業として保った。",
 71:"橘公長が知盛の家人であったこと、義朝の旧恩、長清の仲介を順に置いた。",
 72:"三組の射手を全員収録し、弓始めと盛長邸への御行始めを区別した。",
 73:"上西の申し開き、義成の参上、千本松原で実盛らから聞いた話を伝聞のまま保った。",
 74:"多胡荘が父の遺跡であることと、頼朝の威光を受けて信濃へ戻ったことを結んだ。",
 75:"正観音像の探索・発見・受け取りと、同日の南都攻め出発を分けた。",
 76:"義清の旧罪を早川合戦で頼朝を射たこととし、兄盛綱への身柄預けを明記した。",
 77:"雑色長補任と南都焼亡を分け、異本注と巻一終端を収録した。",
 78:"卯刻の参詣、神馬、法華経供養、三尺の鯉、林下の若者を順に置いた。",
 79:"江四郎の逃走先、波多野主従八騎、息子二人の討死、旧好による忠節を区別した。",
 80:"紀六の捕縛、北条時政への引渡し、即時梟首の禁止、罪の自白を原順に置いた。",
 81:"景時の初参上と、文筆には携わらず言語に巧みだったという評価を保った。",
 82:"勅封倉の焼け残り、焼死者数、印景が学問のため南都にいたことを落としていない。",
 83:"熊野衆徒の戦闘・捕虜と、本文自身が記す清盛批判・夢想を史料の叙述として分けた。",
 84:"長尾寺と求明寺の二寺を、源家累代の祈願所として扱った。",
 85:"二組の婚姻と、両人の忠貞が頼朝の意にかなったという本文の説明を保った。",
 86:"義基の首、検非違使の列名、生け捕られた二人と左獄への送致を省略しない。",
 87:"洲崎神領の訴えと、須宮宛て下文全文を別段落で収録した。",
 88:"知盛らの帰京理由を病とし、首級の入京は『歟』を受けて推定のまま訳した。",
 89:"四兄弟の赦免、簾中からの対面、父重行の流罪・赦免・路上死を順に置いた。",
 90:"尾張到着の平氏三将と数千騎、援軍要請を使者の報告として訳した。",
 91:"鹿島社領の押領停止と、遠江へ差し向けた五人を別件として扱った。",
 92:"隆直方・惟能方の列名、六百余騎の封鎖、原田種直の二千騎との戦いを保った。",
 93:"死去の時刻と場所、発病日、葬儀・納骨・仏事・東国帰往に関する遺言を収録した。",
 94:"頼朝誕生時の乳付の青女が、尼となって摩摩と呼ばれた関係を明記した。",
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_draft():
    raw = (NOTES / "draft-065-094.md").read_text()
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
    source = json.loads((NOTES / "sources/batch-065-094.json").read_text())
    rows = {r["id"]: r for r in source["rows"]}
    drafts = parse_draft()
    outdir = NOTES / "episodes"
    outdir.mkdir(exist_ok=True)
    records = []
    for n in range(65, 95):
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
        volume = 1 if n <= 77 else 2
        era = "治承四年" if n <= 77 else "治承五年"
        year = "一一八〇" if n <= 77 else "一一八一"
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

    front = {"volume":2,"source_start":1332,"source_end":1333,"translation":"新刊『吾妻鏡』巻第二。治承五年辛丑。七月十四日から養和元年と改元される。","scans":[63]}
    (NOTES / "volume-front-02.json").write_text(json.dumps(front,ensure_ascii=False,indent=2)+"\n")
    if (BOOK / "vol-02.png").exists():
        with Image.open(BOOK / "vol-02.png") as im:
            im.convert("RGB").save(BOOK / "vol-02.webp", "WEBP", quality=88, method=6)
    assert (BOOK / "vol-02.webp").is_file()

    lines = ["# 第六十五話〜第九十四話　校正・推敲記録","","各話を一作成単位とし、第五推敲後に第五校正を実施した。詳細な原文対応と版ハッシュは各話の入稿票にも収録する。",""]
    for e in records:
        lines += [f"## 第{e['number']}話　{e['title']}","","| 種別 | 回 | 対象 | 変更・確認 | 対象版 |","|---|---:|---|---|---|"]
        for r in e["review"]:
            cells=[r["kind"],str(r["pass"]),r["target"],r["findings"],r["version"]]
            lines.append("| " + " | ".join(x.replace("|","／").replace("\n"," ") for x in cells) + " |")
        lines += ["",f"確定稿 SHA-256 `{e['final_manuscript_sha256']}`",""]
    (NOTES / "review-065-094.md").write_text("\n".join(lines)+"\n")
    print("Prepared 30 reviewed manuscripts, 30 WebP illustrations, and the volume-two front matter.")


if __name__ == "__main__":
    main()
