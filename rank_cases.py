"""btw to rank every CS2 weapon case by average loss per opening run this file."""
import json
import urllib.request
from pathlib import Path
from statistics import median

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).parent
DATA = HERE / "data"  # downloaded once; delete data/prices.json for fresh prices
GITHUB = "https://raw.githubusercontent.com/ByMykel/CSGO-API/main/public/api/en/"
SOURCES = {
    "crates.json": GITHUB + "crates.json",
    "skins.json": GITHUB + "skins.json",
    "prices.json": "https://api.skinport.com/v1/items?app_id=730&currency=USD",
}
KEY = 2.49       # this is usd
FEE = 0.08       # Skinport seller fee; Steam take about 0.15
STATTRAK = 0.10
PLAYERS, OPENS = 10_000, 100
ODDS = {"rarity_rare_weapon": 0.7992, "rarity_mythical_weapon": 0.1598,
        "rarity_legendary_weapon": 0.0320, "rarity_ancient_weapon": 0.0064}
RARE_ODDS = 0.0026  # knife or gloves
# community estimates, Valve dont publish these
ROLL = [(0, .07, .03), (.07, .15, .24), (.15, .38, .33), (.38, .45, .24), (.45, 1, .16)]
PHASE_WEIGHT = {"Ruby": 0.1, "Sapphire": 0.1, "Emerald": 0.1, "Black Pearl": 0.05}
WEARS = [("Factory New", 0, .07), ("Minimal Wear", .07, .15), ("Field-Tested", .15, .38),
         ("Well-Worn", .38, .45), ("Battle-Scarred", .45, 1)]


def load(name):
    path = DATA / name
    if not path.exists():
        req = urllib.request.Request(SOURCES[name], headers={
            "User-Agent": "cs2-case-ranking",
            "Accept-Encoding": "br" if name == "prices.json" else "identity"})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
            if r.headers.get("Content-Encoding") == "br":
                import brotli
                body = brotli.decompress(body)
        DATA.mkdir(exist_ok=True)
        path.write_bytes(body)
    return json.loads(path.read_text(encoding="utf-8"))


def wear_probs(lo, hi):
    """Chance of each wear for a skin whose float range is [lo, hi]."""
    out = {}
    for wear, a, b in WEARS:
        p = 0
        for x, y, weight in ROLL:
            # roll r maps to float lo + r * (hi - lo)
            left, right = max(x, (a - lo) / (hi - lo)), min(y, (b - lo) / (hi - lo))
            p += weight * max(0, right - left) / (y - x)
        if p > 0:
            out[wear] = p
    return out


def outcomes(item, skin, prices):
    """(probability, price) for one skin, given that it dropped."""
    st_odds = STATTRAK if skin and skin["stattrak"] else 0
    if skin and skin["min_float"] is not None and item.get("paint_index"):
        wears = {f" ({w})": p for w, p in wear_probs(skin["min_float"], skin["max_float"]).items()}
    else:
        wears = {"": 1}  # vanilla knife
    for st, p_st in ((False, 1 - st_odds), (True, st_odds)):
        if not p_st:
            continue
        name = item["name"]
        if st:
            name = name.replace("★ ", "★ StatTrak™ ") if name.startswith("★") else "StatTrak™ " + name
        for suffix, p_wear in wears.items():
            versions = prices.get(name + suffix, {})
            price = versions.get(item.get("phase")) or (median(versions.values()) if versions else None)
            yield p_st * p_wear, price


def distribution(case, skins, prices):
    """(cost of one opening, probabilities, values after fee)."""
    tiers = {}
    for item in case["contains"]:
        tiers.setdefault(item["rarity"]["id"], []).append(item)
    groups = [(ODDS[r], items) for r, items in tiers.items()] + [(RARE_ODDS, case["contains_rare"])]
    dist = []
    for tier_odds, items in groups:
        finishes = {}  # every finish is equally likely, then its phase is weighted
        for item in items:
            finishes.setdefault(item["name"], []).append(item)
        for name, phases in finishes.items():
            total = sum(PHASE_WEIGHT.get(i.get("phase"), 1) for i in phases)
            for item in phases:
                odds = tier_odds / len(finishes) * PHASE_WEIGHT.get(item.get("phase"), 1) / total
                dist += [(odds * p, price) for p, price in outcomes(item, skins.get(name), prices)]
    probs, values = np.array([(p, v) for p, v in dist if v is not None]).T
    cost = median(prices[case["market_hash_name"]].values()) + KEY
    return cost, probs / probs.sum(), values * (1 - FEE)


def main():
    skins = {s["name"]: s for s in load("skins.json")}
    prices = {}
    for row in load("prices.json"):
        price = row["min_price"] or row["suggested_price"]
        if price:
            prices.setdefault(row["market_hash_name"], {})[row["version"]] = price

    rng = np.random.default_rng(0)
    rows = []  # (average loss, name, cost, share of players ahead)
    for case in load("crates.json"):
        if not (case["type"] == "Case" and case["contains_rare"] and case["market_hash_name"] in prices
                and all(i["rarity"]["id"] in ODDS for i in case["contains"])):
            continue
        cost, probs, values = distribution(case, skins, prices)
        net = rng.choice(values, size=(PLAYERS, OPENS), p=probs).sum(axis=1) - cost * OPENS
        rows.append((cost - probs @ values, case["name"], cost, (net > 0).mean()))
    rows.sort()

    print(f"{'#':>3}  {'case':36}{'cost':>8}{'avg loss':>10}{'lost':>7}{f'ahead after {OPENS}':>19}")
    for rank, (loss, name, cost, ahead) in enumerate(rows, 1):
        print(f"{rank:3}  {name:36}{cost:8.2f}{loss:10.2f}{loss / cost:7.0%}{ahead:19.1%}")

    fig, ax = plt.subplots(figsize=(9, 9))
    ax.barh([r[1] for r in rows], [r[0] for r in rows])
    ax.invert_yaxis()
    ax.set(title="Average loss per opening (smallest first)", xlabel="USD, log scale", xscale="log")
    ax.bar_label(ax.containers[0], fmt="$%.2f", padding=3, fontsize=7)
    ax.tick_params(axis="y", labelsize=8)
    ax.margins(x=0.12, y=0.01)
    fig.tight_layout()
    fig.savefig(HERE / "ranking.png", dpi=120)
    plt.show()


if __name__ == "__main__":
    assert abs(sum(ODDS.values()) + RARE_ODDS - 1) < 1e-9
    assert abs(sum(wear_probs(0, 1).values()) - 1) < 1e-9
    main()
