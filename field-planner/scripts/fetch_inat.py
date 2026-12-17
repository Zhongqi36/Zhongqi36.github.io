#!/usr/bin/env python3
"""Step 1 of the field planner: pull the iNaturalist candidate pool for a bbox.

Usage: fetch_inat.py --bbox S,W,N,E --months 12,1,2 --user LOGIN [--place-id 34] -o out.json
Writes one JSON with per-taxon window/annual counts, global count, local ratio,
lifer flag, threatened/endemic/introduced flags.
"""
import argparse, json, time, urllib.parse, urllib.request

API = "https://api.inaturalist.org/v1/observations/species_counts"
UA = "field-planner/0.1 (personal trip planning)"

def species_counts(params):
    out, page = {}, 1
    while True:
        q = dict(params, per_page=500, page=page)
        req = urllib.request.Request(API + "?" + urllib.parse.urlencode(q), headers={"User-Agent": UA})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    d = json.load(r); break
            except Exception:
                time.sleep(5 * (attempt + 1))
        else:
            raise SystemExit("iNat request failed: " + str(q))
        for r_ in d["results"]:
            out[r_["taxon"]["id"]] = r_
        if page * 500 >= d["total_results"]:
            return out
        page += 1; time.sleep(1.1)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bbox", required=True, help="S,W,N,E")
    ap.add_argument("--months", required=True)
    ap.add_argument("--user", required=True)
    ap.add_argument("--place-id", help="state-level iNat place for endemic/establishment flags")
    ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args()
    s, w, n, e = a.bbox.split(",")
    base = dict(swlat=s, swlng=w, nelat=n, nelng=e, verifiable="true", captive="false")
    if a.place_id: base["place_id"] = a.place_id
    win = dict(base, month=a.months)
    q = {
        "window": win,
        "annual": base,
        "lifer_window": dict(win, unobserved_by_user_id=a.user),
        "threatened_annual": dict(base, threatened="true"),
        "introduced_annual": dict(base, introduced="true"),
    }
    if a.place_id: q["endemic_annual"] = dict(base, endemic="true")
    res = {}
    for k, p in q.items():
        res[k] = species_counts(p); print(k, len(res[k])); time.sleep(1.1)
    taxa = {}
    for tid, r in {**res["window"], **res["annual"]}.items():
        t = r["taxon"]
        ann = res["annual"].get(tid, {}).get("count", 0)
        g = t.get("observations_count") or 0
        taxa[tid] = {
            "id": tid, "name": t["name"], "rank": t["rank"],
            "common": t.get("preferred_common_name"), "group": t.get("iconic_taxon_name"),
            "ancestor_ids": t.get("ancestor_ids"),
            "window": res["window"].get(tid, {}).get("count", 0), "annual": ann, "global": g,
            "local_ratio": round(ann / g, 3) if g else None,
            "lifer": tid in res["lifer_window"] or (tid not in res["window"]),
            "threatened": tid in res["threatened_annual"],
            "endemic": tid in res.get("endemic_annual", {}),
            "introduced": tid in res["introduced_annual"],
            "photo": (t.get("default_photo") or {}).get("medium_url"),
        }
    json.dump({"params": vars(a), "taxa": list(taxa.values())}, open(a.out, "w"), ensure_ascii=False)
    print("taxa", len(taxa))

if __name__ == "__main__":
    main()
