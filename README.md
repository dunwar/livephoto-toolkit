<!-- mcp-name: io.github.dunwar/livephoto-toolkit -->

# livephoto-toolkit

A small, dependency-free Python CLI that inspects **Apple Live Photo**
packages and **Android Motion Photos** on your own machine. Everything is
processed locally — files are never uploaded anywhere.

It answers the questions that come up when a Live Photo stops behaving
like one:

- Is this `.pvt.zip` / `.livp` package complete (still image + video)?
- Do the still and the video carry the **same content identifier** — the
  UUID iOS uses to pair them? A mismatch means iOS will not treat the two
  files as one Live Photo, even if the filenames match.
- Is this JPG actually an Android **Motion Photo** (XMP flags + an MP4
  embedded after the JPEG data), and where does the embedded video start?

## Install

```bash
pip install livephoto-toolkit          # CLI only (pure stdlib, no dependencies)
pip install "livephoto-toolkit[mcp]"   # CLI + MCP server
```

Requires Python 3.10+.

## Usage

Inspect a Live Photo package (`.pvt.zip` and `.livp` are both ZIP archives
holding a still image, a video, and sometimes a plist):

```bash
livephoto-toolkit inspect IMG_0001.pvt.zip
livephoto-toolkit inspect IMG_0001.livp IMG_0002.jpg --json
```

Check whether a loose still + video pair belongs together:

```bash
livephoto-toolkit check-pair IMG_0001.HEIC IMG_0001.MOV
```

Exit code is `0` when everything checks out and `1` when problems are
found, so it drops into scripts and CI checks for photo archives.

Example output:

```
IMG_0001.pvt.zip: Live Photo package
  still  IMG_0001.HEIC (2841130 bytes)
  video  IMG_0001.MOV (3912844 bytes)
  plist  metadata.plist (312 bytes)
  content identifier in IMG_0001.HEIC: 11111111-2222-3333-4444-555555555555
  content identifier in IMG_0001.MOV: 11111111-2222-3333-4444-555555555555
  pairing: content identifiers match
  => OK
```

## Desktop app (GUI)

Prefer clicking to typing? Download the desktop build for your OS from
the [latest GitHub Release](https://github.com/dunwar/livephoto-toolkit/releases/latest)
— no Python needed:

| OS | Asset | Run |
| --- | --- | --- |
| Windows | `livephoto-toolkit-desktop-windows.zip` | Unzip, run `livephoto-toolkit-desktop.exe` |
| macOS | `livephoto-toolkit-desktop-macos.zip` | Unzip, open `livephoto-toolkit-desktop.app` |
| Linux | `livephoto-toolkit-desktop-linux.zip` | Unzip, `chmod +x livephoto-toolkit-desktop`, run it |

The window has an **Inspect files** tab (Live Photo packages, stills,
videos, Motion Photos — with a JSON view) and a **Check pair** tab
(still + video pairing by content identifier), using the exact same
inspection logic as the CLI. Files are processed locally and never
uploaded.

The builds are unsigned, so Windows SmartScreen may warn ("More info" →
"Run anyway") and macOS Gatekeeper may require right-click → "Open" the
first time. Prefer to build it yourself, or run the GUI from source?

```bash
pip install .               # from a clone of this repo
livephoto-toolkit-gui       # or: python -m livephoto_toolkit.gui

pip install pyinstaller     # build the standalone app yourself
pyinstaller --onefile --windowed --name livephoto-toolkit-desktop desktop_main.py
```

> Disclosure: this tool is made by **Jimmy**, from the same team as
> [LivePhotoPro](https://livephotopro.com/). It only *inspects* Live
> Photos; to *create* one from a video, the same team runs a free
> browser converter at [livephotopro.com](https://livephotopro.com/) —
> conversion happens locally in your browser, with no app install and
> no upload. Device and format compatibility notes (including the
> minimum supported iOS version, 16.4) are documented at
> [livephotopro.com/compatibility](https://livephotopro.com/compatibility).

## GitHub Action

Validate Live Photo packages in CI — for example, fail a photo-archive
repo's workflow when a committed `.livp` is incomplete or its still and
video no longer pair:

```yaml
steps:
  - uses: actions/checkout@v4
  - uses: dunwar/livephoto-toolkit@v0.1.0
    with:
      args: inspect photos/IMG_0001.livp photos/IMG_0002.pvt.zip
```

`args` is passed to the CLI exactly as on the command line
(`inspect ...`, `check-pair STILL VIDEO`, `--json`, ...), and the step
fails when the CLI reports problems. An optional `version` input pins
the Python package version installed from PyPI (default `0.1.0`).

## npm

Prefer Node tooling? A thin npm wrapper forwards to the same CLI
(requires Python 3.10+; it pip-installs the Python package on first run
if needed):

```bash
npx livephoto-toolkit inspect IMG_0001.livp
npx livephoto-toolkit check-pair IMG_0001.HEIC IMG_0001.MOV
```

## MCP server

```bash
livephoto-toolkit-mcp    # stdio transport, needs the [mcp] extra
```

Tools:

- `inspect_live_photo(path)` — inspect a package / JPG / still / video,
  returns a JSON report.
- `check_live_photo_pair(still, video)` — check a still + video pair,
  returns a JSON report.

Example MCP client config:

```json
{
  "mcpServers": {
    "livephoto-toolkit": {
      "command": "uvx",
      "args": ["--from", "livephoto-toolkit[mcp]", "livephoto-toolkit-mcp"]
    }
  }
}
```

## No-code alternative

To *create* a Live Photo from a video (rather than inspect one), the same
team runs a free browser converter at
[LivePhotoPro](https://livephotopro.com/) — conversion happens locally in
your browser, with no app install and no upload. Device and format
compatibility notes (including the minimum supported iOS version, 16.4)
are documented at
[livephotopro.com/compatibility](https://livephotopro.com/compatibility).

## Limitations

- Content-identifier extraction is a best-effort byte scan for the pairing
  UUID near Apple's metadata markers (and in any plist inside a package).
  When no identifier can be read, the tool says pairing is *unconfirmed*
  rather than guessing; a readable mismatch, however, is conclusive.
- Inspection only: this tool does not create, repair, or re-pair Live
  Photos, and it does not decode HEIC images or video frames.
- Motion Photo detection covers the common Google/Samsung XMP flags
  (`GCamera:MotionPhoto`, `MicroVideo`) plus the embedded MP4 box.

## About

Made by Jimmy, from the same team as
[LivePhotoPro](https://livephotopro.com/). Bug reports and sample files
that confuse the inspector are welcome as GitHub issues.

## License

MIT — see [LICENSE](LICENSE).
