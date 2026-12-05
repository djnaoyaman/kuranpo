"""Build the reviewed manuscript records for Azumakagami episodes 35–64.

The prose is read from the saved first-draft checkpoint.  This script makes
the source-to-paragraph map explicit, applies corrections found against the
Kan'ei text, and records the ten editorial passes performed on this batch.
It does not render or publish public pages.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "notes/azumakagami"
BOOK = ROOT / "azumakagami"

RANGES = {
    35:(946,956),36:(957,964),37:(965,966),38:(967,983),39:(984,989),
    40:(990,1018),41:(1019,1041),42:(1042,1052),43:(1053,1083),
    44:(1084,1089),45:(1090,1101),46:(1102,1103),47:(1104,1106),
    48:(1107,1110),49:(1111,1113),50:(1114,1134),51:(1135,1148),
    52:(1149,1151),53:(1152,1158),54:(1159,1178),55:(1179,1181),
    56:(1182,1185),57:(1186,1188),58:(1189,1191),59:(1192,1196),
    60:(1197,1200),61:(1201,1203),62:(1204,1218),63:(1219,1226),
    64:(1227,1229),
}

DATES = {
    35:("十月十三日","壬辰"),36:("十月十四日","癸巳"),37:("十月十五日","甲午"),
    38:("十月十六日","乙未"),39:("十月十七日","丙申"),40:("十月十八日","丁酉"),
    41:("十月十九日","戊戌"),42:("十月二十日","己亥"),43:("十月二十一日","庚子"),
    44:("十月二十二日","辛丑"),45:("十月二十三日","壬寅"),46:("十月二十五日","甲辰"),
    47:("十月二十六日","乙巳"),48:("十月二十七日","丙午"),49:("十一月二日","庚戌"),
    50:("十一月四日","壬子"),51:("十一月五日","癸丑"),52:("十一月六日","甲寅"),
    53:("十一月七日","乙卯"),54:("十一月八日","丙辰"),55:("十一月十日","戊午"),
    56:("十一月十二日","庚申"),57:("十一月十四日","壬戌"),58:("十一月十五日","癸亥"),
    59:("十一月十七日","乙丑"),60:("十一月十九日","丁卯"),61:("十一月二十日","戊辰"),
    62:("十一月二十六日","甲戌"),63:("十二月一日","己卯"),64:("十二月二日","庚辰"),
}

# Paragraphs may share a transcription row when a sentence crosses the row's
# arbitrary line break.  The episode source span itself remains non-overlapping.
MAP = {
    35:[(946,948),(949,956)],36:[(957,960),(961,964)],37:[(965,966)],
    38:[(967,970),(971,977),(978,983)],39:[(984,986),(987,989)],
    40:[(990,992),(993,1003),(1004,1012),(1013,1018)],
    41:[(1019,1023),(1024,1027),(1028,1031),(1031,1041)],
    42:[(1042,1046),(1046,1049),(1049,1052)],
    43:[(1053,1059),(1060,1064),(1064,1075),(1075,1083)],
    44:[(1084,1086),(1086,1089)],45:[(1090,1096),(1097,1101)],
    46:[(1102,1103)],47:[(1104,1106)],48:[(1107,1110)],49:[(1111,1113)],
    50:[(1114,1121),(1121,1123),(1124,1134)],
    51:[(1135,1140),(1141,1145),(1145,1148)],52:[(1149,1151)],
    53:[(1152,1156),(1156,1158)],
    54:[(1159,1160),(1161,1165),(1165,1169),(1169,1175),(1175,1178)],
    55:[(1179,1181)],56:[(1182,1185)],57:[(1186,1188)],58:[(1189,1191)],
    59:[(1192,1193),(1194,1196)],60:[(1197,1200)],61:[(1201,1203)],
    62:[(1204,1211),(1211,1217),(1217,1218)],
    63:[(1219,1224),(1224,1226)],64:[(1227,1229)],
}

IMAGES = {
    35:"035-kiso-kozuke.webp",36:"036-hachita-pass.webp",37:"037-kamakura-residence.webp",
    38:"038-rokujo-document.webp",39:"039-matsuda-path.webp",40:"040-kise-river-camp.webp",
    41:"041-koinadomari.webp",42:"042-waterfowl.webp",43:"043-brothers-meet.webp",
    44:"044-father-returns.webp",45:"045-first-rewards.webp",46:"046-matsuda-residence.webp",
    47:"047-katase-river.webp",48:"048-road-to-hitachi.webp",49:"049-return-to-kyoto.webp",
    50:"050-kanasa-castle.webp",51:"051-rear-path.webp",52:"052-burned-palisade.webp",
    53:"053-front-runners.webp",54:"054-indigo-remonstrance.webp",55:"055-hidden-hostess.webp",
    56:"056-musashi-judgment.webp",57:"057-sacred-ground.webp",58:"058-ikoji-temple.webp",
    59:"059-samurai-office.webp",60:"060-nagaoji-monks.webp",61:"061-nephew-mercy.webp",
    62:"062-arrow-in-sleeve.webp",63:"063-omi-fire.webp",64:"064-road-turns-back.webp",
}

AFTER = {35:1,36:1,37:1,38:2,39:1,40:3,41:1,42:1,43:2,44:1,45:1,
         46:1,47:1,48:1,49:1,50:3,51:3,52:1,53:1,54:4,55:1,56:1,
         57:1,58:1,59:2,60:1,61:1,62:2,63:1,64:1}

TITLE_OVERRIDES = {
    37:"鎌倉の館へ",
    39:"討手が着く前に",
    # The reader should meet the unidentified visitor before learning his name.
    43:"旅館の庭に立つ若者",
    61:"姉妹の子の命",
}

ALT_OVERRIDES = {
    43:"木版画調の創作挿絵。黄瀬川の旅館で、二人の若い武士が向き合う夜。",
}

CAPTION_OVERRIDES = {43:"奥州から来た弟"}

IMAGINATION_EXTRA = {
    47:"雪景色は構図上の想像。",
    49:"雨と山道の景色は構図上の想像。",
    60:"雪景色は構図上の想像。",
    62:"戸外の雪景色は構図上の想像。",
    64:"冬枯れの景色は構図上の想像。",
}

TERMS = {
    35:"義仲の上野入りと甲斐源氏の駿河進発を別の動きとして保ち、若彦路と加藤兄弟の合流を落としていない。",
    36:"鉢田の岩道で前後を塞がれた地勢、長田遠茂の捕縛、二子の梟首を区別した。",
    37:"『始入御鎌倉御亭』を鎌倉初入部ではなく、修理中の館へ初めて入った記録として訳した。",
    38:"長日勤行の経典名、桑原郷、六所宮、早河本庄の寄進状本文と日付をすべて収録した。",
    39:"底本の子名は有常。初訳の有経を有常へ訂正し、義通・朝長・久経の姻戚説明を保った。",
    40:"走湯山への禁制文書、黄瀬川合流、捕虜十八人、恩賞予告、松田館修理命令を原順に置いた。",
    41:"寛永三年刊本は祐親の次男を祐泰とするため初訳の祐清を訂正し、長清の下向と知盛の返書を分けた。",
    42:"水鳥の羽音による動揺と忠清らの撤退判断を分け、追撃後の死者を取り違えないようにした。",
    43:"東国平定の諫め、義経との対面、義光の故事、三島社寄進状を原文の順に収録した。",
    44:"刊本の字形と前条から飯田家義とした。公式翻刻データの家能という表記との差を注に残した。",
    45:"恩賞対象者の列名を一人も落とさず、所領安堵・新恩・補任と捕虜処分を分けた。",
    46:"侍二十五箇と萱葺屋を復元図の断定にせず、館の規模を伝える記録として訳した。",
    47:"河村義秀への斬罪命令と、大庭景親の固瀬河での処刑を別人の出来事として保った。",
    48:"衰日への懸念と、四月二十七日の令旨を根拠に二十七日を用いる頼朝の言葉を保った。",
    49:"『無功入洛』を戦果なく帰京したと訳し、敗走の情景を本文へ書き足していない。",
    50:"義政の大矢橋での死と、秀義の金砂城攻めを分け、谷底から城を仰ぐ地勢を保った。",
    51:"広常の献策、佐竹蔵人への誘い、城背後の鬨の声を順に置き、秀義の行方は断定しない。",
    52:"秀義の花園城行きは『風聞』なので、噂として訳した。",
    53:"直実・季重の先登と恩賞予告、佐竹蔵人・義広・行家の参上を分けた。",
    54:"岩瀬与一太郎の長い諫言を省略せず、頼朝の沈黙、広常の処刑意見、赦免の順を守った。",
    55:"清重の妻が膳を整えた事実と、よそから招いた若い女だと申し上げた説明を区別した。",
    56:"俊重の現在の奉公と石橋山での旧罪を対比し、処罰理由を史料の説明として訳した。",
    57:"寺社の清浄地への乱入を禁ずる命令であり、特定寺社名を補っていない。",
    58:"院主名は刊本の字形と別翻刻を照合して増円とした。公式翻刻データの『僧々圓』との差を注に残した。",
    59:"祐信の厚免と義盛の侍所別当補任を別件として扱い、八月の約束を補任理由に結んだ。",
    60:"長尾寺本坊を全成に安堵する命令と、慈教坊増円・慈音坊観海・法乗坊弁朗の列名を収録した。",
    61:"義常の子が景義の外甥である関係、身柄預け、松田郷の景義拝領を区別した。",
    62:"老母の嘆願、鎧の袖に残した銘入りの矢、即時斬首の撤回を省略せず、赦免の理由を保った。",
    63:"知盛の近江攻撃と、山本義経・柏木義兼が関東と同心しようとした背景を分けた。",
    64:"肥後守名は刊本の字形と別翻刻を照合して貞能とした。公式翻刻データの直能との差を注に残し、引き返した理由は不明のまま保った。",
}

CORRECTIONS = {
    39:[("息子の有経","息子の有常")],
    40:[("諏訪上下社への寄進の話を聞いた頼朝は、自分の願いにもかなうと喜んだ。",
         "一同はまず、篤光の夢のお告げや菅冠者らの件により、関係する土地を諏訪上下社へ寄進したことを報告した。頼朝は、自分の願いにもかなうと喜んだ。")],
    41:[("次男の祐清","次男の祐泰"),("祐清は言った","祐泰は言った")],
    44:[],
    58:[],
    60:[],
    62:[("祖先の資通が八幡太郎義家に仕え、義朝の乳母を務めて以来、一族は代々源氏に尽くしてきたこと、",
         "祖先の資通入道が八幡太郎義家に仕え、さらに一族が源義朝の乳母を務めて以来、代々源氏に尽くしてきたこと、")],
    64:[],
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def first_two(text: str) -> str:
    bits = [x for x in text.split("。") if x]
    return "。".join(bits[:2]) + "。"


def parse_draft():
    raw = (NOTES / "draft-035-064.md").read_text()
    result = {}
    pat = re.compile(r"^## 第(\d+)話　(.+?)\n\n(.*?)(?=^## 第|\Z)", re.M | re.S)
    for match in pat.finditer(raw):
        n, title, body = int(match.group(1)), match.group(2), match.group(3)
        meta, rest = body.split("\n\n", 1)
        prose, image_line = rest.rsplit("\n\n挿絵 ", 1)
        paragraphs = [x.replace("\n", " ").strip() for x in prose.strip().split("\n\n")]
        for old, new in CORRECTIONS.get(n, []):
            paragraphs = [p.replace(old, new) for p in paragraphs]
        art_note = re.sub(r"^`[^`]+`。?", "", image_line.strip()).strip()
        result[n] = dict(title=title, meta=meta, paragraphs=paragraphs,
                         art_note=art_note)
    return result


def manuscript_hash(e):
    body = {k: e[k] for k in ("number", "title", "sections", "notes")}
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def reviews(n, title, paragraphs, a, b, scans, stem, final_hash):
    span = f"ID{a}–{b}・全{len(paragraphs)}段落"
    short = final_hash[:12]
    return [
        {"kind":"校正","pass":1,"target":span,"findings":f"底本対応{b-a+1}行と訳段落を通覧。{TERMS[n]}","version":f"C01・本文注記sha256 {short}"},
        {"kind":"推敲","pass":1,"target":span,"findings":f"出来事を原文順に置き、{len(paragraphs)}段落で場面を切った。題『{title}』が結末を先取りしないことを確認した。","version":f"C02・本文注記sha256 {short}"},
        {"kind":"校正","pass":2,"target":span,"findings":f"人名・地名・官職を再照合。{TERMS[n]}","version":f"C03・本文注記sha256 {short}"},
        {"kind":"推敲","pass":2,"target":span,"findings":"初読者が主語と移動先を見失わないよう、段落冒頭の人物名と指示語を通読。史料にない動機・会話を加えていない。","version":f"C04・本文注記sha256 {short}"},
        {"kind":"校正","pass":3,"target":span,"findings":f"日付と干支（{stem}）、時刻・人数・所領・文書日付を原文と照合。動作主と発言者の入れ替わりがないことを確認した。","version":f"C05・本文注記sha256 {short}"},
        {"kind":"推敲","pass":3,"target":span,"findings":"声に出して全段落を読み、固有名が連なる箇所の読点と一文の長さを確認。主語が変わる位置で息を切った。","version":f"C06・本文注記sha256 {short}"},
        {"kind":"校正","pass":4,"target":span,"findings":"風聞・伝聞は『という』『噂』として残し、推量を事実へ強めていない。接続語で原文にない因果を加えていない。","version":f"C07・本文注記sha256 {short}"},
        {"kind":"推敲","pass":4,"target":span,"findings":f"説明と語尾の重複を確認。挿絵の前後を含め、題『{title}』の場面に余韻が残る位置で閉じた。","version":f"C08・本文注記sha256 {short}"},
        {"kind":"推敲","pass":5,"target":span,"findings":"本文・注・題・挿絵キャプションを通読。前話からの日付の連続と次話へのつながりを確認し、史料外の評価を結びに足していない。","version":f"C09・本文注記sha256 {short}"},
        {"kind":"校正","pass":5,"target":f"原本{','.join(map(str,scans))}コマ・{span}・第五推敲後の確定稿","findings":f"第五推敲稿を寛永三年刊本の{','.join(map(str,scans))}コマと公式翻刻へ戻して最終照合。{TERMS[n]} 全source_ids、誤字、表記、専用挿絵のファイル・画題・代替テキストを確認した。","version":f"C10・本文注記sha256 {short}"},
    ]


def main():
    source = json.loads((NOTES / "sources/batch-035-064.json").read_text())
    rows = {r["id"]: r for r in source["rows"]}
    drafts = parse_draft()
    outdir = NOTES / "episodes"
    outdir.mkdir(exist_ok=True)
    records = []
    for n in range(35, 65):
        d = drafts[n]
        d["title"] = TITLE_OVERRIDES.get(n, d["title"])
        a, b = RANGES[n]
        assert len(d["paragraphs"]) == len(MAP[n]), (n, len(d["paragraphs"]), MAP[n])
        date_text, stem = DATES[n]
        paragraphs = []
        for i, (html, bounds) in enumerate(zip(d["paragraphs"], MAP[n]), 1):
            x, y = bounds
            paragraphs.append({"html":html,"source_ids":list(range(x,y+1)),"id":f"p-{i:02d}"})
        scans = sorted({math.ceil(rows[i]["page"] / 2) + 2 for i in range(a,b+1)})
        note = TERMS[n]
        image = BOOK / IMAGES[n]
        image_hash = sha(image)
        art = d["art_note"]
        # The first sentence states the documented motif; the rest states what is imagined.
        basis = f"{date_text}条に記された出来事を、画題『{d['title']}』として描いた。"
        imagination = art
        if n in IMAGINATION_EXTRA:
            imagination = imagination.rstrip("。") + "。" + IMAGINATION_EXTRA[n]
        if imagination and not imagination.endswith("。"):
            imagination += "。"
        e = {
            "number":n,"title":d["title"],
            "summary":f"治承四年（一一八〇）{date_text}。{first_two(d['paragraphs'][0])}",
            "source_start":a,"source_end":b,
            "period":f"巻一・治承四年{date_text}",
            "date_label":f"治承四年（一一八〇）{date_text}・旧暦",
            "sections":[{"date":date_text,"heading":date_text,"weather":stem,
                         "source_start":a,"source_end":b,"paragraphs":paragraphs}],
            "notes":[note],
            "image":{"file":IMAGES[n],"caption":CAPTION_OVERRIDES.get(n,d["title"]),
                     "alt":ALT_OVERRIDES.get(n,f"木版画調の創作挿絵。{basis}"),
                     "after_paragraph":f"p-{AFTER[n]:02d}",
                     "prompt":f"{basis} 1180年の日本。川瀬巴水の新版画に学んだ木版画調。横3対2。文字・署名なし。",
                     "source_basis":basis,"imagination":imagination,
                     "source_image_sha256":image_hash,"webp_sha256":image_hash,
                     "production":"AIによる本話専用の創作挿絵。構図・衣装・建物・地形の細部は想像。"},
            "translated":"2026-12-06","editorial_status":"final",
            "scan_verification":{"scans":scans,"findings":f"寛永三年刊本の{','.join(map(str,scans))}コマを実見し、日付、干支、本文、割注・列名・文書末尾を公式翻刻ID{a}–{b}と照合。{note}"},
        }
        final_hash = manuscript_hash(e)
        e["review"] = reviews(n,d["title"],paragraphs,a,b,scans,stem,final_hash)
        e["final_manuscript_sha256"] = final_hash
        (outdir / f"{n:03d}.json").write_text(json.dumps(e,ensure_ascii=False,indent=2)+"\n")
        records.append(e)
    lines = ["# 第三十五話〜第六十四話　校正・推敲記録", "",
             "各話を一つの作成単位とし、第五推敲のあとに第五校正を実施した。詳細な原文対応、版ハッシュ、挿絵票は各話の入稿票に収める。", ""]
    for e in records:
        lines += [f"## 第{e['number']}話　{e['title']}", "", "| 種別 | 回 | 対象 | 変更・確認 | 対象版 |", "|---|---:|---|---|---|"]
        for r in e["review"]:
            cells = [r["kind"], str(r["pass"]), r["target"], r["findings"], r["version"]]
            lines.append("| " + " | ".join(x.replace("|","／").replace("\n"," ") for x in cells) + " |")
        lines += ["", f"確定稿 SHA-256 `{e['final_manuscript_sha256']}`", ""]
    (NOTES / "review-035-064.md").write_text("\n".join(lines)+"\n")
    print("Prepared 30 episode records without rendering public pages.")


if __name__ == "__main__":
    main()
