"""Face-Off: compare two outfits built from the person's own garments with the real scoring engine, and explain the difference.

The engine's pick is a recommendation, never the result: the person chooses, and both are stored (see the faceoffs table)."""
from . import engine, stylist


def compare(a_items, b_items, ctx):
    a, b = (engine.build(x, ctx) for x in (a_items, b_items))
    stylist.describe_all([a, b], ctx)
    gap = a["score"] - b["score"]
    pick = "tie" if abs(gap) < 2 else ("a" if gap > 0 else "b")
    win, lose = (a, b) if pick == "a" else (b, a)
    if pick == "tie":
        why = "Both looks fit about equally well. Choose the one you would enjoy wearing."
    else:
        wf = {f["label"]: f["value"] for f in win["style"]["factors"]}
        lf = {f["label"]: f["value"] for f in lose["style"]["factors"]}
        diffs = sorted(((wf[k] - lf.get(k, 0), k) for k in wf), reverse=True)
        lead = [k.lower() for d, k in diffs if d >= 5][:2]
        why = f"Look {pick.upper()} is the better fit mainly for {' and '.join(lead)}." if lead else f"Look {pick.upper()} is slightly more balanced overall."
        why += " " + win["style"]["colour_story"]
    return {"a": a, "b": b, "ai_pick": pick, "reason": why}
