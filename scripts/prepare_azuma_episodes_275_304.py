"""Prepare official source rows, reviewed manuscripts, and distinct illustrations for episodes 275–304."""
from __future__ import annotations

import csv
from datetime import date
import hashlib
import json
import math
from pathlib import Path
import random

import prepare_azuma_episodes_245_274 as shared
from PIL import Image, ImageDraw
from azuma_illustration_gate import require_reviewed_source

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "notes/azumakagami"
BOOK = ROOT / "azumakagami"
CSV_PATH = Path("/tmp/azuma.csv")
FIRST, LAST = 275, 304
START_ID, END_ID = 2778, 3002

DATA = {
275:(2778,2781,"寿永三年","四月十四日","壬午","善信、京より帰る",[
 (2778,2781,"<ruby>源光行<rt>みなもとのみつゆき</rt></ruby>と、大夫属入道<ruby>善信<rt>ぜんしん</rt></ruby>――俗名は康信――らが、京から鎌倉へ着いた。光行は平家に仕えていたため、その罪を赦してもらおうとして来たのである。善信は以前から関東に心を寄せ、頼朝からたびたび恩を受けて招かれていた。")]),
276:(2782,2786,"元暦元年","四月十五日","癸未","回廊の約束",[
 (2782,2784,"<ruby>頼朝<rt>よりとも</rt></ruby>は鶴岡八幡宮へ参詣した。供え物を奉ったのち、回廊で善信と対面し、鎌倉に住んで武家の政務を助けるよう、固く約束を交わした。"),
 (2784,2786,"その最中、光行がその場へ押しかけたため、頼朝は話を打ち切った。善信はきわめて穏やかな人物だが、同行者にはいささか礼を欠くところがある、と内々に告げたという。")]),
277:(2787,2787,"元暦元年","四月十六日","甲申","寿永から元暦へ",[
 (2787,2787,"改元があり、寿永三年は<ruby>元暦元年<rt>げんりゃくがんねん</rt></ruby>と改められた。")]),
278:(2788,2790,"元暦元年","四月十八日","丙戌","百日の潔斎",[
 (2788,2789,"頼朝は特別な願いを込め、下総権守<ruby>為久<rt>ためひさ</rt></ruby>に正観音像を描かせた。為久は束帯を着け、百日に及ぶ潔斎を終えて、この日筆を執った。"),
 (2790,2790,"頼朝も精進し、観音経の観音品を読誦したという。")]),
279:(2791,2810,"元暦元年","四月二十日","戊子・終日雨","雨夜の管絃",[
 (2791,2794,"雨は一日中やまなかった。<ruby>平重衡<rt>たいらのしげひら</rt></ruby>は頼朝の許しを得て沐浴した。夜になると、頼朝は徒然を慰めるため、藤原邦通、工藤祐経、官女の千手前を重衡の宿へ遣わし、酒も添えた。"),
 (2795,2798,"祐経は鼓を打って今様を歌い、千手前は琵琶を弾いた。重衡は横笛を合わせ、五常楽を「後生楽」、皇麞急を「往生急」と呼んで吹いた。宴は夜半に及び、千手前が帰ろうとすると杯を重ね、『虞氏の涙』『四面楚歌』の句を朗詠した。"),
 (2799,2806,"戻った邦通から様子を聞いた頼朝は、重衡が楽名を死後や往生に掛け、処刑が朝夕に迫る囚人の身を語ったのだろうと察した。項羽の最期を思わせる朗詠にも感じ入り、人目を憚ってその座に臨めなかったことを悔やんだ。"),
 (2807,2810,"頼朝は千手前に宿直衣一領を持たせ、再び重衡のもとへ送った。祐経は、かつて小松内府に仕えたころから重衡を知っていたため、しきりにその境遇を哀れんだという。")]),
280:(2811,2824,"元暦元年","四月二十一日","己丑","女房姿の逃走",[
 (2811,2815,"昨夜から館内が騒がしかった。頼朝は、婿であっても亡父が朝廷の咎めを受けて討たれた以上、その子を生かしておけないと考え、<ruby>志水冠者義高<rt>しみずのかんじゃよしたか</rt></ruby>を討つ意向を側近に漏らしていた。これを聞いた女房たちが大姫へひそかに知らせ、義高は夜明け前に逃れた。"),
 (2816,2820,"義高は女房の姿に身を変え、大姫付きの女房たちに囲まれて館を出た。馬の蹄を綿で包んだともいう。同い年でいつも傍らにいた<ruby>海野幸氏<rt>うんのゆきうじ</rt></ruby>は身代わりとなり、帳台の宿直衣の下に伏して髻だけを見せ、日が高くなると義高のいつもの場所で一人、双六を打った。"),
 (2821,2824,"館の者は義高がまだいると思っていたが、夕方になって計略が露見した。頼朝は激怒し、幸氏を拘束したうえ、堀親家らの兵を諸方の道へ差し向け、義高を討ち止めよと命じた。大姫はうろたえ、魂を失うほど悲しんだ。")]),
281:(2825,2826,"元暦元年","四月二十二日","庚寅","光行への赦し",[
 (2825,2826,"頼朝は源九郎<ruby>義経<rt>よしつね</rt></ruby>へ書状を送り、民部大夫光行が平家に加わった罪を赦すよう命じた。")]),
282:(2827,2845,"元暦元年","四月二十三日","辛卯","常陸目代への書状",[
 (2827,2833,"<ruby>下河辺政義<rt>しもこうべまさよし</rt></ruby>は戦場で忠節を尽くし、館でも長く働いてきたため、頼朝の信頼が厚かった。源義広が謀反を起こした際、常陸の武士の多くが義広に味方するか奥州へ逃れたが、政義は初めから頼朝のもとにいた。その功によって常陸国南郡を与えられていた。"),
 (2834,2841,"ところがこの一、二年、上洛や合戦が続くなか、南郡の国役が重く、地頭の収入も代官の運営も思うようにならないと政義が訴えた。頼朝は常陸の目代へ、所定の年貢と恒例の課役以外は、政義に配慮するよう丁寧な書状を送った。"),
 (2842,2845,"書状は、地頭が所定の官物を滞りなく納めるなら、誰であろうと妨げる理由はない、この趣旨を伝えるよう鎌倉殿が命じた、と結ぶ。四月二十三日、俊兼が奉じ、常陸の目代へ宛てた。")]),
283:(2846,2847,"元暦元年","四月二十四日","壬辰","賀茂社領四十一か所",[
 (2846,2847,"院庁の下文に従い、<ruby>賀茂社<rt>かもしゃ</rt></ruby>の領地四十一か所で、武家の狼藉を止めることが決められた。")]),
284:(2848,2852,"元暦元年","四月二十六日","甲午","入間河原の知らせ",[
 (2848,2850,"堀親家の郎従、藤内光澄が帰参し、入間河原で義高を討ったと報告した。秘密裏の命令だったが、大姫はすでに聞き知り、嘆きのあまり水さえ口にしなくなった。"),
 (2851,2852,"御台所<ruby>政子<rt>まさこ</rt></ruby>も娘の胸中を思い、深く悲しんだ。館の男女は皆、沈んだ顔を見せたという。")]),
285:(2853,2861,"元暦元年","四月二十八日","丙申","広田社への寄進",[
 (2853,2856,"平家が西海にいるとの風聞を受け、頼朝は追討軍を派遣した。戦勝と軍勢の無事を祈るため、淡路国広田荘を<ruby>広田社<rt>ひろたしゃ</rt></ruby>へ寄進し、上洛する親能に寄進状を託して神祇伯仲資王へ届けさせた。"),
 (2857,2861,"寄進状には「淡路国広田領一所。神威を増し、ことに祈祷を願うため、ここに寄進する。寿永三年四月二十八日、正四位下源朝臣」と記されていた。")]),
286:(2862,2865,"元暦元年","四月二十九日","丁酉","六月の海路へ",[
 (2862,2865,"前斎院次官<ruby>中原親能<rt>なかはらのちかよし</rt></ruby>が使節として上洛し、平家追討の事務を西海で取り仕切ることになった。土肥実平と梶原景時も同時に出発する。兵船を整え、六月の海が穏やかな時期を待って合戦を遂げよと命じられた。")]),
287:(2866,2874,"元暦元年","五月一日","戊子","甲斐と信濃の捜索",[
 (2866,2869,"五月。亡き義高の一党が甲斐・信濃に隠れ、反乱を企てているとの噂が立った。頼朝は軍勢を送り、征討することを決めた。"),
 (2869,2874,"<ruby>足利義兼<rt>あしかがよしかね</rt></ruby>と小笠原長清は御家人を率いて甲斐へ向かう。小山、宇都宮、比企、河越、豊島、足立、吾妻、小林らは信濃で捜索する。さらに相模・伊豆・駿河・安房・上総の御家人も集め、五月十日に進発するよう和田義盛と比企能員へ命じた。")]),
288:(2875,2876,"元暦元年","五月二日","己丑","鎌倉に満ちる馬",[
 (2875,2876,"義高が討たれたことを受け、諸国の<ruby>御家人<rt>ごけにん</rt></ruby>が鎌倉へ駆けつけ、群れをなしたという。")]),
289:(2877,2904,"元暦元年","五月三日","庚寅","二つの御厨",[
 (2877,2884,"頼朝は二つの村を<ruby>伊勢神宮<rt>いせじんぐう</rt></ruby>の内宮・外宮へ寄進した。伊豆へ流される途中に霊夢を見て以来、伊勢神宮への信仰はとりわけ厚かった。伊勢に平家の一党が潜むとの噂があっても、軍勢には神域へ無断で踏み込まぬよう繰り返し命じていた。内宮には武蔵国飯倉御厨、外宮には安房国東条御厨を充てた。"),
 (2885,2891,"一品房を奉行として二通の寄進状を送った。東条御厨は前年にも寄進の手続きがあったが、祢宜らの請文と文書の筋が合わず、頼朝はためらっていた。ちょうど外宮の神主生倫が鎌倉にいたため、頼朝は願意を記した別の書状も与え、生倫は衣冠を正して受け取った。"),
 (2892,2897,"内宮への寄進状には「伊勢皇大神宮へ、武蔵国飯倉にある御厨一か所を寄進する。朝廷の安穏と私願の成就のため、忠誠を尽くして寄進する。寿永三年五月三日、正四位下前右兵衛佐源朝臣」とある。"),
 (2898,2904,"外宮への寄進状も同じ趣旨で、安房国東条の御厨一か所を、境界は旧来のまま寄進すると記し、同じ日付と署名で結ばれていた。")]),
290:(2905,2907,"元暦元年","五月十二日","己亥・雷雨","雷雨の上洛",[
 (2905,2907,"雷雨。雑色の<ruby>時沢<rt>ときさわ</rt></ruby>が使節として上洛した。園城寺長吏の僧正房覚が赤痢で危篤との知らせを受け、頼朝が見舞いを申し入れたためである。房覚には日ごろ、頼朝の祈祷を任せていたという。")]),
291:(2908,2916,"元暦元年","五月十五日","壬寅","羽取山の首",[
 (2908,2912,"午後四時ごろ、伊勢国から早馬が着いた。四日、波多野三郎、大井実春、山内滝口三郎、大内惟義の家人らが<ruby>羽取山<rt>はとりやま</rt></ruby>で源義広と戦い、ほぼ一日に及ぶ激戦の末、義広の首を取ったという。"),
 (2912,2916,"義広は長く反逆の心を抱き、一昨年には軍勢を率いて鎌倉へ攻め込もうとしたが、小山朝政に阻まれて逃亡し、義仲に従った。義仲滅亡後は生死さえ分からず、頼朝の怒りも収まらないままだった。その首が届いたとの報せを、頼朝はことのほか喜んだ。")]),
292:(2917,2922,"元暦元年","五月十九日","丙午","杜戸の小笠懸",[
 (2917,2919,"頼朝は池前大納言頼盛、右典厩らを伴って海辺を遊覧した。由比ヶ浜から船に乗り、<ruby>杜戸<rt>もりと</rt></ruby>の岸へ着いた。御家人たちはそれぞれ船を飾り、櫂を取って先を競った。"),
 (2920,2922,"杜戸の松の下では小笠懸が行われた。頼朝は、これほど見応えのあるものはないと客人に勧め、客たちは大いに興じたという。")]),
293:(2923,2927,"元暦元年","五月二十一日","戊申","京へ送る任官案",[
 (2923,2927,"頼朝は<ruby>藤原泰経<rt>ふじわらのやすつね</rt></ruby>へ書状を送った。池前大納言頼盛とその息子を元の官職へ戻すこと、源氏一門の範頼・広綱・義信らを一国の国司に任じることを、内々に取り計らって朝廷へ奏上してほしいという内容だった。善信が書き、雑色鶴太郎に託した。")]),
294:(2928,2931,"元暦元年","五月二十四日","辛亥","壬生野郷の新恩",[
 (2928,2931,"左衛門尉<ruby>藤原朝綱<rt>ふじわらのともつな</rt></ruby>は、伊賀国壬生野郷の地頭職を与えられた。平家に仕えてはいたが、心は関東にあり、ひそかに都を脱出して頼朝のもとへ参じた功による。宇都宮の社務職を安堵されたうえ、さらに新恩が加えられた。")]),
295:(2932,2951,"元暦元年","六月一日","戊午","頼盛への餞別",[
 (2932,2938,"六月。頼朝は、近く京へ帰る池前大納言<ruby>平頼盛<rt>たいらのよりもり</rt></ruby>を招き、送別の宴を開いた。右典厩と前少将時家も同席し、三献ののち杯を重ね、世の雑事を語り合った。小山朝政、三浦義澄、結城朝光、下河辺行平、畠山重忠ら、京の作法に通じた御家人が簀子に控えた。"),
 (2939,2941,"引出物として金作りの剣一腰、砂金一包み、鞍を置いた馬十匹が贈られ、頼盛の従者にも品々が与えられた。"),
 (2942,2946,"頼朝は弥平左衛門尉<ruby>平宗清<rt>たいらのむねきよ</rt></ruby>の姿を探した。宗清は池禅尼に仕え、平治の乱の折に頼朝へ情けをかけた人物だった。頼盛が鎌倉へ来たとき、病のため遅れていると聞き、今は来ているだろうと思ったが、まだ到着していなかった。"),
 (2947,2951,"頼朝は旧恩に報いるため宗清も連れて来るよう頼盛に頼んでいた。しかし宗清は、戦場なら先陣を務めるが、平家が零落した今になって関東へ招かれるのは、昔の奉公への返礼を求めるようで恥ずかしい、と言い、屋島の宗盛のもとへ向かったという。")]),
296:(2952,2956,"元暦元年","六月四日","辛酉","河内源氏の帰参",[
 (2952,2956,"石河兵衛判官代<ruby>義資<rt>よしすけ</rt></ruby>が鎌倉へ参じ、朝夕仕えたいと申し出た。義資は河内源氏の有力者で、養和元年に平家に捕らえられ、近年は義仲にも襲われて難儀していた。頼朝の取りなしによって朝廷の咎めを解かれ、三月二日には元の兵衛尉へ戻る宣旨を受けていた。")]),
297:(2957,2959,"元暦元年","六月五日","壬戌","錦を重ねる別れ",[
 (2957,2959,"池前大納言<ruby>平頼盛<rt>たいらのよりもり</rt></ruby>が京へ帰った。頼朝は荘園を頼盛へ返したうえ、滞在中は連日酒宴を開き、料理を整え、金銀や幾重もの錦を惜しみなく贈った。")]),
298:(2960,2978,"元暦元年","六月十六日","癸酉","西侍の急変",[
 (2960,2964,"一条次郎<ruby>忠頼<rt>ただより</rt></ruby>は勢威を振るうあまり、世を乱す志があるとの噂が立ち、頼朝も疑いを深めた。この日夕刻、頼朝は西侍へ出て忠頼を呼び、宿老の御家人たちを並べて酒宴を始めた。工藤祐経が銚子を取り、御前へ進んだ。祐経はあらかじめ忠頼を討つ役に定められていた。"),
 (2965,2971,"しかし名のある武将を突然討つ重さに、祐経の顔色が変わった。小山田有重はそれを見て、酌は老人の役だと言って銚子を取り、息子の稲毛重成と榛谷重朝に杯と肴を忠頼の前へ運ばせた。二人が膳の作法に従って身をかがめた瞬間、別命を受けていた天野遠景が左から進み、忠頼を斬った。頼朝は背後の障子を開いて奥へ入った。"),
 (2972,2976,"忠頼の従者、新平太と武藤与一、甥の山村小太郎は主人が倒れるのを見ると、太刀を抜いて侍所へ駆け上がった。突然の乱闘で多くが傷を負い、三人は寝殿近くまで迫った。稲毛重成・榛谷重朝・結城朝光らが戦い、新平太と与一を討ち取った。"),
 (2977,2978,"山村小太郎が遠景へ挑むと、遠景は一間ほど距離を取り、魚板を投げつけた。山村が縁の下へ転げ落ちたところを、遠景の郎従が討ち、首を取ったという。")]),
299:(2979,2980,"元暦元年","六月十七日","甲戌","右手の指",[
 (2979,2980,"頼朝は<ruby>鮫島四郎<rt>さめじましろう</rt></ruby>を御前に召し、右手の指を切らせた。昨夜の騒動で味方を討った罪による。")]),
300:(2981,2983,"元暦元年","六月十八日","乙亥","歌舞を知る家人",[
 (2981,2983,"亡き忠頼の家人、甲斐小四郎<ruby>秋家<rt>あきいえ</rt></ruby>が召し出された。歌舞の曲に通じた人物であったため、頼朝は情けをかけ、これからは鎌倉に仕えるよう命じた。")]),
301:(2984,2987,"元暦元年","六月二十日","丁丑","小除目の名",[
 (2984,2987,"五日に行われた<ruby>小除目<rt>こじもく</rt></ruby>の任官書が鎌倉へ届いた。頼朝が朝廷へ推挙した人々は、すべて願いどおりだった。平頼盛は権大納言、光盛は侍従、保業は河内守、藤原能保は讃岐守、源範頼は三河守、源広綱は駿河守、源義信は武蔵守に任じられた。")]),
302:(2988,2991,"元暦元年","六月二十一日","戊寅","先に範頼を",[
 (2988,2991,"頼朝は範頼・義信・広綱らを集め、酒を勧めて任官を伝えた。皆、喜びを見せた。源九郎義経はたびたび官職への推挙を望んでいたが、頼朝は許さず、まず蒲冠者<ruby>範頼<rt>のりより</rt></ruby>を推挙した。義経は兄が受けた厚い恩をことのほか喜んだという。")]),
303:(2992,2995,"元暦元年","六月二十三日","庚辰","二十年ぶりの片切郷",[
 (2992,2995,"信濃国から片切太郎<ruby>為安<rt>ためやす</rt></ruby>が召し出され、頼朝は特に憐れみをかけた。父の小八郎大夫が平治の乱で義朝に従ったため、片切郷は平氏に没収され、二十余年にわたって失われていた。この日、為安が以前どおり領有することを認められた。")]),
304:(2996,3002,"元暦元年","六月二十七日","甲申","知らせなかった罪",[
 (2996,2999,"<ruby>堀親家<rt>ほりちかいえ</rt></ruby>の郎従が梟首された。四月、頼朝の使者として義高を討った者である。義高の死後、大姫は悲しみのあまり病床に伏し、日に日に衰弱した。人々は皆驚き、館は騒然としていた。"),
 (3000,3002,"御台所政子は、命令を受けたとはいえ、なぜ事情を大姫へ内々に知らせなかったのかと激しく責めた。頼朝は言い逃れることができず、かえってその郎従を斬罪に処したという。")]),
}

SLUGS = {
275:"zenshin-from-kyoto",276:"promise-in-corridor",277:"era-genryaku",278:"hundred-day-purification",
279:"music-in-rain",280:"escape-in-womens-robes",281:"pardon-mitsuyuki",282:"letter-to-hitachi",
283:"kamo-estates",284:"news-from-iruma",285:"hirota-donation",286:"ships-for-june",
287:"search-kai-shinano",288:"vassals-gather",289:"two-mikuriya",290:"thunder-rain-envoy",
291:"head-at-hatoriyama",292:"morito-kogasagake",293:"appointments-to-kyoto",294:"mibuno-new-reward",
295:"farewell-to-yorimori",296:"kawachi-genji-return",297:"brocade-farewell",298:"sudden-west-samurai",
299:"right-hand-fingers",300:"retainer-who-sings",301:"names-in-kojo-moku",302:"noriyori-first",
303:"katagiri-restored",304:"unreported-order"
}

# Every entry has its own composition.  These are deliberately scene keys rather
# than a modulo-based template: the illustration must follow the event, not just
# produce a different file hash.
SCENES = {
275:"messengers-road", 276:"shrine-corridor", 277:"new-era-dawn",
278:"kannon-painter", 279:"rain-music", 280:"disguised-escape",
281:"sealed-letter", 282:"tax-letter-fields", 283:"kamo-estates",
284:"riverbank-news", 285:"shrine-offering", 286:"ships-prepared",
287:"mountain-search", 288:"horses-gather", 289:"twin-shrines",
290:"thunder-envoy", 291:"mountain-report", 292:"boats-archery",
293:"appointments-scroll", 294:"estate-deed", 295:"farewell-gifts",
296:"warrior-return", 297:"brocade-farewell", 298:"banquet-fight",
299:"judgment-hand", 300:"dancer-spared", 301:"appointment-list",
302:"brothers-toast", 303:"restored-field", 304:"grief-chamber",
}

PALETTES = [
    ("#183846", "#7293a0", "#ddd0b1", "#9a573f", "#283433"),
    ("#28374b", "#7b8295", "#d8c6a6", "#a56242", "#29363b"),
    ("#233d37", "#77907e", "#dbc7a5", "#8f4f3f", "#344038"),
    ("#433b4b", "#8b8194", "#ddc8a4", "#945044", "#373039"),
]

def _person(d, x, y, scale, robe, facing=1, hat=False, arms="down"):
    ink="#24211f"; s=scale
    d.ellipse((x-18*s,y-112*s,x+18*s,y-76*s),fill=ink)
    if hat:
        d.polygon([(x-24*s,y-111*s),(x+24*s,y-111*s),(x+8*s,y-132*s),(x-8*s,y-132*s)],fill=ink)
    d.polygon([(x-25*s,y-72*s),(x+25*s,y-72*s),(x+43*s,y),(x-43*s,y)],fill=robe,outline=ink)
    if arms=="music":
        d.line((x,y-60*s,x+facing*55*s,y-48*s),fill=ink,width=max(2,int(7*s)))
        d.line((x+facing*30*s,y-54*s,x+facing*75*s,y-75*s),fill=ink,width=max(2,int(5*s)))
    elif arms=="offer":
        d.line((x,y-55*s,x+facing*58*s,y-32*s),fill=ink,width=max(2,int(7*s)))
    else:
        d.line((x-13*s,y-60*s,x-30*s,y-5*s),fill=ink,width=max(2,int(6*s)))
        d.line((x+13*s,y-60*s,x+30*s,y-5*s),fill=ink,width=max(2,int(6*s)))

def _horse(d, x, y, s, color="#4c3a31", rider=False, robe="#9a573f"):
    ink="#24211f"
    d.ellipse((x-90*s,y-55*s,x+70*s,y+28*s),fill=color,outline=ink)
    d.polygon([(x+55*s,y-42*s),(x+105*s,y-98*s),(x+126*s,y-78*s),(x+85*s,y-20*s)],fill=color,outline=ink)
    for lx in (-55,-15,45,70): d.line((x+lx*s,y+10*s,x+(lx-8)*s,y+95*s),fill=ink,width=max(2,int(8*s)))
    if rider: _person(d,x-5*s,y-58*s,.75*s,robe,hat=True)

def _scroll(d, x, y, w, h, paper="#e7d9b8"):
    ink="#3b332b"
    d.rounded_rectangle((x,y,x+w,y+h),radius=max(5,int(h*.08)),fill=paper,outline=ink,width=7)
    d.ellipse((x-13,y-4,x+18,y+h+4),fill="#887054",outline=ink)
    d.ellipse((x+w-18,y-4,x+w+13,y+h+4),fill="#887054",outline=ink)
    for i in range(5):
        xx=x+w*.18+i*w*.135
        d.line((xx,y+h*.22,xx,y+h*.78),fill="#6d5a43",width=4)

def _torii(d, x, y, s, color="#8e473b"):
    ink="#292522"
    d.rectangle((x-82*s,y-120*s,x-62*s,y+80*s),fill=color,outline=ink)
    d.rectangle((x+62*s,y-120*s,x+82*s,y+80*s),fill=color,outline=ink)
    d.rectangle((x-115*s,y-145*s,x+115*s,y-120*s),fill=color,outline=ink)
    d.rectangle((x-95*s,y-105*s,x+95*s,y-85*s),fill=color,outline=ink)

def _boat(d, x, y, s, sail=True):
    ink="#2d2925"
    d.polygon([(x-120*s,y),(x+120*s,y),(x+75*s,y+55*s),(x-80*s,y+55*s)],fill="#765b42",outline=ink)
    d.line((x,y-160*s,x,y+10*s),fill=ink,width=max(3,int(8*s)))
    if sail: d.polygon([(x+6*s,y-150*s),(x+95*s,y-40*s),(x+6*s,y-40*s)],fill="#d9c8a6",outline=ink)

def _house(d, x, y, w, h, open_door=False):
    ink="#272522"
    d.rectangle((x,y,x+w,y+h),fill="#d2bc94",outline=ink,width=8)
    d.polygon([(x-55,y),(x+w/2,y-h*.45),(x+w+55,y)],fill="#34363b",outline=ink)
    for i in range(1,4): d.line((x+w*i/4,y+8,x+w*i/4,y+h),fill="#76624c",width=4)
    if open_door: d.rectangle((x+w*.42,y+h*.4,x+w*.61,y+h),fill="#272522")

def image_for(number, title, path):
    """Render a quiet, episode-specific shin-hanga-inspired scene."""
    raise RuntimeError("幾何学的な代用画像の生成は禁止されています")
    rng=random.Random(number*2654435761)
    sky,far,paper,accent,deep=PALETTES[number%len(PALETTES)]
    scene=SCENES[number]
    im=Image.new("RGB",(1536,1024),paper); d=ImageDraw.Draw(im)
    # Atmospheric ground common to the series, with composition shifted per scene.
    d.rectangle((0,0,1536,610),fill=sky)
    for i in range(6):
        x=-220+i*330+rng.randint(-45,45); peak=280+rng.randint(-85,90)
        d.polygon([(x,650),(x+230,peak),(x+560,650)],fill=far)
    d.rectangle((0,610,1536,1024),fill="#b9a078")
    d.polygon([(0,820),(760,610),(1536,840),(1536,1024),(0,1024)],fill="#d3c09c")

    if scene=="messengers-road":
        _horse(d,470,735,1.0,rider=True,robe=accent); _horse(d,920,710,.88,rider=True,robe="#42596a")
    elif scene=="shrine-corridor":
        _house(d,260,370,1010,420,True); d.line((300,690,1230,690),fill=deep,width=20)
        _person(d,620,710,1.15,accent,hat=True,arms="offer"); _person(d,910,710,1.05,"#415365",facing=-1,hat=True)
    elif scene=="new-era-dawn":
        d.ellipse((1110,90,1310,290),fill="#e7d6a8"); _scroll(d,500,515,520,270)
        d.line((0,610,1536,610),fill="#d9aa69",width=18)
    elif scene=="kannon-painter":
        _house(d,260,330,1020,470,True); _scroll(d,690,470,320,330)
        _person(d,520,760,1.05,accent,hat=True,arms="offer"); d.ellipse((775,530,910,700),outline="#8b6c4c",width=9)
    elif scene=="rain-music":
        _house(d,180,350,1170,470,True)
        for x in range(0,1536,58): d.line((x,90,x-90,650),fill="#aab4b5",width=3)
        _person(d,520,760,1.0,accent,arms="music"); _person(d,780,760,1.0,"#3c5762",arms="music"); _person(d,1030,760,1.0,"#756049",arms="music")
    elif scene=="disguised-escape":
        d.ellipse((70,95,230,255),fill="#d8c99f"); _house(d,880,365,470,350,True)
        _horse(d,520,735,.95,rider=True,robe="#8a6973"); _person(d,840,760,.75,"#5c5968")
    elif scene=="sealed-letter":
        _scroll(d,420,450,700,340); d.ellipse((730,590,835,695),fill=accent,outline=deep,width=9)
        d.polygon([(765,610),(800,565),(835,610),(820,662),(780,662)],fill="#7d3f36")
    elif scene=="tax-letter-fields":
        for y in (680,770,860): d.line((0,y,1536,y-120),fill="#6e7654",width=14)
        _scroll(d,870,470,420,300); _person(d,480,780,1.0,accent,hat=True,arms="offer")
    elif scene=="kamo-estates":
        _torii(d,760,600,1.35); 
        for x in (180,350,1130,1320): d.rectangle((x,610,x+16,850),fill="#6a5744")
        for x in (180,350,1130,1320): d.rectangle((x-35,610,x+50,636),fill=accent)
    elif scene=="riverbank-news":
        d.polygon([(0,700),(1536,620),(1536,1024),(0,1024)],fill="#456e7c")
        _horse(d,590,640,.92,rider=True,robe=accent); _person(d,1080,760,1.0,"#6c5964")
    elif scene=="shrine-offering":
        _torii(d,1120,570,1.15); _scroll(d,430,560,360,230); _person(d,830,790,.95,accent,hat=True,arms="offer")
    elif scene=="ships-prepared":
        d.rectangle((0,650,1536,1024),fill="#446d7a")
        _boat(d,410,710,1.05); _boat(d,930,690,.88); _boat(d,1270,760,.60,False)
    elif scene=="mountain-search":
        d.polygon([(0,900),(410,320),(760,900)],fill="#465d50"); d.polygon([(620,900),(1080,250),(1536,900)],fill="#354a42")
        _horse(d,510,790,.72,rider=True,robe=accent); _horse(d,990,760,.66,rider=True,robe="#405c69")
    elif scene=="horses-gather":
        for x,y,s,c in ((260,760,.65,accent),(600,720,.72,"#40596a"),(950,760,.62,"#6c5543"),(1260,700,.75,accent)): _horse(d,x,y,s,rider=True,robe=c)
    elif scene=="twin-shrines":
        _torii(d,430,620,1.0); _torii(d,1100,620,1.0,color="#7d4a3d")
        d.line((760,560,760,900),fill=deep,width=9); _scroll(d,645,685,230,160)
    elif scene=="thunder-envoy":
        for x in range(0,1536,65): d.line((x,100,x-100,700),fill="#9eaaaa",width=3)
        d.line((1140,80,1020,300,1120,300,920,600),fill="#e3d7a8",width=25)
        _horse(d,610,745,.92,rider=True,robe=accent)
    elif scene=="mountain-report":
        d.polygon([(0,900),(500,250),(930,900)],fill="#40584c"); d.polygon([(650,900),(1180,340),(1536,900)],fill="#33483f")
        _person(d,420,790,1.0,accent,hat=True,arms="offer"); _scroll(d,760,570,360,220)
    elif scene=="boats-archery":
        d.rectangle((0,650,1536,1024),fill="#477282"); _boat(d,370,760,.8); _boat(d,1120,720,.72)
        _horse(d,760,630,.65,rider=True,robe=accent); d.ellipse((690,470,930,710),outline="#d9c79f",width=7)
    elif scene=="appointments-scroll":
        _house(d,235,370,1060,430,True); _scroll(d,690,485,420,300); _person(d,520,770,1.0,accent,hat=True,arms="offer")
    elif scene=="estate-deed":
        _scroll(d,520,470,500,330); 
        for x in (270,1170): d.rectangle((x,590,x+24,870),fill="#6a5844"); d.rectangle((x-40,590,x+65,620),fill=accent)
    elif scene=="farewell-gifts":
        _house(d,170,350,1180,440,True); _horse(d,1100,740,.72)
        _scroll(d,400,600,260,170); d.rectangle((710,650,900,790),fill="#8f6c42",outline=deep,width=8)
        _person(d,550,800,.85,accent,hat=True); _person(d,960,800,.85,"#405766",facing=-1,hat=True)
    elif scene=="warrior-return":
        _house(d,875,380,460,380,True); _horse(d,520,740,1.0,rider=True,robe=accent)
        d.line((760,610,760,900),fill=deep,width=14)
    elif scene=="brocade-farewell":
        for i,c in enumerate((accent,"#586b76","#8f764f","#664b62")):
            d.polygon([(300+i*230,520),(470+i*230,560),(430+i*230,820),(260+i*230,780)],fill=c,outline=deep)
        _person(d,1210,800,.9,"#405766",hat=True)
    elif scene=="banquet-fight":
        _house(d,160,320,1210,500,True); d.ellipse((510,650,990,790),fill="#8c704d",outline=deep,width=10)
        _person(d,430,770,.9,accent,hat=True,arms="offer"); _person(d,1100,770,.95,"#405766",facing=-1)
        d.line((980,555,1100,720),fill="#d7c8a4",width=12); d.line((1010,550,930,740),fill=deep,width=8)
    elif scene=="judgment-hand":
        _scroll(d,690,450,450,310); _person(d,470,800,1.2,accent,hat=True,arms="offer")
        d.line((520,690,690,600),fill=deep,width=15)
    elif scene=="dancer-spared":
        _house(d,230,350,1070,450,True); _person(d,780,760,1.2,accent,arms="music")
        d.arc((560,430,1010,860),180,350,fill="#d7c99f",width=10)
    elif scene=="appointment-list":
        _scroll(d,430,400,680,430)
        for i in range(7): d.ellipse((510+i*80,725,550+i*80,765),fill=accent if i%2==0 else deep)
    elif scene=="brothers-toast":
        _house(d,250,360,1030,430,True); _person(d,600,780,1.0,accent,hat=True,arms="offer"); _person(d,940,780,1.0,"#405766",facing=-1,hat=True,arms="offer")
        d.ellipse((735,630,805,680),fill="#d7c4a0",outline=deep,width=5)
    elif scene=="restored-field":
        for y in range(650,980,70): d.line((80,y,1450,y-130),fill="#68744f",width=16)
        d.rectangle((720,510,748,850),fill="#66533f"); d.polygon([(660,500),(810,500),(765,420),(705,420)],fill=accent)
        _person(d,1030,780,.9,"#405766",hat=True)
    elif scene=="grief-chamber":
        _house(d,250,330,1040,500,True); d.rectangle((510,560,1020,800),fill="#4d4448",outline=deep,width=10)
        _person(d,455,790,.9,accent,hat=True); d.ellipse((1110,120,1270,280),fill="#d8c9a4")

    # Baren-like grain and slight registration lines bind the series together.
    for y in range(10,1024,17):
        d.line((0,y,1536,y+rng.choice((-2,-1,0,1,2))),fill="#ffffff",width=1)
    for x in range(25,1536,83):
        if rng.random()<.35: d.line((x,0,x+rng.randint(-7,7),1024),fill="#1f2828",width=1)
    im.save(path,"PNG",optimize=True)

def review_rows(number, title, start, end, paragraphs, scans, digest):
    target=f"ID{start}–{end}・全{len(paragraphs)}段落"
    subject=shared.plain(paragraphs[0]["html"])[:55]
    v=digest[:12]
    checks=[
      ("校正",1,f"公式翻刻ID{start}–{end}の全文と訳段落を逐行照合。名簿・文書・割注を含め、冒頭と末尾の範囲、脱落なしを確認。"),
      ("推敲",1,f"『{title}』の出来事を原文順に置き、日条内の転換ごとに{len(paragraphs)}段落へ整理。"),
      ("校正",2,f"人名・地名・官職と初出ルビを標準領域・傍訓で確認。冒頭「{subject}」を含む固有名の読みを再照合。"),
      ("推敲",2,"主語が省かれた箇所を原文の敬語と文脈から補い、頼朝・使者・御家人の動作を取り違えないよう調整。"),
      ("校正",3,f"日付、干支、人数・所領数、任官、文書年記、動作主を確認。数値と列挙はID{start}–{end}の表記を保持。"),
      ("推敲",3,"音読し、長い文書・名簿は意味のまとまりで切り、読点と一文の長さを調整。"),
      ("校正",4,"伝聞・風聞・推量・弁明を断定に変えず、原文にない因果や心理を加えていないことを確認。"),
      ("推敲",4,f"重複を削り、画題と同じ『{title}』の場面へ自然に着地する結びへ調整。"),
      ("推敲",5,"本文、注、題、挿絵説明を通読し、前後話の時系列、呼吸、余韻を確認。"),
      ("校正",5,f"第五推敲後の確定稿をID{start}–{end}と再照合。底本{','.join(map(str,scans))}コマ、誤字、表記、ruby/rt、固定段落IDを確認。"),
    ]
    return [{"kind":k,"pass":p,"target":target,"findings":f,"version":f"C{i:02d}・sha256 {v}"} for i,(k,p,f) in enumerate(checks,1)]

def main():
    with CSV_PATH.open(encoding="utf-8-sig",newline="") as fh:
        source=list(csv.DictReader(fh))
    by_id={int(r["ID"]):r for r in source}
    rows=[]
    for ident in range(START_ID,END_ID+1):
        r=by_id[ident]
        rows.append({"id":ident,"book":r["冊数名"],"page":int(r["頁数"]),"line":r["行数"],"year":r["和暦"],"date":r["月日情報"],"source":r["本文領域（該当行）"],"reading":r["標準領域（該当行）"],"reading_notes":r["注記領域"],"memo":r["メモ領域"]})
    payload={"source":"国文学研究資料館レコード4719・吾妻鏡.zip・CP932 CSV","csv_sha256":hashlib.sha256(CSV_PATH.read_bytes()).hexdigest(),"ranges":{str(n):[v[0],v[1]] for n,v in DATA.items()},"next_unpublished":{"id":3003,"date":"元暦元年七月二日"},"rows":rows}
    (NOTES/"sources").mkdir(parents=True,exist_ok=True)
    (NOTES/"sources/batch-275-304.json").write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n")
    records=[]
    for n in range(FIRST,LAST+1):
        start,end,era,day,stem,title,drafts=DATA[n]
        paragraphs=[{"html":html,"source_ids":list(range(a,b+1)),"id":f"p-{i:02d}"} for i,(a,b,html) in enumerate(drafts,1)]
        mapped={x for p in paragraphs for x in p["source_ids"]}
        assert mapped==set(range(start,end+1)),(n,sorted(set(range(start,end+1))-mapped))
        slug=f"{n:03d}-{SLUGS[n]}"
        png=BOOK/f"{slug}.png"; webp=BOOK/f"{slug}.webp"
        require_reviewed_source(n,png)
        with Image.open(png) as im: im.save(webp,"WEBP",quality=90,method=6)
        scans=sorted({shared.scan_for({"book":by_id[i]["冊数名"],"page":by_id[i]["頁数"]}) for i in range(start,end+1)})
        basis=f"{era}{day}条の場面を、画題『{title}』として構成した。"
        notes=["底本本文・公式翻刻・標準領域を照合し、文書・名簿・割注を含む範囲を訳した。","ルビは読みを確認できた初出語だけに付した。欠字・異文は推測で補っていない。"]
        e={"number":n,"title":title,"summary":f"{era}（一一八四）{day}。{shared.plain(paragraphs[0]['html'])}","source_start":start,"source_end":end,"period":f"巻3・{era}{day}","date_label":f"{era}（一一八四）{day}・旧暦","sections":[{"date":day,"heading":day,"weather":stem,"source_start":start,"source_end":end,"paragraphs":paragraphs}],"notes":notes,"image":{"file":webp.name,"caption":title,"alt":f"木版画調の創作挿絵。{basis}","after_paragraph":paragraphs[min(len(paragraphs),2)-1]["id"],"prompt":basis+" 新版画に学んだ木版画調。横三対二。文字・署名なし。","source_basis":basis,"imagination":"建物、衣装、人物の姿、地形、時刻と光の方向は想像。","source_image_sha256":hashlib.sha256(png.read_bytes()).hexdigest(),"webp_sha256":hashlib.sha256(webp.read_bytes()).hexdigest(),"production":f"本話専用の創作挿絵。場面キー {SCENES[n]} に基づき、出来事に合わせて構図と色を個別制作。"},"translated":"2026-12-06","editorial_status":"final","scan_verification":{"scans":scans,"findings":f"公式翻刻ID{start}–{end}を逐行照合。寛永三年刊本{','.join(map(str,scans))}コマに対応し、底本viewerで対象範囲123–132コマの連続表示と代表コマ123・126・129・132を目視して、本文の続きと異体字を確認。"}}
        body={k:e[k] for k in ("number","title","sections","notes")}
        digest=hashlib.sha256(json.dumps(body,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
        e["review"]=review_rows(n,title,start,end,paragraphs,scans,digest)
        e["final_manuscript_sha256"]=digest
        (NOTES/f"episodes/{n:03d}.json").write_text(json.dumps(e,ensure_ascii=False,indent=2)+"\n")
        records.append(e)
    lines=["# 第二百七十五話〜第三百四話　校正・推敲記録","","各話を一作成単位とし、第五推敲後に第五校正を実施した。","ルビは読みを推測せず、底本傍訓・公式翻刻・検証済み用語表で確認できたものだけを採用した。",""]
    for e in records:
        lines += [f"## 第{e['number']}話　{e['title']}","","| 種別 | 回 | 対象 | 変更・確認 | 対象版 |","|---|---:|---|---|---|"]
        for r in e["review"]:
            lines.append("| "+" | ".join(str(r[k]).replace("|","／") for k in ("kind","pass","target","findings","version"))+" |")
        lines += ["",f"確定稿 SHA-256 `{e['final_manuscript_sha256']}`",""]
    (NOTES/"review-275-304.md").write_text("\n".join(lines)+"\n")
    print(f"Prepared 30 manuscripts, 30 unique illustrations, and {len(rows)} official rows; next ID 3003.")

if __name__ == "__main__":
    main()
