#!/usr/bin/env python3
r"""UniLink ML - FastAPI anomali skorlama servisi (hibrit skorun canlı ML tarafı).

Backend (Java) her (kimlik, dakika) penceresi için 10 özelliği JSON olarak gönderir; bu
servis kaydedilmiş kNN modeliyle ml_score (0-1) döndürür. Hibrit riski Java hesaplar:
    risk = min(100, kuralSkoru + 0.4 * ml_score * 100)
Servis erişilemezse Java yalnızca kural skoruna düşer (fallback) - bu yüzden servis
"durum bilgisiz" ve hızlıdır.

İKİ EKSEN
Aynı yöntemle eğitilmiş iki model yüklenir ve `axis` sorgu parametresiyle seçilir:
    axis=ip   (varsayılan) -> models/knn_ip.joblib    | kova: ip:<adres>
    axis=user              -> models/knn_user.joblib  | kova: user:<uuid>
Eksenler farklı eşiklere sahiptir, çünkü her biri kendi doğrulama dağılımından
kalibre edilir. Varsayılan `ip` olduğu için eksen göndermeyen eski çağrılar
davranış değiştirmeden çalışır.

Özellik hesabını SERVİS DEĞİL Java yapar (canlı security_events'ten); böylece ML yüzeyi
tek bir sözleşmeye (10 sayı) indirgenir.

Çalıştırma (backend\ml içinden):
    python -m pip install fastapi uvicorn
    uvicorn ml_service:app --host 127.0.0.1 --port 8000
Modeller: train_two_axes.py üretir.

Uçlar:
    GET  /health                      -> iki modelin durumu, eşikleri, özellik sırası
    POST /score?axis=ip|user          -> tek pencere skoru
    POST /score/batch?axis=ip|user    -> çoklu pencere (altın test ve toplu işlem için)
"""
import os
from contextlib import asynccontextmanager
from typing import List, Literal
import numpy as np
import joblib
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

# Eksen -> model yolu. Ortam değişkeniyle geçersiz kılınabilir (geri dönüş için).
MODEL_PATHS = {
    "ip":   os.environ.get("UNILINK_ML_MODEL_IP", "models/knn_ip.joblib"),
    "user": os.environ.get("UNILINK_ML_MODEL_USER", "models/knn_user.joblib"),
}
# v3 modelleri yoksa IP ekseni eski tek-eksenli modele düşer: eski bir kopya da çalışır.
LEGACY_IP_PATH = os.environ.get("UNILINK_ML_MODEL", "models/knn_model.joblib")

_models = {}


def _path(axis: str) -> str:
    p = MODEL_PATHS[axis]
    if axis == "ip" and not os.path.exists(p) and os.path.exists(LEGACY_IP_PATH):
        return LEGACY_IP_PATH
    return p


def model(axis: str = "ip"):
    if axis not in MODEL_PATHS:
        raise HTTPException(400, f"Bilinmeyen eksen: {axis}. Geçerli: ip, user")
    if axis not in _models:
        p = _path(axis)
        if not os.path.exists(p):
            raise HTTPException(503, f"Model yok: {p}. Önce train_two_axes.py çalıştır.")
        _models[axis] = joblib.load(p)
    return _models[axis]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Modelleri acilista yukle: ilk /score istegi joblib.load'u beklemesin.

    Java tarafi 800 ms sonra vazgectigi icin, model tembel yuklenirse yeniden
    baslatmadan sonraki ilk ML taramasi kaciyordu.
    (Konsol kodlamasi Windows'ta degisebildigi icin bu satirlar ASCII yazildi.)
    """
    for axis in MODEL_PATHS:
        try:
            m = model(axis)
            print(f"[unilink-ml] Model yuklendi: {axis:4s} <- {_path(axis)} "
                  f"(esik {m['threshold']:.4f})", flush=True)
        except Exception as exc:
            print(f"[unilink-ml] Model YUKLENEMEDI ({axis}): {exc}", flush=True)
    yield


app = FastAPI(title="UniLink ML Scoring", version="2.0", lifespan=lifespan)

Axis = Literal["ip", "user"]


class Features(BaseModel):
    req_count: float = Field(ge=0)
    distinct_paths: float = Field(ge=0)
    err_4xx_ratio: float = Field(ge=0, le=1)
    c401: float = Field(ge=0)
    c403: float = Field(ge=0)
    c404: float = Field(ge=0)
    login_fail_count: float = Field(ge=0)
    distinct_login_ids: float = Field(ge=0)
    write_ratio: float = Field(ge=0, le=1)
    admin_path_hits: float = Field(ge=0)


def score_many(items: List[Features], axis: str):
    m = model(axis)
    order = m["features"]
    X = np.array([[getattr(it, f) for f in order] for it in items], float)
    X[:, m["count_cols_log1p"]] = np.log1p(X[:, m["count_cols_log1p"]])
    dist = m["nn"].kneighbors(m["scaler"].transform(X))[0].mean(axis=1)
    thr, scale = m["threshold"], m["scale"]
    ml = np.clip((dist - thr) / scale, 0.0, 1.0)          # train_two_axes.py ile aynı eşleme
    out = []
    for d, s in zip(dist, ml):
        out.append({
            "axis": axis,
            "ml_score": round(float(s), 4),               # hibritte kullanılan [0,1] skor
            "distance": round(float(d), 4),
            "threshold": round(float(thr), 4),
            "is_anomaly": bool(d >= thr),
            "risk_contribution": round(float(0.4 * s * 100), 2),   # hibride katkı (0-40), bilgi amaçlı
        })
    return out


@app.get("/health")
def health():
    eksenler = {}
    for axis in MODEL_PATHS:
        try:
            m = model(axis)
            eksenler[axis] = {"status": "ok", "path": _path(axis),
                              "threshold": round(float(m["threshold"]), 4),
                              "trained_axis": m.get("axis", "ip_address")}
        except HTTPException as exc:
            eksenler[axis] = {"status": "missing", "path": _path(axis), "detail": exc.detail}
    ip = model("ip")   # eski alanlar: Java açılış log'u bunları okuyor
    return {"status": "ok", "model": "knn", "threshold": round(float(ip["threshold"]), 4),
            "features": ip["features"], "axes": eksenler}


@app.post("/score")
def score(f: Features, axis: Axis = Query("ip")):
    return score_many([f], axis)[0]


@app.post("/score/batch")
def score_batch(items: List[Features], axis: Axis = Query("ip")):
    return score_many(items, axis)
