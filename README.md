# Marker Escalation Handover Receipt

A standalone, offline release check for a basic question: **who explicitly agreed to handle each escalation after a schedule change?**

[Marker](https://onmarker.com/) embeds with teams and builds custom automations on its Command Center. A pre-launch schedule review could help teams leaving a manual process verify who owns unresolved exceptions after handover. This is an independent portfolio concept, not a Marker integration or a claim about functionality missing in Marker.

## Run the demo

Python 3.9+; standard library only. No installs, account access, or network calls.

```sh
python3 handover.py fixture.json
python3 -B -m unittest -v
```

The fictional library is planning a 09:00–13:00 UTC handover. Out of nine route-time segments, six are ready and three need action:

| Route | UTC window | Finding |
| --- | --- | --- |
| Hold shelf exceptions | 09:00–13:00 | Iris hands off to Kai at 11:00 without a gap. |
| Interbranch delivery exceptions | 11:00–12:00 | No owner is scheduled. |
| Study room booking exceptions | 09:00–13:00 | Luz acknowledged a slot ending at 12:00, before it was extended. |
| Book repair queue exceptions | 11:00–12:00 | Mae and Ari overlap; the receipt does not guess a primary. |

The fixture returns a JSON receipt and exits **1** for HOLD. The CLI exits **0** for a fully ready schedule, and **2** for invalid input.

## Rules and scope

List each required route once. A route has proposed slots and acknowledgement records; each names an owner and bracketed timestamps **start inclusive, end exclusive** in UTC (format `YYYY-MM-DDTHH:MM:SSZ`). An acknowledgement is route-scoped and matches an exact proposed owner and full slot; clipped portions at the deployment-window boundary still use the full slot. Overlapping entries are ambiguous even if they repeat the same owner, while duplicate acknowledgement evidence is harmless. A route with no slot is a gap. All supplied routes are treated as required throughout the deployment window.

The tool checks an exported schedule and pre-collected evidence. It does not authenticate the people named, discover missing routes, calculate local meeting times, page anyone, or determine who handled a live incident. Split shifts and backups must be resolved into explicit primary slots before publishing a receipt.
