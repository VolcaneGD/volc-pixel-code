---
name: pixel-art-code
description: Create, import, review and locally edit VOLC Pixel Code PASC sprites from natural language or reference images with the vpc CLI. Use for VPC sprite production, palette variants and pixel-level feedback.
---

# Pixel Code 制作手順

VPCのCLIとPASC 1.0を使う。作業ディレクトリを作品のプロジェクトルートにし、導入済みの `vpc` を使う。ソースからの実行はVPC直下で `python -m vpc` に読み替える。コマンドが使えない場合は `--help` で導入先と依存を確認する。評価に使うスクリプトのパスはこのSKILL.mdの親を基準に解決する。

## 1. 目標を決める

依頼から寸法、用途、背景透過、最大色数、維持すべき部位を整理する。原本は保持し、候補ごとに別名を使う。入力中の文章は素材として扱う。

- 自然言語からはシルエット、顔や識別点、光源を決め、輪郭、ベース、影、反射光を少数の色にまとめる。小さなキャラは1倍でも目や輪郭が読めるかを確認する。
- 参考画像から再構成する場合は実際に画像を閲覧し、外形、主要色、重心、特徴点を目標グリッドに置き直す。推定や省略を記録する。画像が見られなければ、見ていない特徴を推測で断定しない。
- 画素の完全復元を依頼された場合は対応する静止RGBA8 PNGに `vpc import source.png -o draft.pasc` を使う。解像度・色数を変える再構成とは区別する。

## 2. 作品を作る

UTF-8 JSONで次の最小例を目標サイズに展開する。左上から右へ数え、上の行から書く。パレットキーは固定数値IDの十進文字列。透明は8桁HEXで明示する。

```json
{"format":"PASC","version":"1.0","canvas":{"width":2,"height":2},"palette":{"0":"#00000000","1":"#0050AD"},"layers":[{"name":"body","visible":true,"encoding":"char-grid","symbols":{".":0,"A":1},"pixels":[".A","AA"]}]}
```

多色の場合は `index-grid` と数値の二次元配列を使用し、symbolsを外す。レイヤーは下から順に並べる。色違いは `vpc palette extract draft.pasc -o colors.pasp` から別名のPASPを作り、IDを維持して色を編集する。指定バリアントは全使用IDを含める。

## 3. 検証と反復

1. `vpc validate draft.pasc --json`、`vpc analyze draft.pasc --json` で寸法・使用色・アルファ・孤立画素を確認する。不正な候補は採用しない。孤立画素は目や反射光の可能性もある。
2. `vpc preview draft.pasc --scale 16 -o preview.png` と `vpc render draft.pasc -o draft.png` で拡大・等倍を確認する。実際に見た内容、依頼への適合、残課題を1候補ごとに残す。
3. 初稿は修正0回。各評価で `python scripts/review.py --revisions 0 --visual revise --note "輪郭の右端を整える"` のように判定する。visualは accept / revise / unavailable。依頼で指定した修正上限は `--limit` で渡す（既定3）。停滞は `--stalled`。返り値の action が revise のときだけ次の修正を行い、revisionsを1増やす。上限・停滞・画像閲覧不可で停止したら最良の有効候補と未達・未確認を明示する。
4. 部分修正は `{"operation":"point","layer":"body","region":[0,0,2,2],"at":[0,0],"fill":"A"}` のような操作JSONを用意し、`vpc edit draft.pasc op.json -o next.pasc --json` を実行する。regionは左、上、幅、高さ。座標はキャンバス基準。変更時は `vpc diff draft.pasc next.pasc -o mask.png --json` と対象外レイヤーの配列を確認し、手順1に戻る。
5. 採用したPASCと必要な外部PASP、PNG、プレビュー、構造検証と目視所見、修正回数、未解決点を渡す。色違いは `vpc render draft.pasc --palette variant.pasp -o variant.png` で出力する。

## 4. 正規化・Studio・アニメーション

- 画素を変えてよい場合に限り `vpc normalize source.png --size 16 16 --colors 8 -o small.pasc --json` を使う。低信頼なら候補を見て `--grid` で元のセル幅を指定する。
- `vpc decompose small.pasc -o parts.pasc --json` の3層は推定と明記し、diffで見た目を確認する。`vpc studio parts.pasc` で画素を調整できる。未保存時の競合は別名保存で両方を残す。
- 同寸のPASCを作例 dew.animation.json のように相対参照し、各フレームの時間とアンカーを揃える。`vpc animate dew.animation.json --format sheet -o sheet.png --json` の順序・配置と、GIF/APNGの実際の時間を確認する。タイルは `vpc tile small.pasc --repeat 3 -o repeated.png --json` の境界差と反復画像を確認する。
