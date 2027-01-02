"""Checks for the YouTube and Drive delivery steps, against fake servers.

    python test_delivery.py
"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

from googleapiclient.discovery import build
from googleapiclient.http import HttpMockSequence

import drive
import upload
from common import PipelineAbort

time.sleep = lambda s: None                       # backoff waits are not under test
ERR500 = ({"status": "500"}, '{"error": {"code": 500, "message": "Internal error encountered."}}')
ERR404 = ({"status": "404"}, '{"error": {"code": 404, "message": "File not found"}}')
OK = {"status": "200"}


def service(api: str, *responses):
    return build(api, "v3", http=HttpMockSequence(list(responses)), static_discovery=True)


def main() -> int:
    video = Path(tempfile.mkdtemp()) / "v.mp4"
    video.write_bytes(b"x" * 1000)
    kw = dict(title="t", description="d", tags=[])

    session = ({"status": "200", "location": "https://upload.example/s"}, "")
    yt = service("youtube", (OK, '{"items": []}'), ERR500, ERR500, session, ERR500,
                 (OK, '{"id": "VID"}'))
    upload._service = lambda: yt
    assert upload.publish(video, None, **kw)[0] == "VID"
    print("  YouTube: 500s at the start and mid-upload are retried")

    yt = service("youtube", (OK, '{"items": []}'), *[ERR500] * 7)
    try:
        upload.publish(video, None, **kw)
        raise AssertionError("a permanent 500 must still abort")
    except PipelineAbort:
        print("  YouTube: a permanent 500 still aborts")

    drive.env = lambda name, **_: "PIN" if name == "GDRIVE_FOLDER_ID" else None
    by_name = (OK, '{"files": [{"id": "NAMED", "name": "n"}]}')
    nothing = (OK, '{"files": []}')
    cases = [
        ("pinned folder exists", [(OK, '{"id": "PIN", "trashed": false}')], "PIN"),
        ("pinned folder deleted", [ERR404, by_name], "NAMED"),
        ("pinned folder in trash", [(OK, '{"id": "PIN", "trashed": true}'), by_name], "NAMED"),
        ("no folder at all", [ERR404, nothing, (OK, '{"id": "NEW"}')], "NEW"),
    ]
    for label, responses, want in cases:
        assert drive.ensure_folder(service("drive", *responses)) == want, label
        print(f"  Drive: {label} -> {want}")
    try:
        drive.ensure_folder(service("drive", ERR404, nothing), create=False)
        raise AssertionError("the check must not create a folder")
    except PipelineAbort:
        print("  Drive: the read-only check creates nothing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
