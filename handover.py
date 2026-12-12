"""Check a proposed schedule against named-owner acknowledgement evidence."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sys


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(token):
    raise ValueError(f"invalid JSON constant: {token}")


def record(value, keys):
    if not isinstance(value, dict) or set(value) != set(keys.split()):
        raise ValueError(f"expected exactly these fields: {keys}")
    return value


def items(value):
    if not isinstance(value, list):
        raise ValueError("expected an array")
    return value


def label(value):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError("expected a nonempty label without surrounding whitespace")
    return value


def stamp(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value
    ):
        raise ValueError("expected an unambiguous UTC timestamp such as 2027-02-01T09:00:00Z")
    datetime.fromisoformat(value[:-1] + "+00:00")
    return value


def window(data):
    start, end = stamp(data["start"]), stamp(data["end"])
    if start >= end:
        raise ValueError("start must precede end")
    return start, end


def receipt(data):
    record(data, "window routes")
    deploy_start, deploy_end = window(record(data["window"], "start end"))
    routes = items(data["routes"])
    if not routes:
        raise ValueError("routes must contain at least one required route")
    seen = set()
    result = []
    for route in routes:
        record(route, "name slots acknowledgements")
        name = label(route["name"])
        if name in seen:
            raise ValueError(f"duplicate route: {name}")
        seen.add(name)
        slots, confirmed = [], set()
        points = {deploy_start, deploy_end}
        for slot in items(route["slots"]):
            start, end = window(record(slot, "owner start end"))
            owner = label(slot["owner"])
            if start < deploy_end and end > deploy_start:
                slots.append((start, end, owner))
                points.update((max(start, deploy_start), min(end, deploy_end)))
        for ack in items(route["acknowledgements"]):
            start, end = window(record(ack, "owner start end"))
            confirmed.add((start, end, label(ack["owner"])))

        segments = []
        ordered = sorted(points)
        for start, end in zip(ordered, ordered[1:]):
            covering = [slot for slot in slots if slot[0] <= start and end <= slot[1]]
            owners = sorted({slot[2] for slot in covering})
            if not covering:
                status = "GAP"
            elif len(covering) != 1:
                status = "AMBIGUOUS_SLOT"
            elif covering[0] not in confirmed:
                status = "ACK_REQUIRED"
            else:
                status = "READY"
            segments.append({"start": start, "end": end, "status": status, "owners": owners})
        result.append({"route": name, "segments": segments})
    segments = [segment for route in result for segment in route["segments"]]
    counts = {status: sum(s["status"] == status for s in segments)
              for status in ("READY", "GAP", "AMBIGUOUS_SLOT", "ACK_REQUIRED")}
    return {"decision": "READY" if counts["READY"] == len(segments) else "HOLD",
            "window": data["window"], "counts": counts,
            "routes": sorted(result, key=lambda route: route["route"])}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schedule", type=Path)
    args = parser.parse_args(argv)
    try:
        raw = json.loads(args.schedule.read_text(encoding="utf-8"),
                         object_pairs_hook=unique, parse_constant=reject_constant)
        result = receipt(raw)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"invalid schedule: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return int(result["decision"] != "READY")


if __name__ == "__main__":
    sys.exit(main())
