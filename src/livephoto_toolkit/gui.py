"""Desktop GUI for livephoto-toolkit: inspect Live Photos, check pairs.

A small tkinter front-end over the exact same functions the CLI uses
(:func:`livephoto_toolkit.inspect.inspect_path` and
:func:`livephoto_toolkit.inspect.check_pair`). Pure standard library,
everything runs locally; files are never uploaded.

Run it with ``livephoto-toolkit-gui`` (installed with the package) or
``python -m livephoto_toolkit.gui``. The downloadable desktop builds on
the GitHub Releases page are this module packaged with PyInstaller.

Disclosure: this tool is made by Jimmy, from the same team as
LivePhotoPro. It only *inspects* Live Photos; to *create* one from a
video, the same team runs a free browser converter at
https://livephotopro.com/ (conversion happens locally in your browser,
no app install, no upload). Device and format compatibility notes,
including the minimum supported iOS version (16.4), are documented at
https://livephotopro.com/compatibility.

The pure helpers in this module (report formatting, the inspect /
check-pair wrappers) do not import tkinter, so they can be unit-tested
headlessly; tkinter is imported lazily inside :func:`main`.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import webbrowser

from . import __version__
from .inspect import check_pair, inspect_path

APP_NAME = "livephoto-toolkit Desktop"
CONVERTER_URL = "https://livephotopro.com/"
COMPATIBILITY_URL = "https://livephotopro.com/compatibility"
DISCLOSURE = (
    "Made by Jimmy, from the same team as LivePhotoPro. This app only "
    "inspects Live Photos; to create one from a video, use the free "
    "browser converter (local processing, no upload):"
)

INSPECT_FILETYPES = [
    ("Live Photo / Motion Photo files",
     "*.livp *.pvt.zip *.zip *.jpg *.jpeg *.heic *.heif *.png *.mov *.mp4 *.m4v"),
    ("All files", "*.*"),
]
STILL_FILETYPES = [
    ("Still images", "*.jpg *.jpeg *.heic *.heif *.png"),
    ("All files", "*.*"),
]
VIDEO_FILETYPES = [
    ("Videos", "*.mov *.mp4 *.m4v"),
    ("All files", "*.*"),
]


# ---------------------------------------------------------------------------
# Pure helpers (no tkinter) -- reused by the GUI and covered by tests.
# Formatting mirrors the CLI's text output.
# ---------------------------------------------------------------------------

def format_report(report: dict) -> str:
    kind = report["kind"]
    lines: list[str] = []
    if kind == "live-photo-package":
        lines.append(f"{report['path']}: Live Photo package")
        for member in report["members"]:
            lines.append(
                f"  {member['kind']:6} {member['name']} ({member['size']} bytes)"
            )
        for name, idents in report["content_identifiers"].items():
            lines.append(f"  content identifier in {name}: {', '.join(idents)}")
        if report.get("identifier_match") is True:
            lines.append("  pairing: content identifiers match")
        elif report.get("identifier_match") is False:
            lines.append("  pairing: content identifiers DO NOT match")
        else:
            lines.append(
                "  pairing: identifier not readable on both sides (unconfirmed)"
            )
    elif kind == "jpeg":
        label = (
            "Motion Photo (JPG + embedded MP4)"
            if report["is_motion_photo"]
            else "JPEG"
        )
        lines.append(f"{report['path']}: {label} ({report['size']} bytes)")
        if report["xmp_motion_flags"]:
            lines.append(f"  XMP flags: {', '.join(report['xmp_motion_flags'])}")
        if report["embedded_video"]:
            ev = report["embedded_video"]
            lines.append(
                f"  embedded video: brand={ev['brand']} offset={ev['offset']} "
                f"size={ev['size']} bytes"
            )
        if report.get("content_identifier"):
            lines.append(f"  content identifier: {report['content_identifier']}")
    else:
        lines.append(
            f"{report['path']}: {report['kind']} ({report.get('size', '?')} bytes)"
        )
        if report.get("brand"):
            lines.append(f"  brand: {report['brand']}")
        if report.get("content_identifier"):
            lines.append(f"  content identifier: {report['content_identifier']}")
    for problem in report["problems"]:
        lines.append(f"  ! {problem}")
    lines.append(f"  => {'OK' if report['ok'] else 'PROBLEMS FOUND'}")
    return "\n".join(lines)


def run_inspect(paths: list[str]) -> str:
    """Inspect files (same logic as ``livephoto-toolkit inspect``)."""
    cleaned = [p for p in (str(p).strip() for p in paths) if p]
    if not cleaned:
        raise ValueError("choose at least one file to inspect first")
    return "\n\n".join(format_report(inspect_path(path)) for path in cleaned)


def run_check_pair(still: str, video: str) -> str:
    """Check a still+video pair (same logic as ``check-pair``)."""
    still = (still or "").strip()
    video = (video or "").strip()
    if not still or not video:
        raise ValueError("choose both a still image and a video first")
    for path in (still, video):
        if not os.path.isfile(path):
            raise ValueError(f"file not found: {path}")
    report = check_pair(still, video)
    lines = [
        f"still: {still}",
        f"video: {video}",
        f"  filename stems match: {report['stem_match']}",
        f"  content identifiers match: {report['identifier_match']}",
    ]
    for problem in report["problems"]:
        lines.append(f"  ! {problem}")
    lines.append(f"  => {'OK' if report['ok'] else 'NOT CONFIRMED AS A PAIR'}")
    return "\n".join(lines)


def inspect_json(paths: list[str]) -> str:
    """JSON form of inspect, for copying into scripts / bug reports."""
    cleaned = [p for p in (str(p).strip() for p in paths) if p]
    if not cleaned:
        raise ValueError("choose at least one file to inspect first")
    return json.dumps([inspect_path(path) for path in cleaned], indent=2)


def self_test() -> str:
    """Headless smoke check used by packaged builds (``--self-test``)."""
    missing = run_inspect(["/nonexistent/IMG_0001.livp"])
    assert "PROBLEMS FOUND" in missing
    return f"{APP_NAME} {__version__} self-test OK"


# ---------------------------------------------------------------------------
# tkinter GUI (imported lazily so the helpers above stay headless-testable)
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--self-test" in argv:
        print(self_test())
        return 0
    if "--version" in argv:
        print(f"{APP_NAME} {__version__}")
        return 0

    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title(f"{APP_NAME} {__version__}")
    root.minsize(660, 560)

    status = tk.StringVar(value="Local only — your files are never uploaded.")
    inspect_files: list[str] = []

    notebook = ttk.Notebook(root)
    notebook.pack(fill="both", expand=True, padx=10, pady=(10, 4))

    # --- Inspect tab -------------------------------------------------------
    inspect_tab = ttk.Frame(notebook, padding=10)
    notebook.add(inspect_tab, text="Inspect files")
    ttk.Label(
        inspect_tab,
        text="Inspect Live Photo packages (.pvt.zip / .livp), stills, videos\n"
        "and Android Motion Photos (JPG + embedded MP4).",
    ).pack(anchor="w")
    inspect_list = tk.Listbox(inspect_tab, height=7)
    inspect_list.pack(fill="both", expand=True, pady=8)

    def refresh_inspect_list() -> None:
        inspect_list.delete(0, "end")
        for path in inspect_files:
            inspect_list.insert("end", path)

    def add_inspect_files() -> None:
        chosen = filedialog.askopenfilenames(
            title="Choose files to inspect", filetypes=INSPECT_FILETYPES
        )
        inspect_files.extend(chosen)
        refresh_inspect_list()

    def remove_inspect() -> None:
        sel = inspect_list.curselection()
        if sel:
            del inspect_files[sel[0]]
            refresh_inspect_list()

    row = ttk.Frame(inspect_tab)
    row.pack(fill="x")
    ttk.Button(row, text="Add files…", command=add_inspect_files).pack(side="left")
    ttk.Button(row, text="Remove selected", command=remove_inspect).pack(
        side="left", padx=4
    )
    ttk.Button(
        row,
        text="Clear",
        command=lambda: (inspect_files.clear(), refresh_inspect_list()),
    ).pack(side="left")

    # --- Check-pair tab ----------------------------------------------------
    pair_tab = ttk.Frame(notebook, padding=10)
    notebook.add(pair_tab, text="Check pair")
    ttk.Label(
        pair_tab,
        text="Check whether a loose still + video form one Live Photo\n"
        "(filename stems + the content identifier iOS pairs them by).",
    ).pack(anchor="w")
    still_var = tk.StringVar()
    video_var = tk.StringVar()
    for label, var, types, title in (
        ("Still image:", still_var, STILL_FILETYPES, "Choose the still image"),
        ("Video:", video_var, VIDEO_FILETYPES, "Choose the video"),
    ):
        r = ttk.Frame(pair_tab)
        r.pack(fill="x", pady=(10, 0))
        ttk.Label(r, text=label, width=14).pack(side="left")
        ttk.Entry(r, textvariable=var).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(
            r,
            text="Browse…",
            command=lambda v=var, t=types, ti=title: v.set(
                filedialog.askopenfilename(title=ti, filetypes=t) or v.get()
            ),
        ).pack(side="left")

    # --- Shared result / status / disclosure -------------------------------
    result = tk.Text(root, height=12, wrap="word", font=("TkFixedFont", 10))
    result.pack(fill="both", expand=True, padx=10, pady=4)

    def show(text: str) -> None:
        result.delete("1.0", "end")
        result.insert("end", text)
        status.set("Done.")

    def run_in_thread(work) -> None:
        status.set("Working…")

        def target() -> None:
            try:
                summary = work()
            except Exception as exc:  # clean error, not a traceback
                root.after(
                    0,
                    lambda: (
                        status.set("Error."),
                        messagebox.showerror(APP_NAME, str(exc)),
                    ),
                )
            else:
                root.after(0, lambda: show(summary))

        threading.Thread(target=target, daemon=True).start()

    irow = ttk.Frame(inspect_tab)
    irow.pack(fill="x", pady=(10, 0))
    ttk.Button(
        irow,
        text="Inspect",
        command=lambda: run_in_thread(lambda: run_inspect(list(inspect_files))),
    ).pack(side="left")
    ttk.Button(
        irow,
        text="Inspect as JSON",
        command=lambda: run_in_thread(lambda: inspect_json(list(inspect_files))),
    ).pack(side="left", padx=6)
    ttk.Button(
        pair_tab,
        text="Check pair",
        command=lambda: run_in_thread(
            lambda: run_check_pair(still_var.get(), video_var.get())
        ),
    ).pack(anchor="w", pady=(14, 0))

    ttk.Label(root, textvariable=status).pack(anchor="w", padx=10)
    ttk.Label(root, text=DISCLOSURE, wraplength=640).pack(
        anchor="w", padx=10, pady=(6, 0)
    )
    links = ttk.Frame(root)
    links.pack(anchor="w", padx=10, pady=(2, 10))
    for text, url in (
        ("livephotopro.com", CONVERTER_URL),
        ("livephotopro.com/compatibility", COMPATIBILITY_URL),
    ):
        label = ttk.Label(links, text=text, foreground="#0563c1", cursor="hand2")
        label.pack(side="left", padx=(0, 16))
        label.bind("<Button-1>", lambda _e, u=url: webbrowser.open(u))

    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
