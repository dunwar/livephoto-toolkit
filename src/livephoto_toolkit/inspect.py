"""Inspect Live Photo packages and Motion Photos, locally, stdlib only.

What this module can check without any third-party dependency:

- Apple Live Photo packages: ``.pvt.zip`` / ``.livp`` (both are plain ZIP
  archives) — which still image (JPG/HEIC/HEIF/PNG) and which video
  (MOV/MP4/M4V) they contain, any ``.plist`` metadata inside, and the
  content identifier that is supposed to pair the still with the video.
- A loose still + video pair (``IMG_0001.HEIC`` + ``IMG_0001.MOV``):
  filename-stem match plus content-identifier match when both sides carry
  a readable identifier.
- Android Motion Photos: a JPG with an MP4 appended after the JPEG data,
  flagged in XMP (``GCamera:MotionPhoto`` / ``MicroVideo``). We report the
  embedded video's offset and size.

Content-identifier extraction is a best-effort byte scan: Apple stores the
pairing UUID in the still's MakerNotes / metadata and in the MOV's
``com.apple.quicktime.content.identifier`` metadata item. We look for a
UUID string near those markers (and in any plist). When no identifier can
be read we say so instead of guessing — a missing identifier does not by
itself prove a pair is broken, but a *mismatching* pair of identifiers
does mean iOS will not treat the two files as one Live Photo.

Everything runs on local files. Nothing is uploaded anywhere.
"""

from __future__ import annotations

import os
import plistlib
import re
import zipfile

STILL_EXTS = {".jpg", ".jpeg", ".heic", ".heif", ".png"}
VIDEO_EXTS = {".mov", ".mp4", ".m4v"}
PACKAGE_EXTS = {".livp", ".zip"}  # .pvt.zip ends in .zip

_UUID_RE = re.compile(
    rb"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}"
)

# Markers after which a pairing UUID usually appears.
_ID_MARKERS = (
    b"com.apple.quicktime.content.identifier",
    b"content.identifier",
    b"ContentIdentifier",
    b"contentIdentifier",
)

# XMP flags used by Google/Samsung Motion Photos.
_MOTION_XMP_MARKERS = (
    b"GCamera:MotionPhoto",
    b"MotionPhotoVersion",
    b"GCamera:MicroVideo",
    b"MicroVideoVersion",
    b"MotionPhotoPresentationTimestampUs",
)


def find_content_identifier(data: bytes) -> str | None:
    """Best-effort extraction of an Apple Live Photo content identifier.

    Looks for a UUID near a known metadata marker first; falls back to the
    first UUID-looking string in the data. Returns an upper-case UUID
    string, or ``None`` when nothing readable is present.
    """
    for marker in _ID_MARKERS:
        idx = data.find(marker)
        while idx != -1:
            window = data[idx : idx + 512]
            m = _UUID_RE.search(window)
            if m:
                return m.group(0).decode("ascii").upper()
            idx = data.find(marker, idx + 1)
    m = _UUID_RE.search(data)
    if m:
        return m.group(0).decode("ascii").upper()
    return None


def _plist_identifiers(data: bytes) -> list[str]:
    """Pull identifier-looking values out of a plist (XML or binary)."""
    found: list[str] = []
    try:
        obj = plistlib.loads(data)
    except Exception:
        # Not a parseable plist; fall back to a UUID scan of the raw bytes.
        ident = find_content_identifier(data)
        return [ident] if ident else []

    def walk(node: object, key_hint: str = "") -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                walk(value, str(key))
        elif isinstance(node, (list, tuple)):
            for value in node:
                walk(value, key_hint)
        elif isinstance(node, str):
            lowered = key_hint.lower()
            if any(word in lowered for word in ("identifier", "uuid", "content")):
                m = _UUID_RE.search(node.encode("utf-8", "ignore"))
                if m:
                    found.append(m.group(0).decode("ascii").upper())
                elif node.strip():
                    found.append(node.strip())

    walk(obj)
    return found


def _classify(name: str) -> str:
    ext = os.path.splitext(name)[1].lower()
    if ext in STILL_EXTS:
        return "still"
    if ext in VIDEO_EXTS:
        return "video"
    if ext == ".plist":
        return "plist"
    return "other"


def inspect_package(path: str) -> dict:
    """Inspect a .pvt.zip / .livp Live Photo package."""
    report: dict = {
        "path": path,
        "kind": "live-photo-package",
        "members": [],
        "stills": [],
        "videos": [],
        "plists": [],
        "content_identifiers": {},
        "problems": [],
        "ok": False,
    }
    if not zipfile.is_zipfile(path):
        report["problems"].append("not a ZIP archive (expected .pvt.zip or .livp)")
        return report

    with zipfile.ZipFile(path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            kind = _classify(info.filename)
            member = {"name": info.filename, "size": info.file_size, "kind": kind}
            report["members"].append(member)
            if kind == "still":
                report["stills"].append(info.filename)
            elif kind == "video":
                report["videos"].append(info.filename)
            elif kind == "plist":
                report["plists"].append(info.filename)

            # Identifier scan: read the member (packages are small) and
            # look for a pairing UUID. Plists get a structured parse.
            try:
                data = zf.read(info.filename)
            except Exception as exc:  # corrupt member etc.
                report["problems"].append(f"cannot read member {info.filename}: {exc}")
                continue
            if kind == "plist":
                idents = _plist_identifiers(data)
                if idents:
                    report["content_identifiers"][info.filename] = idents
            elif kind in ("still", "video"):
                ident = find_content_identifier(data)
                if ident:
                    report["content_identifiers"][info.filename] = [ident]

    if not report["stills"]:
        report["problems"].append("no still image (JPG/HEIC/HEIF/PNG) in package")
    if not report["videos"]:
        report["problems"].append("no video (MOV/MP4/M4V) in package")
    if len(report["stills"]) > 1:
        report["problems"].append(f"multiple still images: {report['stills']}")
    if len(report["videos"]) > 1:
        report["problems"].append(f"multiple videos: {report['videos']}")

    # Pairing: identifiers seen on still vs video should agree when both
    # sides expose one.
    still_ids = {
        ident
        for name in report["stills"]
        for ident in report["content_identifiers"].get(name, [])
    }
    video_ids = {
        ident
        for name in report["videos"]
        for ident in report["content_identifiers"].get(name, [])
    }
    if still_ids and video_ids:
        report["identifier_match"] = bool(still_ids & video_ids)
        if not report["identifier_match"]:
            report["problems"].append(
                "content identifier mismatch between still and video: "
                f"still={sorted(still_ids)} video={sorted(video_ids)}"
            )
    else:
        report["identifier_match"] = None  # not readable on both sides

    report["ok"] = not report["problems"]
    return report


def inspect_jpeg(path: str) -> dict:
    """Inspect a JPG: plain still, or Android Motion Photo with embedded MP4."""
    with open(path, "rb") as fh:
        data = fh.read()
    report: dict = {
        "path": path,
        "kind": "jpeg",
        "size": len(data),
        "is_motion_photo": False,
        "xmp_motion_flags": [],
        "embedded_video": None,
        "content_identifier": find_content_identifier(data[: 1024 * 1024]),
        "problems": [],
        "ok": True,
    }
    if not data.startswith(b"\xff\xd8"):
        report["problems"].append("missing JPEG SOI marker (FF D8)")
        report["ok"] = False
        return report

    for marker in _MOTION_XMP_MARKERS:
        if marker in data:
            report["xmp_motion_flags"].append(marker.decode("ascii"))

    # Embedded MP4: an 'ftyp' box whose size field sits 4 bytes before the
    # box type. Search after the JPEG EOI marker when present so we do not
    # match bytes inside the image data itself.
    search_from = 0
    eoi = data.rfind(b"\xff\xd9")
    # Motion Photo videos are appended after the primary image; the last
    # EOI in the file may belong to a thumbnail, so scan the whole file
    # but prefer matches that look like a real box header.
    idx = data.find(b"ftyp", search_from)
    while idx != -1:
        if idx >= 4:
            box_size = int.from_bytes(data[idx - 4 : idx], "big")
            brand = data[idx + 4 : idx + 8]
            if 8 <= box_size <= len(data) and brand.isalnum():
                report["embedded_video"] = {
                    "offset": idx - 4,
                    "brand": brand.decode("ascii", "replace"),
                    "size": len(data) - (idx - 4),
                }
                break
        idx = data.find(b"ftyp", idx + 1)

    report["is_motion_photo"] = bool(
        report["embedded_video"] and report["xmp_motion_flags"]
    )
    if report["embedded_video"] and not report["xmp_motion_flags"]:
        report["problems"].append(
            "embedded MP4 found but no Motion Photo XMP flags; "
            "Google Photos may not play it as a Motion Photo"
        )
    if report["xmp_motion_flags"] and not report["embedded_video"]:
        report["problems"].append(
            "Motion Photo XMP flags present but no embedded MP4 found; "
            "the video part is missing"
        )
    if eoi == -1:
        report["problems"].append("missing JPEG EOI marker (FF D9)")
    report["ok"] = not report["problems"]
    return report


def inspect_video(path: str) -> dict:
    """Inspect a loose MOV/MP4: container brand + content identifier."""
    with open(path, "rb") as fh:
        head = fh.read(64)
        fh.seek(0)
        data = fh.read()
    report: dict = {
        "path": path,
        "kind": "video",
        "size": len(data),
        "brand": None,
        "content_identifier": find_content_identifier(data),
        "problems": [],
        "ok": True,
    }
    if len(head) >= 12 and head[4:8] == b"ftyp":
        report["brand"] = head[8:12].decode("ascii", "replace")
    else:
        report["problems"].append("missing ftyp box; not a MOV/MP4 container")
        report["ok"] = False
    return report


def inspect_still(path: str) -> dict:
    """Inspect a loose still image (HEIC/HEIF/PNG, or JPG via inspect_jpeg)."""
    if os.path.splitext(path)[1].lower() in (".jpg", ".jpeg"):
        return inspect_jpeg(path)
    with open(path, "rb") as fh:
        data = fh.read()
    report: dict = {
        "path": path,
        "kind": "still",
        "size": len(data),
        "brand": None,
        "content_identifier": find_content_identifier(data),
        "problems": [],
        "ok": True,
    }
    if len(data) >= 12 and data[4:8] == b"ftyp":
        report["brand"] = data[8:12].decode("ascii", "replace")
    return report


def check_pair(still_path: str, video_path: str) -> dict:
    """Check whether a loose still + video form one Live Photo pair."""
    still = inspect_still(still_path)
    video = inspect_video(video_path)
    still_stem = os.path.splitext(os.path.basename(still_path))[0]
    video_stem = os.path.splitext(os.path.basename(video_path))[0]
    report: dict = {
        "still": still,
        "video": video,
        "stem_match": still_stem == video_stem,
        "identifier_match": None,
        "problems": [],
        "ok": False,
    }
    if not report["stem_match"]:
        report["problems"].append(
            f"filename stems differ: {still_stem!r} vs {video_stem!r} "
            "(iOS pairs by content identifier, but exports usually keep "
            "matching stems; a mismatch often means these are not a pair)"
        )
    still_id = still.get("content_identifier")
    video_id = video.get("content_identifier")
    if still_id and video_id:
        report["identifier_match"] = still_id == video_id
        if not report["identifier_match"]:
            report["problems"].append(
                f"content identifier mismatch: still={still_id} video={video_id}; "
                "iOS will not treat these as one Live Photo"
            )
    else:
        report["problems"].append(
            "content identifier not readable on "
            + ("still" if not still_id else "video")
            + "; pairing cannot be confirmed from metadata"
        )
    report["problems"].extend(still["problems"])
    report["problems"].extend(video["problems"])
    report["ok"] = report["identifier_match"] is True and not (
        still["problems"] or video["problems"]
    )
    return report


def inspect_path(path: str) -> dict:
    """Dispatch on file type: package, JPEG, video, or still."""
    if not os.path.isfile(path):
        return {
            "path": path,
            "kind": "missing",
            "problems": ["file not found"],
            "ok": False,
        }
    lower = path.lower()
    if lower.endswith(".pvt.zip") or lower.endswith(".livp") or zipfile.is_zipfile(path):
        return inspect_package(path)
    ext = os.path.splitext(lower)[1]
    if ext in (".jpg", ".jpeg"):
        return inspect_jpeg(path)
    if ext in VIDEO_EXTS:
        return inspect_video(path)
    if ext in STILL_EXTS:
        return inspect_still(path)
    return {
        "path": path,
        "kind": "unknown",
        "problems": [f"unsupported file type: {ext or '(no extension)'}"],
        "ok": False,
    }
