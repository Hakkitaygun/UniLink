#!/usr/bin/env python3
"""UniLink ML - iki eksenli model egitimi (IP ekseni + kullanici ekseni).

train_model.py ile ayni yontem: YALNIZCA normal veriyle egitim, kimlik bazinda
%60/20/20 bolme (ayni kimligin satirlari tek kumede -> sizinti yok), esik =
dogrulama normallerinin %99'luk dilimi, kNN(k=10).

Fark: ayni yontem iki kez, iki farkli kimlik ekseninde calistirilir.
  IP ekseni       -> models/knn_ip.joblib    (kova: ip:<adres>)
  Kullanici ekseni-> models/knn_user.joblib  (kova: user:<uuid>)

v1 modeline (models/knn_model.joblib) dokunulmaz; geri donus her zaman mumkun.

Kullanim:  python train_two_axes.py [--data data/v3] [--out models]
"""
import argparse, csv, json, os, random
from collections import defaultdict
import numpy as np
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, precision_score, recall_score, f1_score
import joblib

FEATURES = ["req_count", "distinct_paths", "err_4xx_ratio", "c401", "c403", "c404",
            "login_fail_count", "distinct_login_ids", "write_ratio", "admin_path_hits"]
COUNT_COLS = [0, 1, 3, 4, 5, 6, 7, 9]
SEED = 42
K = 10


def load(path):
    rows = list(csv.DictReader(open(path, newline="", encoding="utf-8")))
    X = np.array([[float(r[f]) for f in FEATURES] for r in rows])
    X[:, COUNT_COLS] = np.log1p(X[:, COUNT_COLS])
    return rows, X


def split(rows, keycol):
    ks = sorted({r[keycol] for r in rows})
    random.Random(SEED).shuffle(ks)
    a, b = int(len(ks) * .6), int(len(ks) * .8)
    g = {"tr": set(ks[:a]), "va": set(ks[a:b]), "te": set(ks[b:])}
    return tuple([i for i, r in enumerate(rows) if r[keycol] in g[k]] for k in ("tr", "va", "te"))


def egit(ad, keycol, norm_csv, atk_csv, data_dir):
    n_rows, Xn = load(os.path.join(data_dir, norm_csv))
    a_rows, Xa = load(os.path.join(data_dir, atk_csv))
    tr, va, te = split(n_rows, keycol)

    sc = StandardScaler().fit(Xn[tr])
    nn = NearestNeighbors(n_neighbors=K).fit(sc.transform(Xn[tr]))
    puan = lambda X: nn.kneighbors(sc.transform(X))[0].mean(axis=1)

    d_va = puan(Xn[va])
    thr = float(np.percentile(d_va, 99))
    d50 = float(np.percentile(d_va, 50))
    scale = max(thr - d50, 1e-9)

    X_test = np.vstack([Xn[te], Xa])
    y = np.concatenate([np.zeros(len(te)), np.ones(len(a_rows))])
    s = puan(X_test)
    pred = (s >= thr).astype(int)
    etiket = [f"normal/{n_rows[i]['profile']}" for i in te] + [f"{r['label']}/{r['profile']}" for r in a_rows]

    print(f"\n=== {ad} ({keycol}) ===")
    print(f"Egitim {len(tr)} | Dogrulama {len(va)} | Test normal {len(te)} | Test saldiri {len(a_rows)}")
    print(f"Esik(d)={thr:.4f}  d50={d50:.4f}  scale={scale:.4f}")
    print(f"ROC-AUC {roc_auc_score(y, s):.4f} | Precision {precision_score(y, pred):.4f} "
          f"| Recall {recall_score(y, pred):.4f} | F1 {f1_score(y, pred):.4f}")
    print(f"Yanlis pozitif (test normal): {pred[y == 0].mean():.4f}")
    per = defaultdict(list)
    for lab, p in zip(etiket, pred):
        per[lab].append(p)
    print("Varyant basina yakalama (satir seviyesinde):")
    for lab in sorted(per):
        if lab.startswith("normal"):
            continue
        print(f"  {lab:28s} {np.mean(per[lab]):.3f}  (n={len(per[lab])})")

    paket = {"scaler": sc, "nn": nn, "k": K, "features": FEATURES,
             "count_cols_log1p": COUNT_COLS, "threshold": thr, "d50": d50,
             "scale": scale, "axis": keycol}
    ozet = {"axis": keycol, "threshold_p99": thr, "d50": d50, "scale": scale,
            "n_train": len(tr), "n_val": len(va), "n_test_normal": len(te),
            "n_test_attack": len(a_rows), "roc_auc": float(roc_auc_score(y, s)),
            "recall": float(recall_score(y, pred)), "precision": float(precision_score(y, pred)),
            "fp_rate": float(pred[y == 0].mean())}
    return paket, ozet


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/v3")
    ap.add_argument("--out", default="models")
    args = ap.parse_args()

    ip_paket, ip_ozet = egit("IP ekseni", "ip_address",
                             "features_normal.csv", "features_attack.csv", args.data)
    us_paket, us_ozet = egit("Kullanici ekseni", "user_id",
                             "features_user_normal.csv", "features_user_attack.csv", args.data)

    os.makedirs(args.out, exist_ok=True)
    joblib.dump(ip_paket, os.path.join(args.out, "knn_ip.joblib"))
    joblib.dump(us_paket, os.path.join(args.out, "knn_user.joblib"))
    json.dump({"deployed_model": "knn", "dataset": args.data, "seed": SEED,
               "features": FEATURES, "count_cols_log1p": COUNT_COLS,
               "ml_score": "clip((d-threshold)/scale,0,1)",
               "ip": ip_ozet, "user": us_ozet},
              open(os.path.join(args.out, "model_meta_v3.json"), "w"), indent=2)
    print(f"\nKaydedildi: {args.out}/knn_ip.joblib, {args.out}/knn_user.joblib, {args.out}/model_meta_v3.json")
    print("v1 modeli (knn_model.joblib) degistirilmedi.")


if __name__ == "__main__":
    main()
