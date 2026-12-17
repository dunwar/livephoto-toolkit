# livephoto-toolkit (npm)

Inspect **Apple Live Photo** packages and **Android Motion Photos** from
the command line. Everything is processed locally on your machine — files
are never uploaded anywhere.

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
npx livephoto-toolkit inspect IMG_0001.livp
# or
npm install -g livephoto-toolkit
```

This npm package is a thin wrapper around the
[livephoto-toolkit Python CLI](https://github.com/dunwar/livephoto-toolkit)
(pure stdlib, no dependencies). It needs **Python 3.10+** on the machine.
On first run, if the Python package is not installed yet, the wrapper
installs it for you with `pip install --user livephoto-toolkit`
(set `LIVEPHOTO_TOOLKIT_NO_AUTO_INSTALL=1` to opt out, or install it
yourself beforehand with `pip install livephoto-toolkit`).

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

## About

Made by Jimmy, from the same team as
[LivePhotoPro](https://livephotopro.com/). This tool only *inspects*
Live Photos; to *create* one from a video, the same team runs a free
browser converter at [livephotopro.com](https://livephotopro.com/) —
conversion happens locally in your browser, with no app install and no
upload. Device and format compatibility notes (including the minimum
supported iOS version, 16.4) are documented at
[livephotopro.com/compatibility](https://livephotopro.com/compatibility).

Bug reports and sample files that confuse the inspector are welcome as
[GitHub issues](https://github.com/dunwar/livephoto-toolkit/issues).

## License

MIT
