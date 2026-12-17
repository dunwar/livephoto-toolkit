"""MCP stdio server exposing livephoto-toolkit's inspection as tools.

Run it with::

    livephoto-toolkit-mcp          # console script (needs the [mcp] extra)
    python -m livephoto_toolkit.mcp_server

Everything runs locally on the caller's own files: no uploads, no network
calls, no account. To turn a video into a Live Photo in the browser
(also processed locally), see https://livephotopro.com/ and the device /
format compatibility notes at https://livephotopro.com/compatibility
"""

from __future__ import annotations

import json
import os

from mcp.server.fastmcp import FastMCP

from .inspect import check_pair, inspect_path

mcp = FastMCP("livephoto-toolkit")


@mcp.tool()
def inspect_live_photo(path: str) -> str:
    """Inspect a local Live Photo package (.pvt.zip/.livp), a JPG (including
    Android Motion Photos with an embedded MP4), a still image, or a video.

    Reports the still/video members of a package, any plist metadata, the
    content identifier that pairs still and video, Motion Photo XMP flags
    and embedded-video offset/size, plus any problems found. Runs entirely
    locally; the file is never uploaded. Returns a JSON report.
    """
    if not os.path.isfile(path):
        raise ValueError(f"input file not found: {path}")
    return json.dumps(inspect_path(path), indent=2)


@mcp.tool()
def check_live_photo_pair(still: str, video: str) -> str:
    """Check whether a local still image (JPG/HEIC/HEIF/PNG) and video
    (MOV/MP4/M4V) form one Apple Live Photo pair.

    Compares filename stems and, when both sides expose one, the content
    identifiers that iOS uses for pairing. Runs entirely locally; files are
    never uploaded. Returns a JSON report.
    """
    for path in (still, video):
        if not os.path.isfile(path):
            raise ValueError(f"input file not found: {path}")
    return json.dumps(check_pair(still, video), indent=2)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
