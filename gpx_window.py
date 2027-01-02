"""Crop time-aligned GPX tracks for video overlays. Python 3.10+, stdlib only."""
from __future__ import annotations

import argparse
import bisect
import datetime as dt
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

VERSION = "0.1.0"
NS = {"http://www.topografix.com/GPX/1/0", "http://www.topografix.com/GPX/1/1", ""}


def timestamp(value: str) -> dt.datetime:
    try:
        result = dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"Invalid timestamp: {value!r}") from exc
    if result.tzinfo is None:
        raise ValueError(f"Timestamp needs a timezone: {value!r}")
    return result.astimezone(dt.timezone.utc)


def crop(data: bytes, start: dt.datetime, end: dt.datetime, context: int = 1):
    if start.tzinfo is None or end.tzinfo is None or end < start:
        raise ValueError("Require timezone-aware start <= end")
    if context < 0:
        raise ValueError("Context must be nonnegative")
    # Only UTF-8 input is supported. Reject declarations/entities before parsing.
    source = data.decode("utf-8-sig")
    if "<!DOCTYPE" in source.upper() or "<!ENTITY" in source.upper():
        raise ValueError("DTD/entity declarations are not supported")
    root = ET.fromstring(source)
    namespace = root.tag[1:].split("}", 1)[0] if root.tag.startswith("{") else ""
    q = lambda name: f"{{{namespace}}}{name}" if namespace else name
    if namespace not in NS or root.tag != q("gpx"):
        raise ValueError("Expected a GPX 1.0 or 1.1 document")
    total = kept = matched = segments = 0
    time_min = time_max = source_min = source_max = None
    for track in list(root.findall(q("trk"))):
        for seg in list(track.findall(q("trkseg"))):
            pts = seg.findall(q("trkpt"))
            times = []
            for point in pts:
                value = point.findtext(q("time"))
                if value is None:
                    raise ValueError("Track point has no timestamp")
                times.append(timestamp(value))
            if any(a > b for a, b in zip(times, times[1:])):
                raise ValueError("Track timestamps must be nondecreasing within a segment")
            total += len(pts)
            if times:
                source_min = times[0] if source_min is None else min(source_min, times[0])
                source_max = times[-1] if source_max is None else max(source_max, times[-1])
            if not times or times[-1] < start or times[0] > end:
                track.remove(seg)
                continue
            lo = bisect.bisect_left(times, start)
            hi = bisect.bisect_right(times, end)
            matched += hi - lo
            left = max(0, lo - context)
            right = min(len(pts), hi + context)
            if left == right:
                track.remove(seg)
                continue
            chosen = set(pts[left:right])
            seg[:] = [p for p in seg if p.tag != q("trkpt") or p in chosen]
            kept += right - left
            segments += 1
            time_min = times[left] if time_min is None else min(time_min, times[left])
            time_max = times[right-1] if time_max is None else max(time_max, times[right-1])
        if not track.findall(q("trkseg")):
            root.remove(track)
    if not kept:
        raise ValueError("No overlapping track data in the requested interval")
    # Non-track locations and original geographic bounds are not part of the clip.
    for tag in ("wpt", "rte", "bounds"):
        for element in root.findall(q(tag)):
            root.remove(element)
    for metadata in root.findall(q("metadata")):
        for bounds in metadata.findall(q("bounds")):
            metadata.remove(bounds)
    # Preserve recorded point values (including sensor extensions); do not interpolate.
    if namespace:
        # ElementTree omits xmlns="" resets under a default namespace. Use a
        # prefix when a retained extension contains an unqualified element.
        prefix = "gpx" if any(not el.tag.startswith("{") for el in root.iter()) else ""
        ET.register_namespace(prefix, namespace)
    result = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    report = {
        "input_points": total, "output_points": kept, "in_window_points": matched,
        "context_points": kept - matched, "output_segments": segments,
        "output_start": time_min.isoformat(), "output_end": time_max.isoformat(),
        "original_span_seconds": (source_max-source_min).total_seconds(), "output_span_seconds": (time_max-time_min).total_seconds(),
    }
    return result, report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--start", required=True, help="ISO 8601 with timezone")
    window = parser.add_mutually_exclusive_group(required=True)
    window.add_argument("--end", help="ISO 8601 with timezone")
    window.add_argument("--duration", type=float, help="Clip duration in seconds")
    parser.add_argument("--context", type=int, default=1, help="Points on each side of window per segment (default 1)")
    parser.add_argument("--dry-run", action="store_true", help="Report only; no output file")
    args = parser.parse_args(argv)
    try:
        if not args.dry_run and args.output is None:
            raise ValueError("An output path is required unless --dry-run is used")
        if args.output and args.input.resolve() == args.output.resolve():
            raise ValueError("Input and output must be different files")
        start = timestamp(args.start)
        end = timestamp(args.end) if args.end is not None else start + dt.timedelta(seconds=args.duration)
        data = args.input.read_bytes()
        payload, report = crop(data, start, end, args.context)
        report.update({"input_bytes": len(data), "output_bytes": len(payload), "dry_run": args.dry_run})
        if not args.dry_run:
            # Never overwrite existing files, even if the source and target differ.
            with args.output.open("xb") as handle:
                handle.write(payload)
        print(json.dumps(report, indent=2))
        return 0
    except (ValueError, OverflowError, OSError, ET.ParseError) as exc:
        print(f"gpx-window: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
