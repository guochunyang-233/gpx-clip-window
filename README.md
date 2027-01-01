# GPX Clip Window

A small, dependency-free command-line tool for cropping GPS tracks to a video clip's time range. Preserve measured points immediately before and after the clip for downstream interpolation, without iterating over days of irrelevant time.

## Why?

A reported [GoPro Dashboard Overlay issue #274](https://github.com/time4tea/gopro-dashboard-overlay/issues/274) describes very slow time-series loading when a short video is paired with a multi-day GPX track. This independent utility prepares a smaller GPX input. It is not affiliated with that project and is not a verified fix for its internal renderer.

## Quick start

Requires Python 3.10 or newer. No package installation, paid API or network access.

    python gpx_window.py ride.gpx clip.gpx --start 2027-01-01T12:00:00+08:00 --duration 120
    python gpx_window.py ride.gpx --start 2027-01-01T12:00:00+08:00 --duration 120 --dry-run

Use --end instead of --duration if you know the precise end time. --context 0 keeps only measured points inside the interval; the default is one point on either side for each overlapping segment. Output times are original recorded times; no synthetic sensor data is produced. All times must have explicit timezone offsets.

The CLI prints a JSON summary, never overwrites files, and never sends GPS data anywhere. Input is UTF-8 GPX 1.0/1.1 with timestamped track points; non-monotonic/missing timestamps are rejected. Track gaps remain separate. Unrelated waypoints, routes and stale geographical bounds are removed. Point extension elements are preserved structurally; XML prefixes/formatting may change. Arbitrary vendor metadata may still contain private information; inspect output before sharing.

Existing tools also offer GPX trimming, including gpxwrench and TrailReplay. Our initial focus is a narrow script-friendly video-window workflow, not a claim of novelty or superior performance.

## Test and benchmark

    python -m unittest -v
    python benchmark.py

The benchmark uses synthetic data and measures this utility only; the grid ratio merely illustrates how a naive fixed-step consumer could reduce unnecessary iterations. It is not a third-party renderer speedup.

## Status

v0.1.0: basic crop, timezones, context points, segment handling, dry-run and JSON summaries. FIT input, video metadata extraction and downstream renderer integration are not yet supported. Contributions and reproducible bug reports welcome. MIT license.
