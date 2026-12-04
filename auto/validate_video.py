import json
import math
import subprocess

def check_duration(path):
    data = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=duration", "-of", "json", path], text=True))
    values = [float(data["format"]["duration"])]
    values += [float(s["duration"]) for s in data.get("streams", [])
               if s.get("duration") not in (None, "N/A")]
    if any(not math.isfinite(v) or v <= 0 or v > 80 for v in values):
        raise SystemExit(f"Invalid video duration: {values}; maximum 80 seconds")
    return max(values)
