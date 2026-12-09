# データの単位と確認状況

## 記事

`id` は恒久的な考察ID、`slug` は公開URL、`title` は読者向けの問い、`period` は原暦を伴う年代表示、`category` は題材。`summary`、`question`、`conclusion`、`sections`、`claims`、`unresolved`、`related_episodes`、`sources` を持つ。

本文段落は `text` と `source_ids` の組とする。各節の `id` は公開後に変更しない。史料引用は `quotes` 内に本文・史料ID・位置を記す。

## 出典箇所

`source_id`、`work`、`title`、`edition`、`locator`、`source_date`、`url`、`access_level`、`verification_note`、`short_quote`、`independence_note` を持つ。`locator` は版の巻頁・条日付・データベースの文書IDなど、同じ箇所に戻れる位置表示。未確認の版頁を生成しない。

同じ史料を異なる媒体で読んだときは、媒体を確認経路として記す。史料の独立性は、作品名だけでなく論点と情報経路から評価する。

## 確認段階

| 値 | 意味 |
|---|---|
| manuscript_image | 写本画像の該当箇所を実見 |
| edition_image | 刊本・再録版面の該当箇所を実見 |
| transcription | 公開された翻刻本文の該当箇所を確認 |
| compilation_quote | 年表稿などの編纂物に掲載された原文抜粋を確認 |
| research_quote | 研究論文などに引用された該当本文を確認 |
| research_text | 研究論文そのものの該当本文を確認 |
| ocr_only | OCRの候補を発見。原文の確定には未使用 |
| metadata_only | 書誌・所在または公開基盤の説明を確認。事件本文の根拠には未使用 |

`access_level` は閲覧した媒体を示す。正しさの点数や、史料そのものの信頼度ではない。刊本の版面を確認しても、編纂時に使われた原本の確認にはならない。

## 論点

`claim_id`、`question`、`finding`、`source_ids`、`relation`、`independence`、`judgement`、`limitation` を記す。同一事件でも動機・日時・人数・行動の評価を分ける。

## 全訳との接続

既存の話番号は史料の識別子に使わない。`related_episodes` は閲覧確認した相対パス・表示名・該当条日付を持つ配列。一つの話が複数条を含む場合も、一つの条が複数話に分かれる場合も対応できる。

## 進捗

記事の本数、論点数、重複を除いた出典箇所数、確認段階ごとの件数を分けて集計する。候補抽出やOCR取得だけの件数を、本文照合の完了件数へ加算しない。
