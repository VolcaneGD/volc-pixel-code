# VOLC Pixel Code

**English** · [日本語](https://github.com/VolcaneGD/volc-pixel-code/blob/main/README.ja.md)

![VOLC Pixel Code: a grid of characters becomes blue and red slimes](https://raw.githubusercontent.com/VolcaneGD/volc-pixel-code/main/assets/articles/cover.png)

**Let an LLM draw pixel-perfect sprites in code, then fine-tune the expression and colors in Studio.** Ask a coding assistant such as Codex for a sprite. It writes the palette and pixel positions to a PASC file. VOLC Pixel Code (VPC) renders that file on an exact pixel grid.

[Studio walkthrough on Qiita](https://qiita.com/volcane/items/63f17be93481a556c355) · [Design and pixel comparisons on Zenn](https://zenn.dev/volcane/articles/52e5ab8a69902f) (both in Japanese)

## Quick start

Windows 11 x64 and Python 3.11 or later. The included examples work without an LLM or API key.

```powershell
python -m pip install --upgrade volc-pixel-code==0.1.3
```

**Download and extract the [examples ZIP](https://github.com/VolcaneGD/volc-pixel-code/releases/download/v0.1.3/volc-pixel-code-0.1.3-skill-examples.zip).** `pip install` installs the tools only. Open PowerShell in the extracted folder that contains the `examples` directory and run the following command.

```powershell
vpc studio examples/flame.pasc
```

Use **日本語 / ENGLISH** in the Studio header to switch languages without losing your edits. Save your work, then press Ctrl+C in PowerShell to stop Studio.

### 1. Open the first draft

```powershell
vpc studio examples/dew.pasc
```

The prompt was “Create a 16×16 blue slime on a transparent background.” Open the resulting [dew.pasc](examples/dew.pasc) and check the small preview in the upper right. Can you still make out the eyes?

![The blue slime on a 16×16 grid in Studio before adding a mouth](https://raw.githubusercontent.com/VolcaneGD/volc-pixel-code/main/assets/articles/studio-draft-en.png)

### 2. Turn four pixels into a smile

Select the same dark blue as the eyes (ID 6). With **Pencil**, click (6, 9), (7, 10), (8, 10), and (9, 9). The top-left pixel is (0, 0). Choose **Save as** and enter `grin.pasc` to keep both the original and the smiling blue sprite.

![Four dark blue pixels form a smile between the eyes](https://raw.githubusercontent.com/VolcaneGD/volc-pixel-code/main/assets/articles/studio-smile-en.png)

### 3. Switch palettes

In the **Palette** panel on the right, open **Original palette** and select [ember.pasp](examples/ember.pasp). The outline, body, and highlights turn red while the eyes and smile stay in place.

![Studio with the Ember palette selected and the same smiling slime in red](https://raw.githubusercontent.com/VolcaneGD/volc-pixel-code/main/assets/articles/studio-ember-en.png)

The cover is an AI-generated illustration. The three screenshots show Studio in use. VPC also renders the Studio flame icon from its [16×16 source file](examples/flame.pasc).

The `vpc` Python command validates, edits, and renders PASC artwork. This early release targets Windows 11 x64 with Python 3.11 or later.

## Set up the CLI and the Codex skill

**From a release.** Download the wheel and the matching skill and examples ZIP from [GitHub Releases](https://github.com/VolcaneGD/volc-pixel-code/releases/tag/v0.1.3) into the same folder. Extract the ZIP. From the extracted folder, run `python -m pip install <path-to-wheel>` with the actual path to the wheel. Then run `vpc studio examples/dew.pasc`. We recommend a virtual environment to avoid conflicts with other commands named `vpc`.

**From source.** Open PowerShell at the root of the cloned repository and install VPC in a virtual environment.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\vpc.exe --version
.\.venv\Scripts\vpc.exe doctor --json
```

Open the project folder in Codex, select the [pixel-art-code skill](.agents/skills/pixel-art-code/SKILL.md), and ask it to “Create a 16×16 blue slime on a transparent background.” The sample [dew.pasc](examples/dew.pasc) is the first draft. Use matching versions of the skill and CLI. Your AI assistant needs an image viewer to inspect and review the sprites.

## Reproduce the smile and color variant with the CLI

These commands edit only the four pixels of the mouth, with coordinates measured from the top left. Paths are relative to your working directory. When repeating a command, choose a new output path or add `--force` only to the command whose output you intend to overwrite.

```powershell
.\.venv\Scripts\vpc.exe validate examples/dew.pasc --json
.\.venv\Scripts\vpc.exe edit examples/dew.pasc examples/smile.json -o out/smile.pasc --json
.\.venv\Scripts\vpc.exe diff examples/dew.pasc out/smile.pasc -o out/diff.png --json
.\.venv\Scripts\vpc.exe analyze out/smile.pasc --json
.\.venv\Scripts\vpc.exe render out/smile.pasc -o out/blue.png
.\.venv\Scripts\vpc.exe render out/smile.pasc --palette examples/ember.pasp -o out/red.png
.\.venv\Scripts\vpc.exe preview out/smile.pasc --scale 16 -o out/preview.png
```

Both sprites are 16×16 pixels. The preview is 256×256. The red sprite uses a different palette at render time. The difference mask marks edited pixels in red.

To preserve every pixel of a static RGBA8 PNG, use `vpc import`. To redraw a reference at a different resolution, follow the skill’s instructions for working from a reference image.

## Edit in Studio

```powershell
.\.venv\Scripts\vpc.exe studio examples/dew.pasc
```

Studio opens in your browser and runs locally. Select a layer and a color on the right. Drag with **Pencil** (`B`) to draw. **Eraser** (`E`) is available when the palette includes a transparent color. Use `Ctrl+Z` and `Ctrl+Y` to undo and redo strokes. Click the zoom multiplier to fit the canvas. Press `Ctrl+S` to save, or choose **Save as** to preserve the original. Studio lists compatible PASP palettes in the same folder. Saving embeds the selected colors in the artwork.

Studio automatically reloads external changes when you have no pending edits. If you have unsaved edits, choose **Reload** to discard them, **Save a copy** to keep both versions, or **Keep editing** to defer the decision. Use one tab per Studio session and keep its local URL private. Save your work and press `Ctrl+C` in the terminal to stop Studio.

## Normalize an image and separate layers

```powershell
.\.venv\Scripts\vpc.exe normalize out/preview.png --size 16 16 --colors 8 -o out/normalized.pasc --json
.\.venv\Scripts\vpc.exe decompose out/normalized.pasc -o out/layers.pasc --json
```

Normalization is a lossy operation for static RGBA8 PNGs. It supports up to 256 colors. If grid detection confidence is below 0.75, VPC warns you and samples the source pixels directly. Use `--grid 16` to specify a source cell width of 16 pixels. Layer separation estimates the background, outline, and interior from the flattened image. It cannot reliably recover the original parts or hidden pixels.

## Export game assets

```powershell
.\.venv\Scripts\vpc.exe animate examples/dew.animation.json --format sheet -o out/sheet.png --json
.\.venv\Scripts\vpc.exe animate examples/dew.animation.json --format sequence -o out/frames
.\.venv\Scripts\vpc.exe animate examples/dew.animation.json --format gif -o out/dew.gif
.\.venv\Scripts\vpc.exe animate examples/dew.animation.json --format apng -o out/dew.apng
.\.venv\Scripts\vpc.exe tile examples/dew.pasc --repeat 3 -o out/tile.png --json
```

The [animation example](examples/dew.animation.json) references equally sized PASC frames using paths relative to the JSON file. The array defines playback order. An animation can contain 1–256 frames, each lasting 1–65,535 ms. Each anchor is a point within a cell, measured from its top-left corner. The JSON report records anchors and output coordinates. Sprite sheets fill rows from left to right using the specified column count. Empty cells are transparent. Set `loop` to `true` for continuous playback.

GIF uses 10 ms time steps and up to 255 colors plus transparency. Pixels with alpha below 128 become transparent. Encoders may merge consecutive identical frames. The tile report counts mismatched pixels along opposite edges.

Input files must be inside the project. Limits are 64 MiB per file, 4,096 pixels per side, and 16 million cells across all layers. Release downloads exclude third-party wheels. See [dependencies and sample credits](THIRD_PARTY.md).

## Verify a release on Windows

To build from source, use Python 3.11 x64 on a Windows 11 x64 machine with internet access. Collect the dependencies in an empty directory. Studio ships with compiled JavaScript. After editing the TypeScript source, run `tsc -p studio` with TypeScript 6.

```powershell
python -m pip wheel --only-binary :all: --wheel-dir build/offline-cp311 .
python tools/build_release.py build/offline-cp311
```

The `dist` directory contains the CLI wheel and a matching ZIP with the skill and examples. Extract the ZIP and compare the wheel name and the SHA-256 hash from `Get-FileHash` with `manifest.json`. After installation, check that `vpc --version` matches the release and that `vpc doctor --json` reports `status: ok` and `rgba8_roundtrip: true`.

For an offline test, prepare a second machine with the same Python version. Copy the extracted ZIP contents and the `build/offline-cp311` directory, preserving their relative paths. Disconnect the network and run this command from the extracted folder.

```powershell
python -X utf8 tools/check_offline.py build/offline-cp311
```

The check installs only local wheels in a temporary environment. It tests diagnostics, editing, palette variants, a PNG round trip, and preview scaling. Expect `changed` to be 4 and `roundtrip_diff` to be 0. The Python network guard supplements the operating system’s network isolation. Dependency wheels are for testing only and are excluded from the public ZIP.

[PASC schema](vpc/schemas/pasc.schema.json) · [PASP schema](vpc/schemas/pasp.schema.json) · [Changelog](CHANGELOG.md) · [Apache License 2.0](LICENSE)
