"""Tests using constructed sample files (no real photos needed)."""

import os
import plistlib
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from livephoto_toolkit.inspect import (  # noqa: E402
    check_pair,
    find_content_identifier,
    inspect_jpeg,
    inspect_package,
    inspect_path,
)

UUID_A = "11111111-2222-3333-4444-555555555555"
UUID_B = "AAAAAAAA-BBBB-CCCC-DDDD-EEEEEEEEEEEE"


def make_jpeg(extra: bytes = b"") -> bytes:
    """Minimal JPEG: SOI, APP0/JFIF, optional extra segments, EOI."""
    app0 = b"\xff\xe0" + (16).to_bytes(2, "big") + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    return b"\xff\xd8" + app0 + extra + b"\xff\xd9"


def make_mov(identifier: str | None = UUID_A) -> bytes:
    """Minimal MOV-ish container: ftyp(qt) + metadata with content identifier."""
    ftyp = (20).to_bytes(4, "big") + b"ftyp" + b"qt  " + (0).to_bytes(4, "big") + b"qt  "
    meta = b""
    if identifier:
        meta = b"com.apple.quicktime.content.identifier\x00" + identifier.encode()
    return ftyp + meta


def make_heic(identifier: str | None = UUID_A) -> bytes:
    ftyp = (24).to_bytes(4, "big") + b"ftyp" + b"heic" + (0).to_bytes(4, "big") + b"heic" + b"mif1"
    meta = b""
    if identifier:
        meta = b"ContentIdentifier\x00" + identifier.encode()
    return ftyp + meta


def make_mp4() -> bytes:
    return (24).to_bytes(4, "big") + b"ftyp" + b"mp42" + (0).to_bytes(4, "big") + b"mp42" + b"isom" + b"\x00" * 64


def write(path, data: bytes) -> str:
    with open(path, "wb") as fh:
        fh.write(data)
    return str(path)


# --- content identifier extraction ---------------------------------------


def test_find_identifier_near_marker():
    data = b"junk" + b"com.apple.quicktime.content.identifier" + b"\x00" * 8 + UUID_A.encode()
    assert find_content_identifier(data) == UUID_A


def test_find_identifier_none():
    assert find_content_identifier(b"no identifiers here") is None


# --- packages -------------------------------------------------------------


def test_pvt_zip_package_ok(tmp_path):
    pkg = tmp_path / "IMG_0001.pvt.zip"
    plist = plistlib.dumps({"contentIdentifier": UUID_A})
    with zipfile.ZipFile(pkg, "w") as zf:
        zf.writestr("IMG_0001.HEIC", make_heic(UUID_A))
        zf.writestr("IMG_0001.MOV", make_mov(UUID_A))
        zf.writestr("metadata.plist", plist)
    report = inspect_package(str(pkg))
    assert report["ok"], report["problems"]
    assert report["stills"] == ["IMG_0001.HEIC"]
    assert report["videos"] == ["IMG_0001.MOV"]
    assert report["plists"] == ["metadata.plist"]
    assert report["identifier_match"] is True
    assert report["content_identifiers"]["metadata.plist"] == [UUID_A]


def test_livp_package_identifier_mismatch(tmp_path):
    pkg = tmp_path / "IMG_0002.livp"
    with zipfile.ZipFile(pkg, "w") as zf:
        zf.writestr("IMG_0002.JPG", make_jpeg(b"ContentIdentifier " + UUID_A.encode()))
        zf.writestr("IMG_0002.MOV", make_mov(UUID_B))
    report = inspect_package(str(pkg))
    assert not report["ok"]
    assert report["identifier_match"] is False
    assert any("mismatch" in p for p in report["problems"])


def test_package_missing_video(tmp_path):
    pkg = tmp_path / "IMG_0003.pvt.zip"
    with zipfile.ZipFile(pkg, "w") as zf:
        zf.writestr("IMG_0003.HEIC", make_heic())
    report = inspect_package(str(pkg))
    assert not report["ok"]
    assert any("no video" in p for p in report["problems"])


def test_package_not_a_zip(tmp_path):
    bogus = write(tmp_path / "IMG_0004.livp", b"definitely not a zip")
    report = inspect_package(bogus)
    assert not report["ok"]
    assert any("not a ZIP" in p for p in report["problems"])


# --- JPEG / Motion Photo ---------------------------------------------------


def test_plain_jpeg_is_not_motion_photo(tmp_path):
    path = write(tmp_path / "plain.jpg", make_jpeg())
    report = inspect_jpeg(path)
    assert report["ok"]
    assert report["is_motion_photo"] is False
    assert report["embedded_video"] is None


def test_motion_photo_detected(tmp_path):
    xmp = (
        b'<x:xmpmeta xmlns:x="adobe:ns:meta/">'
        b'<rdf:Description GCamera:MotionPhoto="1" '
        b'GCamera:MotionPhotoVersion="1" '
        b'GCamera:MotionPhotoPresentationTimestampUs="1500000"/>'
        b"</x:xmpmeta>"
    )
    app1 = b"\xff\xe1" + (len(xmp) + 2).to_bytes(2, "big") + xmp
    data = make_jpeg(app1) + make_mp4()
    path = write(tmp_path / "motion.jpg", data)
    report = inspect_jpeg(path)
    assert report["ok"], report["problems"]
    assert report["is_motion_photo"] is True
    assert "GCamera:MotionPhoto" in report["xmp_motion_flags"]
    assert report["embedded_video"]["brand"] == "mp42"
    assert report["embedded_video"]["offset"] == len(data) - len(make_mp4())


def test_motion_xmp_without_video_is_a_problem(tmp_path):
    xmp = b"GCamera:MotionPhoto=\"1\" GCamera:MicroVideo=\"1\""
    app1 = b"\xff\xe1" + (len(xmp) + 2).to_bytes(2, "big") + xmp
    path = write(tmp_path / "broken.jpg", make_jpeg(app1))
    report = inspect_jpeg(path)
    assert not report["ok"]
    assert report["is_motion_photo"] is False
    assert any("no embedded MP4" in p for p in report["problems"])


def test_embedded_mp4_without_xmp_is_a_problem(tmp_path):
    path = write(tmp_path / "sneaky.jpg", make_jpeg() + make_mp4())
    report = inspect_jpeg(path)
    assert not report["ok"]
    assert report["embedded_video"] is not None
    assert any("no Motion Photo XMP" in p for p in report["problems"])


# --- loose pairs ------------------------------------------------------------


def test_check_pair_matching(tmp_path):
    still = write(tmp_path / "IMG_0010.HEIC", make_heic(UUID_A))
    video = write(tmp_path / "IMG_0010.MOV", make_mov(UUID_A))
    report = check_pair(still, video)
    assert report["ok"], report["problems"]
    assert report["stem_match"] is True
    assert report["identifier_match"] is True


def test_check_pair_mismatched_identifiers(tmp_path):
    still = write(tmp_path / "IMG_0011.HEIC", make_heic(UUID_A))
    video = write(tmp_path / "IMG_0011.MOV", make_mov(UUID_B))
    report = check_pair(still, video)
    assert not report["ok"]
    assert report["identifier_match"] is False


def test_check_pair_unreadable_identifier(tmp_path):
    still = write(tmp_path / "IMG_0012.JPG", make_jpeg())
    video = write(tmp_path / "IMG_0012.MOV", make_mov(None))
    report = check_pair(still, video)
    assert not report["ok"]
    assert report["identifier_match"] is None
    assert any("cannot be confirmed" in p for p in report["problems"])


# --- dispatch ---------------------------------------------------------------


def test_inspect_path_dispatch_and_missing(tmp_path):
    pkg = tmp_path / "IMG_0020.livp"
    with zipfile.ZipFile(pkg, "w") as zf:
        zf.writestr("IMG_0020.HEIC", make_heic())
        zf.writestr("IMG_0020.MOV", make_mov())
    assert inspect_path(str(pkg))["kind"] == "live-photo-package"
    missing = inspect_path(str(tmp_path / "nope.livp"))
    assert missing["ok"] is False
    assert missing["kind"] == "missing"
