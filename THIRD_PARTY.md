# Dependencies and examples

**English** · [日本語](#依存パッケージと作例)

The VPC team created the core software, sprite creation skill, Studio, and examples and distributes them under the Apache License 2.0. The reference image is a rendering of the included slime. Studio bundles no external images, fonts, or JavaScript libraries.

Runtime dependencies installed by pip retain their own licenses. The following table lists the licenses declared by the wheels tested on Windows x64.

| Package | Tested version | Declared license |
| --- | --- | --- |
| Pillow | 13.0.0 | MIT-CMU |
| jsonschema | 4.26.0 | MIT |
| attrs | 26.1.0 | MIT |
| jsonschema-specifications | 2025.9.1 | MIT |
| referencing | 0.37.0 | MIT |
| rpds-py | 2026.9.1 | MIT |
| typing_extensions | 4.16.0 | PSF-2.0 |

Neither the VPC wheel nor the skill and examples ZIP includes Python or these dependencies. Before redistributing any dependency wheel used for testing, check its LICENSE and COPYING files and the terms for any libraries it contains.

# 依存パッケージと作例

[English](#dependencies-and-examples) · **日本語**

VPC本体、制作Skill、Studio、作例はこのプロジェクトで作成しました。Apache License 2.0で提供します。作例の参考画像には同梱のスライムを描画したものを使用しています。Studioに外部の画像、フォントやJavaScriptライブラリを同梱していません。

実行時にpipが取得するパッケージはそれぞれのライセンスに従います。Windows x64で検証したwheelのライセンス表記は次のとおりです。

| パッケージ | 検証版 | 宣言 |
| --- | --- | --- |
| Pillow | 13.0.0 | MIT-CMU |
| jsonschema | 4.26.0 | MIT |
| attrs | 26.1.0 | MIT |
| jsonschema-specifications | 2025.9.1 | MIT |
| referencing | 0.37.0 | MIT |
| rpds-py | 2026.9.1 | MIT |
| typing_extensions | 4.16.0 | PSF-2.0 |

VPCのwheelと制作Skill・作例ZIPにこれらのライブラリやPython本体は含まれません。検証用の依存wheelを再配布する場合は、各wheelのLICENSE・COPYINGと内包するライブラリの条件を確認してください。
