"""Publish a finished file for a day outside the normal run: either a corrected
video, or one that rendered but failed to upload.

YouTube cannot swap the file behind a published video, so a fix means a new
upload. This one reuses the original run's title, description, tags and
thumbnail, then points that day's blog post at the new video. The scoreboard is
not touched, and any old video is left for a human to hide in YouTube Studio.

Run by .github/workflows/republish-video.yml, which puts the original run's
artifact in build/ and the mp4 to publish at --video.

    python republish.py --date 2026-12-23 --video fixed.mp4 [--replace] [--check]
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import daily_blogpost
import scoreboard
import upload
from common import BUILD_DIR, PipelineAbort, log, read_json, record_run, write_json


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--date", required=True)
    ap.add_argument("--video", required=True, type=Path)
    ap.add_argument("--replace", action="store_true",
                    help="the day already has a video and this corrects it")
    ap.add_argument("--check", action="store_true", help="print the metadata, upload nothing")
    args = ap.parse_args()

    snapshot = read_json(BUILD_DIR / "snapshot.json")
    script = read_json(BUILD_DIR / "script.json")
    post_path = daily_blogpost.DAILY_BLOG_DIR / f"{daily_blogpost._slug(args.date)}.json"
    post = read_json(post_path)
    if not (snapshot and script and post and args.video.is_file()):
        raise PipelineAbort("Missing the snapshot, script, blog post or video")
    if snapshot["date"] != args.date:
        raise PipelineAbort(f"build/ holds {snapshot['date']}, not {args.date}")
    if post.get("video_url") and not args.replace:
        raise PipelineAbort(f"{args.date} already has a video: {post['video_url']}")
    if post.get("replaced_video_url"):
        raise PipelineAbort(f"{args.date} was already republished: {post['video_url']}")

    # The record as it stood when the original went out, not as it stands now.
    score = {**scoreboard.summary(), **{k: post["alltime"][k] for k in
                                        ("hits", "misses", "accuracy_pct")},
             "resolved_calls": post["alltime"]["resolved"]}

    if args.check:
        print(script["title"], "\n\n" + upload.build_description(script, snapshot, score))
        return 0

    _vid, url = upload.upload(args.video, BUILD_DIR / "thumbnail.jpg", script, snapshot, score)

    old = post.get("video_url")
    post.update(video_url=url, replaced_video_url=old,
                updated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    write_json(post_path, post)
    write_json(daily_blogpost.DAILY_BLOG_DIR / "index.json",
               daily_blogpost._rebuild_index(daily_blogpost.DAILY_BLOG_DIR))
    # `date` is the video's day: published_today() must not count this as
    # today's video when an older day is being corrected.
    record_run("published", "republish", script["title"],
               {"date": args.date, "url": url, "replaces": old,
                "signal": snapshot["signal"], "run_id": os.environ.get("GITHUB_RUN_ID")})
    log.info(f"Done: {url}" + (f" replaces {old}" if old else ""))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except PipelineAbort as e:
        log.error(str(e))
        sys.exit(1)
