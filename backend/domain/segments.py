"""Cut a rest sweep at the last trial attachment and re-origin its final no-load segment."""
from datetime import timedelta
from hashlib import sha256
import json


def sweep_loads(samples, unloaded_at, loads):
    """Trial attachments that actually interrupt this sweep's own measurement window."""
    end = unloaded_at + timedelta(minutes=samples[-1]["minute"])
    return [
        item for item in loads
        if item["detached_at"] > unloaded_at and item["attached_at"] < end
    ]


def final_segment(samples, unloaded_at, loads):
    """Return the last unbroken no-load segment of one sweep, or None if the trial cut it.

    ``loads`` are the completed attachment intervals for the same pack. The rest clock
    only restarts at the last detachment inside this sweep's window; every earlier trial
    is physically behind that boundary and its measurements cannot feed the segment.
    The first no-load point at or after that detachment becomes minute zero.
    """
    boundary = unloaded_at
    for item in sweep_loads(samples, unloaded_at, loads):
        if item["detached_at"] > boundary:
            boundary = item["detached_at"]
    start = None
    for index, point in enumerate(samples):
        if unloaded_at + timedelta(minutes=point["minute"]) >= boundary:
            start = index
            break
    if start is None:
        return None
    origin = samples[start]
    points = [
        {"minute": point["minute"] - origin["minute"], "measured_c": point["measured_c"]}
        for point in samples[start:]
    ]
    if points[-1]["minute"] <= 0:
        return None
    start_at = unloaded_at + timedelta(minutes=origin["minute"])
    digest = sha256(json.dumps({
        "start_minute": origin["minute"],
        "points": [[point["minute"], point["measured_c"]] for point in points],
    }, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {
        "boundary_at": boundary,
        "start_at": start_at,
        "start_minute": origin["minute"],
        "minutes": points[-1]["minute"],
        "points": points,
        "digest": digest,
    }
