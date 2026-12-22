# VOLC Pixel Code

![VOLC Pixel Code — 文字の並びから青と赤のスライムを描くイメージ](https://raw.githubusercontent.com/VolcaneGD/volc-pixel-code/main/assets/articles/cover.png)

**LLMがコードでピクセルパーフェクトなドット絵を描き、人がStudioで表情や配色を仕上げる**ためのフレームワークです。Codexなどに依頼すると、LLMが色と画素の配置を作品ファイル（PASC）に書き、VPCが指定した格子どおりに描画します。

[Qiitaで制作手順を読む](https://qiita.com/volcane/items/63f17be93481a556c355) · [Zennで設計と画素比較を読む](https://zenn.dev/volcane/articles/52e5ab8a69902f)

## Studioで試す / Quick start

Windows 11 x64・Python 3.11以上。生成済みの作例はLLMやAPIキーなしで試せます。

Windows 11 x64 and Python 3.11 or later. The included examples work without an LLM or API key.

```powershell
python -m pip install --upgrade volc-pixel-code==0.1.3
```

**作例ZIPを展開し、そのフォルダーで実行してください。** `pip install` だけでは作例は入りません。[作例ZIPをダウンロード](https://github.com/VolcaneGD/volc-pixel-code/releases/download/v0.1.3/volc-pixel-code-0.1.3-skill-examples.zip) し、展開先の `examples` フォルダーが見える場所でPowerShellを開きます。

**Download and extract the [examples ZIP](https://github.com/VolcaneGD/volc-pixel-code/releases/download/v0.1.3/volc-pixel-code-0.1.3-skill-examples.zip).** The examples are not installed by pip. Run this command from the extracted folder containing `examples`:

```powershell
vpc studio examples/flame.pasc
```

Studioのヘッダーで **日本語 / ENGLISH** を切り替えられます。作業を保存し、PowerShellで Ctrl+C を押して終了します。

Use **日本語 / ENGLISH** in the Studio header to switch languages without losing your edits. Save your work, then press Ctrl+C in PowerShell to stop Studio.

### 1. LLMが作った初稿を開く

```powershell
vpc studio examples/dew.pasc
```

「透明背景の16×16の青いスライム」という依頼から作った [dew.pasc](examples/dew.pasc) です。右上のプレビューで小さく表示したときの表情を確認できます。

![Studioで開いた口のない青いスライムと16×16のグリッド](https://raw.githubusercontent.com/VolcaneGD/volc-pixel-code/main/assets/articles/studio-draft.png)

### 2. 口元の4画素だけを直す

目と同じ濃紺（ID 6）を選び、鉛筆で口を描きます。左上を (0, 0) として (6, 9)、(7, 10)、(8, 10)、(9, 9) をクリックすると笑顔になります。「別名保存」で青い笑顔を残しておきます。

![濃紺の4画素で笑顔を描き足した青いスライム](https://raw.githubusercontent.com/VolcaneGD/volc-pixel-code/main/assets/articles/studio-smile.png)

### 3. パレットを切り替える

右側の「作品の配色」から [ember.pasp](examples/ember.pasp) を選びます。目や口の位置を保ったまま、輪郭からハイライトまで赤系の配色に切り替わります。

![Studioでember.paspを選択し、同じ笑顔のまま赤くなったスライム](https://raw.githubusercontent.com/VolcaneGD/volc-pixel-code/main/assets/articles/studio-ember.png)

冒頭は生成AIによる記事用イラストです。上の3枚はStudioの実画面です。Studioの炎のアイコンも、VPCで [16×16の原画](examples/flame.pasc) から描画しました。

PASCで保存したピクセルアートを、Pythonの `vpc` コマンドで検証・編集・描画します。開発版はWindows 11 x64、Python 3.11以上を対象とします。

## 開発環境と制作Skillの準備

[GitHub Releases](https://github.com/VolcaneGD/volc-pixel-code/releases/tag/v0.1.3) のwheelと制作Skill・作例ZIPを同じフォルダーに用意し、ZIPを展開してください。展開先で `python -m pip install <wheelのパス>` を実行すると、`vpc studio examples/dew.pasc` で編集画面が開きます。Python 3.11以上が必要です。既存の同名コマンドとの衝突を避けるために専用環境を推奨します。

PowerShellでプロジェクト直下を開き、専用の仮想環境へインストールします。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\vpc.exe --version
.\.venv\Scripts\vpc.exe doctor --json
```

Codexでこのフォルダーを開き、[pixel-art-code](.agents/skills/pixel-art-code/SKILL.md) を指定して「透明背景の16×16の青いスライムを作って」と依頼できます。作例の初稿が [dew.pasc](examples/dew.pasc) です。同じ版のSkillとCLIを使ってください。Skillの制作・評価にはホスト側の画像閲覧機能を使います。

## CLIで同じ笑顔と色違いを再現する

次の例では左上を原点とし、口元の4画素だけを編集します。作業ディレクトリからの相対パスで指定します。再実行時は新しい出力先を選ぶか、上書きしたいコマンドにだけ `--force` を付けてください。

```powershell
.\.venv\Scripts\vpc.exe validate examples/dew.pasc --json
.\.venv\Scripts\vpc.exe edit examples/dew.pasc examples/smile.json -o out/smile.pasc --json
.\.venv\Scripts\vpc.exe diff examples/dew.pasc out/smile.pasc -o out/diff.png --json
.\.venv\Scripts\vpc.exe analyze out/smile.pasc --json
.\.venv\Scripts\vpc.exe render out/smile.pasc -o out/blue.png
.\.venv\Scripts\vpc.exe render out/smile.pasc --palette examples/ember.pasp -o out/red.png
.\.venv\Scripts\vpc.exe preview out/smile.pasc --scale 16 -o out/preview.png
```

青と赤は各16×16、プレビューは256×256です。赤は描画時にパレットだけを差し替えます。差分画像では変更点が赤くなります。

既存PNGの画素を保持したいときは `vpc import` を使います。対応形式は静止RGBA8 PNGです。参考画像の特徴から別サイズに描き直す手順は制作Skillにあります。

## Studioで編集する

```powershell
.\.venv\Scripts\vpc.exe studio examples/dew.pasc
```

ローカルのブラウザーで開きます。右側でレイヤーと色を選び、鉛筆（B）でドラッグして描きます。透明色があれば消しゴム（E）を使えます。Ctrl+Z／Ctrl+Yで描線を戻す・やり直す、倍率ボタンで全体表示、Ctrl+Sで保存します。原本を残すには「別名保存」を選びます。パレットは同じフォルダーの互換PASPから切り替え、保存すると選択色を作品に埋め込みます。

外部変更は未編集なら自動で反映します。編集中は再読込で変更を破棄、別名保存でコピー、保留で編集を続けられます。1つの起動につき1つのタブを使い、接続URLを共有しないでください。終了時は保存後に端末でCtrl+Cを押します。

## 正規化とレイヤー分解

```powershell
.\.venv\Scripts\vpc.exe normalize out/preview.png --size 16 16 --colors 8 -o out/normalized.pasc --json
.\.venv\Scripts\vpc.exe decompose out/normalized.pasc -o out/layers.pasc --json
```

正規化は静止RGBA8 PNGを対象とする非可逆操作です。最大256色。推定信頼度が0.75未満なら警告し、元画素を直接サンプリングします。手動で元画像の1マスの幅を指定するには `--grid 16` のように指定します。分解は合成画像から背景・輪郭・内部を推定します。元の部位や重なって隠れた画素の復元は保証しません。

## ゲーム用の画像を出力する

```powershell
.\.venv\Scripts\vpc.exe animate examples/dew.animation.json --format sheet -o out/sheet.png --json
.\.venv\Scripts\vpc.exe animate examples/dew.animation.json --format sequence -o out/frames
.\.venv\Scripts\vpc.exe animate examples/dew.animation.json --format gif -o out/dew.gif
.\.venv\Scripts\vpc.exe animate examples/dew.animation.json --format apng -o out/dew.apng
.\.venv\Scripts\vpc.exe tile examples/dew.pasc --repeat 3 -o out/tile.png --json
```

[作例](examples/dew.animation.json)では同じ寸法のPASCをJSONからの相対パスで参照します。配列順、1〜256フレーム、各1〜65535ミリ秒。アンカーは左上を原点にしたセル内の基準点で、出力座標と共にJSONレポートに記録します。指定列数で左から右へ詰め、空きは透明です。loopがtrueなら無限再生します。GIFは10ミリ秒単位、最大255色と透明色で、アルファ128未満を透明にします。同一の連続フレームはエンコーダーで統合されることがあります。タイルのレポートは対辺の画素差を数えます。

入力はプロジェクト内のファイルのみ、1件64 MiB、一辺4096画素、全層合計1600万セルまで。配布物に外部依存のwheelは含めません。[依存と作例の出典](THIRD_PARTY.md)も参照してください。

## Windowsで配布物を検証する

ソースからビルドする場合は、接続可能なWindows 11 x64でPython 3.11 x64を使い、空の保存先に依存パッケージを集めます。StudioのJavaScriptは同梱済みです。変更時はTypeScript 6で `tsc -p studio` を実行します。

```powershell
python -m pip wheel --only-binary :all: --wheel-dir build/offline-cp311 .
python tools/build_release.py build/offline-cp311
```

`dist` にCLIのwheelと、同じ版の制作Skill・作例ZIPができます。ZIPを展開し、`manifest.json` のwheel名とSHA-256を `Get-FileHash` で照合してください。導入後は `vpc --version` と記載の版が一致し、`vpc doctor --json` が `status: ok` と `rgba8_roundtrip: true` を返すことを確認します。

オフライン検証では、同じPythonを用意した検証機にZIPの展開内容と `build/offline-cp311` を同じ相対配置でコピーします。ネットワークを切断し、展開先で次を実行します。

```powershell
python -X utf8 tools/check_offline.py build/offline-cp311
```

一時環境にローカルのwheelだけを導入し、診断、編集、色違い描画、PNG往復、拡大表示を確認します。成功時は `changed` が4、`roundtrip_diff` が0です。Pythonの通信監視はOSのネットワーク切断を補うものです。依存wheelは検証用で、公開用ZIPには含めません。

[PASCスキーマ](vpc/schemas/pasc.schema.json) · [PASPスキーマ](vpc/schemas/pasp.schema.json) · [変更履歴](CHANGELOG.md) · [Apache License 2.0](LICENSE)
