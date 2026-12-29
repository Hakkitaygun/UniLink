#!/usr/bin/env python3
"""Deney: IP ekseni ile kullanıcı ekseni, AYNI veri kümesinde karşılaştırılır.

Yöntem train_model.py ile aynı: yalnızca normal veriyle eğitim, kimlik bazında
%60/20/20 bölme, eşik = doğrulama normallerinin %99'luk dilimi, kNN(k=10).

Ölçüm birimi OLAY'dır, kova değil: iki eksenin kovaları farklı olduğu için satır
bazında karşılaştırma yanıltıcı olurdu. Bir saldırı olayı, ait olduğu kova
işaretlendiyse yakalanmış sayılır. Böylece iki eksen ve birleşimleri aynı paydada ölçülür.
"""
import csv, random, sys
from collections import defaultdict
import numpy as np
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

FEATURES = ["req_count", "distinct_paths", "err_4xx_ratio", "c401", "c403", "c404",
            "login_fail_count", "distinct_login_ids", "write_ratio", "admin_path_hits"]
COUNT_COLS = [0, 1, 3, 4, 5, 6, 7, 9]
SEED = 42
D = "data/v3"


def load(path, keycol):
    rows = list(csv.DictReader(open(path, newline="", encoding="utf-8")))
    X = np.array([[float(r[f]) for f in FEATURES] for r in rows])
    X[:, COUNT_COLS] = np.log1p(X[:, COUNT_COLS])
    keys = [(r[keycol], r["minute"]) for r in rows]
    return rows, X, keys


def axis(keycol, fn_norm, fn_atk, ad):
    n_rows, Xn, n_keys = load(f"{D}/{fn_norm}", keycol)
    a_rows, Xa, a_keys = load(f"{D}/{fn_atk}", keycol)

    kimlikler = sorted({r[keycol] for r in n_rows})
    random.Random(SEED).shuffle(kimlikler)
    a, b = int(len(kimlikler) * .6), int(len(kimlikler) * .8)
    tr_k, va_k, te_k = set(kimlikler[:a]), set(kimlikler[a:b]), set(kimlikler[b:])
    tr = [i for i, r in enumerate(n_rows) if r[keycol] in tr_k]
    va = [i for i, r in enumerate(n_rows) if r[keycol] in va_k]
    te = [i for i, r in enumerate(n_rows) if r[keycol] in te_k]

    sc = StandardScaler().fit(Xn[tr])
    knn = NearestNeighbors(n_neighbors=10).fit(sc.transform(Xn[tr]))
    score = lambda X: knn.kneighbors(sc.transform(X))[0].mean(axis=1)
    thr = float(np.percentile(score(Xn[va]), 99))

    isaretli = set()
    for keys, X in ((a_keys, Xa), ([n_keys[i] for i in te], Xn[te])):
        s = score(X)
        for k, v in zip(keys, s):
            if v >= thr:
                isaretli.add(k)
    print(f"{ad}: egitim={len(tr)} dogrulama={len(va)} test-normal={len(te)} "
          f"saldiri={len(a_rows)} esik={thr:.3f}")
    return isaretli, te_k


ip_flag, ip_test = axis("ip_address", "features_normal.csv", "features_attack.csv", "IP ekseni      ")
us_flag, us_test = axis("user_id", "features_user_normal.csv", "features_user_attack.csv", "Kullanici ekseni")

# ---- olay seviyesinde degerlendirme ----
tot = defaultdict(int); cip = defaultdict(int); cus = defaultdict(int); cun = defaultdict(int)
for r in csv.DictReader(open(f"{D}/bridge_attack.csv", newline="", encoding="utf-8")):
    v, n = r["variant"], int(r["n"])
    i = (r["ip"], r["minute"]) in ip_flag
    u = bool(r["user"]) and (r["user"], r["minute"]) in us_flag
    tot[v] += n; cip[v] += n * i; cus[v] += n * u; cun[v] += n * (i or u)

print(f"\n{'varyant':24s} {'olay':>7s} {'IP':>7s} {'KULL':>7s} {'BIRLESIK':>9s}")
print("-" * 60)
for v in sorted(tot):
    print(f"{v:24s} {tot[v]:7d} {cip[v]/tot[v]:7.3f} {cus[v]/tot[v]:7.3f} {cun[v]/tot[v]:9.3f}")
T = sum(tot.values())
print("-" * 60)
print(f"{'TUM SALDIRILAR':24s} {T:7d} {sum(cip.values())/T:7.3f} "
      f"{sum(cus.values())/T:7.3f} {sum(cun.values())/T:9.3f}")

# ---- yanlis pozitif (yalnizca ilgili eksenin test kimlikleri) ----
fp = {"ip": [0, 0], "us": [0, 0]}
for r in csv.DictReader(open(f"{D}/bridge_normal.csv", newline="", encoding="utf-8")):
    n = int(r["n"])
    if r["ip"] in ip_test:
        fp["ip"][1] += n; fp["ip"][0] += n * ((r["ip"], r["minute"]) in ip_flag)
    if r["user"] and r["user"] in us_test:
        fp["us"][1] += n; fp["us"][0] += n * ((r["user"], r["minute"]) in us_flag)
print(f"\nYanlis pozitif (olay, test kimlikleri):")
print(f"  IP ekseni       : {fp['ip'][0]/fp['ip'][1]:.4f}  ({fp['ip'][0]}/{fp['ip'][1]})")
print(f"  Kullanici ekseni: {fp['us'][0]/fp['us'][1]:.4f}  ({fp['us'][0]}/{fp['us'][1]})")
