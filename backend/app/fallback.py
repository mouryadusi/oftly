"""Fallback outfits for incomplete wardrobes.

The main engine needs shoes plus (top + bottom) or a dress, so a small or lopsided wardrobe used to get nothing. This module
always returns something useful when the person owns at least one garment: it builds the best outfit from the pieces they DO own
and says, per outfit, what is missing. Missing pieces are `suggested_additions`: descriptions (e.g. "white sneakers"), never
items, always `owned: False`. Nothing here needs a network, a model or a recogniser; it is pure, deterministic code."""
import itertools
import random

from . import engine

SUGGEST_BOTTOM = {"white": "dark denim or black trousers", "black": "mid-blue denim or grey trousers", "grey": "dark denim or black trousers",
                  "navy": "beige chinos or light denim", "blue": "white, beige or grey trousers", "denim": "white or beige trousers"}


def _suggest(slot, owned):
    """A plain-language, colour-aware suggestion for one missing slot. Never claims ownership."""
    cols = [engine.norm(i.get("primary_color")) for i in owned if i.get("primary_color")]
    f = sum((i.get("formality") or 3) for i in owned) / len(owned) if owned else 3
    c0 = cols[0] if cols else ""
    if slot == "shoes":
        label = ("white sneakers or clean plain trainers" if f < 2.6 else "brown or black leather shoes or loafers" if f < 4 else "black leather dress shoes")
        why = "Shoes finish the outfit; a neutral pair works with almost anything."
    elif slot == "bottom":
        label = SUGGEST_BOTTOM.get(c0, "neutral trousers or dark denim")
        why = f"A quiet bottom lets your {c0 or 'top'} piece lead."
    elif slot == "top":
        label = "a plain white or light tee or shirt" if c0 not in ("white", "cream") else "a plain tee or shirt in navy or grey"
        why = "A simple top keeps attention on what you already own."
    else:
        return None
    return {"slot": slot, "label": label, "reason": why, "owned": False}


def generate(items, ctx, count=3, seed=None, exclude=frozenset()):
    """Return (outfits, message). Empty only if no garment can anchor an outfit (no top, bottom or dress at all)."""
    rng = random.Random(seed)
    avail = [i for i in items if i.get("status") == "available"]
    note = ""
    if not avail:                                   # laundry and retired pieces are never styled; say why there is nothing
        return [], engine.diagnose(items)["message"]
    by = {}
    for i in avail:
        by.setdefault(i["slot"], []).append(i)
    tops, bottoms, dresses, shoes = (by.get(s, []) for s in ("top", "bottom", "dress", "shoes"))
    pool = by.get("bag", []) + by.get("accessory", [])
    cores = []
    if tops and bottoms:
        cores += [[t, b] for t, b in itertools.product(tops, bottoms)][:600]
    cores += [[d] for d in dresses]
    if not cores:                                   # lopsided: only tops, only bottoms (or only extras): anchor on what exists
        cores = [[x] for x in tops + bottoms][:200]
    if not cores:
        return [], engine.diagnose(items)["message"]
    outs = []
    for core in cores:
        own = list(core)
        if shoes:
            own.append(max(shoes, key=lambda s: engine.score_outfit(core + [s], ctx)["score"] + rng.random()))
        if len(own) < 2:                            # one garment on its own is not an outfit, complete or incomplete
            continue
        complete, missing = engine.completeness(own)    # the same definition the main engine uses
        if pool and complete:
            own = engine._add_accessories(own, pool, ctx, rng)
        o = engine.build(own, ctx)
        o["suggested_additions"] = [s for s in (_suggest(m, own) for m in missing) if s]
        o["core_ids"] = {i["id"] for i in core}
        o["score"] = round(o["score"] - 8 * len(missing), 1)        # complete outfits rank first
        outs.append(o)
    if not outs:
        return [], engine.diagnose(items)["message"]
    # "Not for me" is final: a rejected combination (whatever bag was added) is never offered again here. Combinations that were only
    # SHOWN before (`exclude`) may come back, flagged as repeats, when nothing new exists.
    bad = engine.rejected_cores(ctx.get("rejected", ()), avail)
    slot_of = {i["id"]: i["slot"] for i in avail}
    outs = [o for o in outs if o["signature"] not in set(ctx.get("rejected", ())) and engine.core_signature(o["item_ids"], slot_of) not in bad]
    if not outs:
        return [], "You've rejected every combination available. Add more items or change the occasion for fresh ideas."
    fresh = [o for o in outs if o["signature"] not in set(exclude)]
    repeat = not fresh
    pick_from = fresh or outs
    pick_from.sort(key=lambda o: -(o["score"] + rng.uniform(0, 2)))
    chosen = []
    for relaxed in (False, True):
        for o in pick_from:
            if len(chosen) >= count:
                break
            if o not in chosen and (relaxed or all(len(o["core_ids"] & c["core_ids"]) < max(1, len(c["core_ids"])) for c in chosen)):
                chosen.append(o)
    for o in chosen:
        o.pop("core_ids")
        o["repeat"] = repeat
    from . import stylist
    stylist.describe_all(chosen, ctx)
    msg = note
    if chosen and any(not o["complete"] for o in chosen):
        msg = (msg + " " if msg else "") + "These use only what you own. Pieces marked 'suggested' are ideas, not items in your wardrobe."
    if repeat:
        msg = (msg + " " if msg else "") + "You've seen all of these before; add pieces for fresh combinations."
    return chosen, msg.strip()
