#!/usr/bin/env python3
"""v3 veri kümesinde KURAL / ML-IP / ML-KULLANICI / HİBRİT karşılaştırması.

compare_layers.py'den iki farkı var:
  1) Kurallar motorun gerçek kimlik semantiğiyle oynatılır: FAILED_LOGIN her zaman ip'ye,
     diğer üç kural actor'a (oturum açmışsa user, değilse ip) yazar.
  2) Ölçüm birimi OLAY'dır; iki ML ekseninin kovaları farklı olduğu için satır bazında
     karşılaştırma adil olmazdı.
"""
import csv, random
from collections import defaultdict, deque
from datetime import datetime
import numpy as np
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

D = "data/v3"
SEED = 42
FEATURES = ["req_count", "distinct_paths", "err_4xx_ratio", "c401", "c403", "c404",
            "login_fail_count", "distinct_login_ids", "write_ratio", "admin_path_hits"]
COUNT_COLS = [0, 1, 3, 4, 5, 6, 7, 9]
RULES = {"failed_login": (600, 5), "rate": (10, 100), "probing": (60, 5), "admin_probe": (600, 3)}


def replay_rules():
    evs = []
    for p in (f"{D}/normal_events.csv", f"{D}/attack_events.csv"):
        for e in csv.DictReader(open(p, newline="", encoding="utf-8")):
            st = int(e["status_code"])
            if st == 429:
                continue
            uid = (e["user_id"] or "").strip()
            evs.append((e["occurred_at"], e["ip_address"], uid, st,
                        e["event_type"], e["path_pattern"]))
    evs.sort()
    win = {k: defaultdict(deque) for k in RULES}
    fired = defaultdict(set)
    for ts, ip, uid, st, et, path in evs:
        t = datetime.fromisoformat(ts).timestamp()
        minute = ts[:16]
        ipk = "ip:" + ip
        actor = ("user:" + uid) if uid else ipk
        uyelik = {
            "failed_login": (et == "LOGIN_FAILURE", ipk),           # motor: her zaman ip
            "rate":         (True, actor),
            "probing":      (st in (403, 404), actor),
            "admin_probe":  (path.startswith("/api/admin") and st in (401, 403, 404), actor),
        }
        for name, (wsec, thr) in RULES.items():
            uye, key = uyelik[name]
            dq = win[name][key]
            if uye:
                dq.append(t)
            while dq and t - dq[0] > wsec:
                dq.popleft()
            if uye and len(dq) >= thr:
                fired[(key, minute)].add(name)
    return fired


def axis(keycol, fn_norm, fn_atk):
    def load(p):
        rows = list(csv.DictReader(open(p, newline="", encoding="utf-8")))
        X = np.array([[float(r[f]) for f in FEATURES] for r in rows])
        X[:, COUNT_COLS] = np.log1p(X[:, COUNT_COLS])
        return rows, X
    n_rows, Xn = load(f"{D}/{fn_norm}")
    a_rows, Xa = load(f"{D}/{fn_atk}")
    ks = sorted({r[keycol] for r in n_rows})
    random.Random(SEED).shuffle(ks)
    a, b = int(len(ks) * .6), int(len(ks) * .8)
    trk, vak, tek = set(ks[:a]), set(ks[a:b]), set(ks[b:])
    tr = [i for i, r in enumerate(n_rows) if r[keycol] in trk]
    va = [i for i, r in enumerate(n_rows) if r[keycol] in vak]
    te = [i for i, r in enumerate(n_rows) if r[keycol] in tek]
    sc = StandardScaler().fit(Xn[tr])
    knn = NearestNeighbors(n_neighbors=10).fit(sc.transform(Xn[tr]))
    sco = lambda X: knn.kneighbors(sc.transform(X))[0].mean(axis=1)
    thr = float(np.percentile(sco(Xn[va]), 99))
    flag = set()
    for rows, X in ((a_rows, Xa), ([n_rows[i] for i in te], Xn[te])):
        for r, v in zip(rows, sco(X)):
            if v >= thr:
                flag.add((r[keycol], r["minute"]))
    return flag, tek


fired = replay_rules()
ipf, ipte = axis("ip_address", "features_normal.csv", "features_attack.csv")
usf, uste = axis("user_id", "features_user_normal.csv", "features_user_attack.csv")


def katmanlar(ip, user, minute):
    actor = ("user:" + user) if user else ("ip:" + ip)
    kural = bool(fired.get(("ip:" + ip, minute))) or bool(fired.get((actor, minute)))
    mi = (ip, minute) in ipf
    mu = bool(user) and (user, minute) in usf
    return kural, mi, mu, (mi or mu), (kural or mi or mu)


# Sutunlar: 0=olay, 1=kural, 2=ML-IP, 3=ML-KUL, 4=ML birlesik (iki eksen), 5=hibrit.
# ML birlesik = canli sistemde fiilen calisan ML katmani: iki eksenden biri isaretlerse yakalanmis.
BASLIK = ["olay", "KURAL", "ML-IP", "ML-KUL", "ML-HEP", "HIBRIT"]


def satir(ad, a):
    return f"{ad:24s} {a[0]:7d} " + " ".join(f"{a[i]/a[0]:7.3f}" for i in range(1, 6))


tot = defaultdict(lambda: [0] * 6)
for r in csv.DictReader(open(f"{D}/bridge_attack.csv", newline="", encoding="utf-8")):
    n = int(r["n"]); k, mi, mu, mh, h = katmanlar(r["ip"], r["user"], r["minute"])
    a = tot[r["variant"]]
    a[0] += n
    for i, v in enumerate((k, mi, mu, mh, h), start=1):
        a[i] += n * v

print(f"{'varyant':24s} " + " ".join(f"{b:>7s}" for b in BASLIK))
print("-" * 74)
T = [0] * 6
for v in sorted(tot):
    a = tot[v]
    for i in range(6):
        T[i] += a[i]
    print(satir(v, a))
print("-" * 74)
print(satir("TUM SALDIRILAR", T))

F = [0] * 6
for r in csv.DictReader(open(f"{D}/bridge_normal.csv", newline="", encoding="utf-8")):
    if not (r["ip"] in ipte and r["user"] and r["user"] in uste):
        continue
    n = int(r["n"]); k, mi, mu, mh, h = katmanlar(r["ip"], r["user"], r["minute"])
    F[0] += n
    for i, v in enumerate((k, mi, mu, mh, h), start=1):
        F[i] += n * v
print()
print(satir("NORMAL (yanlis pozitif)", F) + "   (her iki eksende de test kimligi)")
