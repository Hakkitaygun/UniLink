#!/usr/bin/env python3
"""Kullanıcı bazlı özellik çıkarımı (deney tasarımı v2 ekseni).

build_features.py ile AYNI 10 özellik ve aynı kurallar; tek fark birim:
  IP ekseni   : (ip_address, 1 dakika)
  Kullanıcı ek: (user_id,    1 dakika)   <- yalnızca kimlik doğrulanmış olaylar

Kimliği olmayan olaylar (anonim istekler ve giriş denemeleri) bu eksende yoktur:
kullanıcı kim olduğu doğrulanmadan bilinemez.
"""
import argparse, csv, os
from collections import defaultdict
from build_features import FEATURES, compute_features, minute_key


def convert(src, dst):
    groups = defaultdict(list)
    anon = 0
    with open(src, newline="", encoding="utf-8") as f:
        for e in csv.DictReader(f):
            if int(e["status_code"]) == 429:
                continue
            uid = (e.get("user_id") or "").strip()
            if not uid:
                anon += 1
                continue
            groups[(uid, minute_key(e["occurred_at"]))].append(e)

    rows = []
    for (uid, minute), ev in groups.items():
        if len(ev) < 2:
            continue
        r = {"user_id": uid, "minute": minute}
        r.update(compute_features(ev))
        r["label"], r["profile"] = ev[0]["label"], ev[0]["profile"]
        rows.append(r)
    rows.sort(key=lambda r: (r["minute"], r["user_id"]))
    cols = ["user_id", "minute"] + FEATURES + ["label", "profile"]
    with open(dst, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    print(f"{src} -> {dst}: {len(rows)} kullanıcı-dakikası (anonim atlanan olay: {anon})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="data")
    a = ap.parse_args()
    convert(os.path.join(a.dir, "normal_events.csv"), os.path.join(a.dir, "features_user_normal.csv"))
    convert(os.path.join(a.dir, "attack_events.csv"), os.path.join(a.dir, "features_user_attack.csv"))


if __name__ == "__main__":
    main()
