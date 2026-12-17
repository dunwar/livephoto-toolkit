"""Command-line interface for livephoto-toolkit.

Usage:
    livephoto-toolkit inspect FILE [FILE ...] [--json]
    livephoto-toolkit check-pair STILL VIDEO [--json]

Exit codes: 0 = everything checked out, 1 = problems found, 2 = usage error.
Everything runs locally; files are never uploaded.
"""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .inspect import check_pair, inspect_path


def _print_package(report: dict) -> None:
    print(f"{report['path']}: Live Photo package")
    for member in report["members"]:
        print(f"  {member['kind']:6} {member['name']} ({member['size']} bytes)")
    for name, idents in report["content_identifiers"].items():
        print(f"  content identifier in {name}: {', '.join(idents)}")
    if report.get("identifier_match") is True:
        print("  pairing: content identifiers match")
    elif report.get("identifier_match") is False:
        print("  pairing: content identifiers DO NOT match")
    else:
        print("  pairing: identifier not readable on both sides (unconfirmed)")


def _print_jpeg(report: dict) -> None:
    label = "Motion Photo (JPG + embedded MP4)" if report["is_motion_photo"] else "JPEG"
    print(f"{report['path']}: {label} ({report['size']} bytes)")
    if report["xmp_motion_flags"]:
        print(f"  XMP flags: {', '.join(report['xmp_motion_flags'])}")
    if report["embedded_video"]:
        ev = report["embedded_video"]
        print(
            f"  embedded video: brand={ev['brand']} offset={ev['offset']} "
            f"size={ev['size']} bytes"
        )
    if report.get("content_identifier"):
        print(f"  content identifier: {report['content_identifier']}")


def _print_generic(report: dict) -> None:
    print(f"{report['path']}: {report['kind']} ({report.get('size', '?')} bytes)")
    if report.get("brand"):
        print(f"  brand: {report['brand']}")
    if report.get("content_identifier"):
        print(f"  content identifier: {report['content_identifier']}")


def _print_report(report: dict) -> None:
    kind = report["kind"]
    if kind == "live-photo-package":
        _print_package(report)
    elif kind == "jpeg":
        _print_jpeg(report)
    else:
        _print_generic(report)
    for problem in report["problems"]:
        print(f"  ! {problem}")
    print(f"  => {'OK' if report['ok'] else 'PROBLEMS FOUND'}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="livephoto-toolkit",
        description=(
            "Inspect Apple Live Photo packages (.pvt.zip/.livp), still+video "
            "pairs, and Android Motion Photos. Runs locally; nothing is uploaded."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_inspect = sub.add_parser(
        "inspect", help="inspect one or more Live Photo / Motion Photo files"
    )
    p_inspect.add_argument("files", nargs="+", help="files to inspect")
    p_inspect.add_argument("--json", action="store_true", help="emit JSON")

    p_pair = sub.add_parser(
        "check-pair", help="check whether a still image and a video form one Live Photo"
    )
    p_pair.add_argument("still", help="still image (JPG/HEIC/HEIF/PNG)")
    p_pair.add_argument("video", help="video (MOV/MP4/M4V)")
    p_pair.add_argument("--json", action="store_true", help="emit JSON")

    args = parser.parse_args(argv)

    if args.command == "inspect":
        reports = [inspect_path(path) for path in args.files]
        if args.json:
            print(json.dumps(reports, indent=2))
        else:
            for report in reports:
                _print_report(report)
        return 0 if all(r["ok"] for r in reports) else 1

    if args.command == "check-pair":
        report = check_pair(args.still, args.video)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"still: {args.still}")
            print(f"video: {args.video}")
            print(f"  filename stems match: {report['stem_match']}")
            print(f"  content identifiers match: {report['identifier_match']}")
            for problem in report["problems"]:
                print(f"  ! {problem}")
            print(f"  => {'OK' if report['ok'] else 'NOT CONFIRMED AS A PAIR'}")
        return 0 if report["ok"] else 1

    parser.print_usage(sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
