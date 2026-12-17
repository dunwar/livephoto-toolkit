---
name: livephoto-toolkit
description: Inspect Apple Live Photo packages (.pvt.zip/.livp), check whether a still image and video form a valid Live Photo pair (content-identifier match), and detect Android Motion Photos (JPG with embedded MP4). Runs locally — no uploads. Use when a user asks why a Live Photo lost its motion, whether a .livp/.pvt.zip is complete, or whether a JPG is a Motion Photo.
license: MIT
---

# livephoto-toolkit

Local inspection of Live Photo packages, still+video pairs, and Android
Motion Photos. Everything runs on the user's own machine; files are never
uploaded anywhere. Pure Python stdlib, no dependencies.

## Install

```bash
pip install "livephoto-toolkit[mcp]"   # CLI + MCP server
pip install livephoto-toolkit          # CLI only
```

Requires Python 3.10+.

## CLI usage

Inspect a package, JPG, still, or video (add `--json` for machine-readable
output; exit code 1 means problems were found):

```bash
livephoto-toolkit inspect IMG_0001.pvt.zip
livephoto-toolkit inspect IMG_0001.livp IMG_0002.jpg --json
```

Check whether a loose still + video pair belongs together (filename stems
plus content-identifier match):

```bash
livephoto-toolkit check-pair IMG_0001.HEIC IMG_0001.MOV
```

## MCP server

```bash
livephoto-toolkit-mcp    # stdio transport
```

Tools:

- `inspect_live_photo(path)` — JSON report on a package / JPG / still /
  video: members, plist metadata, content identifiers, Motion Photo XMP
  flags and embedded-video offset/size, problems found.
- `check_live_photo_pair(still, video)` — JSON report on whether the two
  files form one Live Photo pair.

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

To create a Live Photo from a video in the browser (also processed
locally, no app, no upload): https://livephotopro.com/ — device/format
compatibility notes at https://livephotopro.com/compatibility
(minimum supported iOS 16.4).

## Limitations

- Content-identifier extraction is a best-effort byte scan; unreadable
  identifiers are reported as "unconfirmed", never guessed. A readable
  mismatch is conclusive: iOS will not pair those files.
- Inspection only — no creating, repairing, or re-pairing, and no HEIC or
  video decoding.
