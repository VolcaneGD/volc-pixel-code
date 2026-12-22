# Changelog

**English** · [日本語](#変更履歴)

## 0.1.3

- Switch between **日本語 / ENGLISH** in the Studio header without losing edits, the selected palette, or undo history. Studio starts in Japanese if the browser prefers Japanese and in English otherwise. Reloading the same tab preserves your choice.
- The README explains where to extract the examples ZIP and run the first demo in both languages, with a direct download link.

## 0.1.2

- Unified the project identifier across GitHub, PyPI, and the official website as `volc-pixel-code`.

## 0.1.1

- Studio and its browser tab use a flame icon rendered by VPC. Edit the source in `examples/flame.pasc`.

## 0.1.0

- Added Studio for Windows with zoom, pixel editing, palette switching, Save as, and protection against conflicting external changes.
- Added automatic and manual grid selection, color reduction, and estimated separation of backgrounds, outlines, and interiors.
- Added VPC-Animation 1.0 export to frame sequences, sprite sheets, GIF, and APNG, along with tile repeat checks.
- Added PASC and PASP 1.0 validation, still image rendering, basic layer compositing, and palette replacement.
- Added pixel-preserving conversion of static RGBA8 PNGs, nearest-neighbor scaling, local edits, image analysis, and visual diffs.
- Included the sprite creation skill and examples, CLI version reporting, local diagnostics, and offline verification instructions.
- Released the project's own code and bundled skill under the Apache License 2.0.

This initial release targets Windows 11 x64. We verified installation and still image rendering without network access or an API key on Windows 11 Enterprise Evaluation (build 26300, Python 3.11.9).

# 変更履歴

[English](#changelog) · **日本語**

## 0.1.3

- Studioのヘッダーに「日本語 / ENGLISH」を追加。ブラウザーの優先言語が日本語なら日本語、それ以外なら英語で起動します。同じタブで再読み込みしても選択を保持します。切替時も編集内容、パレット、取り消し履歴は維持されます。
- READMEの最初のデモの直前に、作例ZIPの展開場所と実行手順を日英で記載しました。

## 0.1.2

- GitHub、PyPI、公式ページの識別子を volc-pixel-code で統一。

## 0.1.1

- Studioとタブの炎をVPCで描画。編集できる原画を `examples/flame.pasc` に同梱しました。

## 0.1.0

- Windows向けStudioで拡大、画素編集、パレット切替、別名保存、外部変更との競合保護に対応。
- グリッド推定・手動指定、減色、背景・輪郭・内部の推定分解を追加。
- VPC-Animation 1.0による連番、シート、GIF、APNGとタイル反復検査を追加。

- PASC・PASP 1.0の検証、静止画の描画、基本レイヤー合成、パレット差し替えに対応。
- RGBA8静止PNGの画素を保持する変換、最近傍拡大、局所編集、解析と差分表示を追加。
- 制作Skillと作例、CLIの版表示、ローカル診断とオフライン検証手順を追加。
- 自作コードと同梱SkillにApache License 2.0を適用。

Windows 11 x64を先行対象とする初期版です。静止画コアはWindows 11 Enterprise Evaluation（ビルド26300、Python 3.11.9）でネットワーク・APIキーなしの導入と描画を確認しました。
