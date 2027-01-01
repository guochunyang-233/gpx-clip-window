"""Synthetic multi-day GPX crop benchmark; no claims about third-party render time."""
import json, time, statistics
from test_gpx_window import fixture, cut

data = fixture([0] + list(range(259200,260801,10)) + [518400])
a,b = 259220,260780
times=[]
for _ in range(30):
    start=time.perf_counter()
    _, report=cut(data,a,b)
    times.append((time.perf_counter()-start)*1000)
# Theoretical dense 0.1-second iteration count, not executed renderer performance.
original_grid_steps=518400*10
cropped_grid_steps=round(report["output_span_seconds"]*10)
print(json.dumps({"source":"synthetic six-day sparse track", "runs":len(times),
    "median_crop_ms":round(statistics.median(times),3),
    "input_points":report["input_points"],"output_points":report["output_points"],
    "original_grid_steps":original_grid_steps,"cropped_grid_steps":cropped_grid_steps,
    "grid_ratio":round(original_grid_steps/cropped_grid_steps,2)},indent=2))
