# 変更履歴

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
