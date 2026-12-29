#!/usr/bin/env python3
"""UniLink sentetik güvenlik olayı üreticisi - ADIM 1: yalnızca NORMAL profiller.

Çıktı: security_events tablosuyla aynı sütunlar + label + profile.
Kullanım:  python generate_normal.py --clients 450 --seed 42 --out data/normal_events.csv
--v2: daha zor normal davranış (meşru 403, 2-3 yazım hatalı giriş, yoğun gezinme, kampüs NAT ortak IP).
Yalnızca standart kütüphane kullanır (pip kurulumu gerekmez).
NOT: Dağılım parametreleri varsayımdır; raporda sınırlılık olarak belirtilecek.
"""
import argparse, csv, hashlib, os, random, uuid
from datetime import datetime, timedelta, timezone

COLUMNS = ["id", "occurred_at", "event_type", "user_id", "ip_address", "http_method",
           "path_pattern", "status_code", "duration_ms", "user_agent",
           "login_identifier_hash", "label", "profile"]

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) Safari/605.1.15",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) Mobile/15E148",
]

# Yol şablonları: projedeki gerçek controller yolları (IntelliJ Endpoints'ten).
# path_pattern tablosundaki değerle birebir aynı olmalı (DB'de kontrol et).
FEED = ("GET", "/api/postings")
DETAIL = ("GET", "/api/postings/{id}")
SAVED = ("GET", "/api/saved-postings")
ME = ("GET", "/api/users/me")
MY_POSTINGS = ("GET", "/api/users/me/postings")
APPLY = ("POST", "/api/postings/{postingId}/applications")
CREATE_POSTING = ("POST", "/api/postings")
ACCEPT = ("POST", "/api/applications/{applicationId}/accept")
REJECT = ("POST", "/api/applications/{applicationId}/reject")
MINE = ("GET", "/api/applications/mine")
PENDING = ("GET", "/api/applications/incoming/pending-count")
TECHS = ("GET", "/api/technologies")
SAVE = ("PUT", "/api/saved-postings/{postingId}")

V2 = False
V3 = False
NAT_IPS = [f"10.20.0.{i}" for i in range(1, 7)]   # v2: kampüs NAT/eduroam ortak IP'leri
NAT_IPS_V3 = [f"10.20.0.{i}" for i in range(1, 5)]        # v3: daha az IP, daha kalabalık
MOBIL_IPS = [f"10.60.{i // 250}.{i % 250 + 1}" for i in range(400)]   # v3: mobil veri havuzu
ADMIN_RISKY = ("GET", "/api/admin/security/risky-clients")
ADMIN_SUMMARY = ("GET", "/api/admin/security/summary")

def sha(s): return hashlib.sha256(s.encode()).hexdigest()

class Client:
    def __init__(self, rnd, profile, idx):
        self.profile = profile
        self.user_id = str(uuid.UUID(int=rnd.getrandbits(128), version=4))
        self.ip = f"192.168.{idx // 250}.{idx % 250 + 1}" if rnd.random() < 0.9 else f"2001:db8::{idx:x}"
        if V3:
            if rnd.random() < 0.35:                         # v3: %35 istemci ortak IP arkasında
                self.ip = rnd.choice(NAT_IPS_V3)
        elif V2 and rnd.random() < 0.12:                    # v2: %12 istemci ortak IP arkasında
            self.ip = rnd.choice(NAT_IPS)
        self.ips = [self.ip]            # dolaşım planı; tek elemanlıysa IP sabit
        self.switch_at = []             # oturumun kaçıncı dakikasında IP değişiyor
        self.ua = rnd.choice(USER_AGENTS)
        self.email = f"user{idx}@uni.edu.tr"

def setup_roaming(rnd, c, session_len):
    """N1: istemcilerin ~%15'i oturum ortasında IP değiştirir (kampüs wi-fi <-> mobil veri)."""
    if not V3 or session_len < 6 or rnd.random() >= 0.15:
        return
    kac = 1 if rnd.random() < 0.75 else 2
    noktalar = sorted(rnd.sample(range(2, session_len - 1), min(kac, session_len - 3)))
    for _ in noktalar:
        c.ips.append(rnd.choice(MOBIL_IPS))
    c.switch_at = noktalar


def ip_for(c, k):
    """Oturumun k'nci dakikasında istemcinin IP'si."""
    i = sum(1 for nokta in c.switch_at if k >= nokta)
    return c.ips[min(i, len(c.ips) - 1)]


def browse_pick(rnd):
    r = rnd.random()
    if r < 0.40: return FEED
    if r < 0.80: return DETAIL
    if r < 0.90: return SAVED
    if r < 0.95: return TECHS
    return ME

def make_event(rnd, ts, c, method, path, status, etype="REQUEST", anon=False, login=False):
    return {
        "id": str(uuid.UUID(int=rnd.getrandbits(128), version=4)),
        "occurred_at": ts.isoformat(),
        "event_type": etype,
        "user_id": "" if (anon or login) else c.user_id,
        "ip_address": c.ip, "http_method": method, "path_pattern": path,
        "status_code": status,
        "duration_ms": max(3, int(rnd.lognormvariate(3.4, 0.6))),
        "user_agent": c.ua,
        "login_identifier_hash": sha(c.email) if login else "",
        "label": "normal", "profile": c.profile,
    }

def browse_status(rnd, method, path):
    if path == DETAIL[1] and method == "GET" and rnd.random() < 0.02: return 404
    if method == "POST": return 201
    if method == "PUT": return 204
    return 200

def gen_minute(rnd, c, minute_start, first_minute):
    ev, p = [], c.profile
    def t(): return minute_start + timedelta(seconds=rnd.uniform(0, 59.9))

    if first_minute and p == "login_user":
        typos = 1 if rnd.random() < 0.15 else 0
        if V2:                                                  # 2-3 deneme yanılma da meşru
            r0 = rnd.random()
            typos = 3 if r0 < 0.04 else 2 if r0 < 0.12 else 1 if r0 < 0.30 else 0
        for _ in range(typos):
            ev.append(make_event(rnd, t(), c, "POST", "/api/auth/login", 401, "LOGIN_FAILURE", login=True))
        ev.append(make_event(rnd, t(), c, "POST", "/api/auth/login", 200, "LOGIN_SUCCESS", login=True))

    if p == "admin":                                          # N3: meşru yönetici oturumu
        for _ in range(rnd.randint(10, 14)):                  # panel ~5 sn'de bir yokluyor
            ev.append(make_event(rnd, t(), c, ADMIN_RISKY[0], ADMIN_RISKY[1], 200))
        for _ in range(rnd.randint(1, 3)):
            ev.append(make_event(rnd, t(), c, ADMIN_SUMMARY[0], ADMIN_SUMMARY[1], 200))
        for _ in range(rnd.randint(0, 4)):                    # arada normal gezinme
            m, path = browse_pick(rnd)
            ev.append(make_event(rnd, t(), c, m, path, browse_status(rnd, m, path)))
        return ev

    if p in ("browser", "login_user", "token_expiry"):
        n = rnd.randint(2, 10)
    elif p == "applicant":
        n = rnd.randint(5, 15)
    elif p == "owner":
        n = rnd.randint(3, 12)
    elif p == "busy_browser":                                 # v2: hızlı kaydıran yoğun kullanıcı
        n = rnd.randint(25, 55) if rnd.random() < 0.35 else rnd.randint(8, 20)
    else:  # burst_ui
        n = rnd.randint(20, 30) if rnd.random() < 0.10 else rnd.randint(2, 8)

    for _ in range(n):
        r = rnd.random()
        if p == "applicant" and r < 0.20: m, path = APPLY
        elif p == "applicant" and r < 0.28: m, path = SAVE
        elif p == "applicant" and r < 0.36: m, path = MINE
        elif p == "owner" and r < 0.20: m, path = rnd.choice([CREATE_POSTING, ACCEPT, ACCEPT, REJECT])
        elif p == "owner" and r < 0.55: m, path = MY_POSTINGS
        else: m, path = browse_pick(rnd)
        st = browse_status(rnd, m, path)
        if V2 and path == DETAIL[1] and m == "GET" and rnd.random() < 0.05: st = 404   # bayat bağlantı
        etype = "REQUEST"
        if V2 and p in ("owner", "applicant") and path in (ACCEPT[1], REJECT[1], APPLY[1]) and rnd.random() < 0.06:
            st, etype = 403, "ACCESS_DENIED"                  # meşru yetki hatası (kendi ilanına başvuru vb.)
        if m == "POST" and path == APPLY[1] and rnd.random() < 0.03 and st != 403: st = 409   # çift başvuru
        ev.append(make_event(rnd, t(), c, m, path, st, etype))

    if p != "login_user" or not first_minute:                      # arayüz rozeti için periyodik sorgu
        for _ in range(rnd.choice([0, 1, 1, 2])):
            ev.append(make_event(rnd, t(), c, PENDING[0], PENDING[1], 200))

    if p == "token_expiry" and rnd.random() < 0.05:                 # access token süresi doldu
        for _ in range(rnd.randint(1, 3)):
            m, path = browse_pick(rnd)
            ev.append(make_event(rnd, t(), c, m, path, 401, "ACCESS_DENIED", anon=True))
        ev.append(make_event(rnd, t(), c, "POST", "/api/auth/refresh", 200, anon=True))
    return ev

PROFILE_WEIGHTS = [("browser", .35), ("applicant", .25), ("owner", .15),
                   ("login_user", .10), ("burst_ui", .10), ("token_expiry", .05)]

PROFILE_WEIGHTS_V2 = [("browser", .28), ("applicant", .22), ("owner", .14), ("login_user", .12),
                      ("burst_ui", .10), ("token_expiry", .04), ("busy_browser", .10)]

# v3: v2 ile aynı, browser payından 0.01 alınıp meşru yönetici profiline verildi
PROFILE_WEIGHTS_V3 = [("browser", .27), ("applicant", .22), ("owner", .14), ("login_user", .12),
                      ("burst_ui", .10), ("token_expiry", .04), ("busy_browser", .10), ("admin", .01)]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clients", type=int, default=450)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="data/normal_events.csv")
    ap.add_argument("--v2", action="store_true", help="daha zor normal davranış")
    ap.add_argument("--v3", action="store_true",
                    help="v2 + dolaşan kullanıcı (N1), kalabalık NAT (N2), meşru yönetici (N3)")
    a = ap.parse_args()
    global V2, V3
    V3 = a.v3
    V2 = a.v2 or a.v3          # v3, v2'nin üzerine kurulur
    rnd = random.Random(a.seed)
    start = datetime(2026, 11, 1, 6, 0, tzinfo=timezone.utc)
    if V3:
        names, weights = zip(*PROFILE_WEIGHTS_V3)
    elif V2:
        names, weights = zip(*PROFILE_WEIGHTS_V2)
    else:
        names, weights = zip(*PROFILE_WEIGHTS)
    rows, client_minutes = [], 0
    for i in range(a.clients):
        c = Client(rnd, rnd.choices(names, weights)[0], i)
        session_len = rnd.randint(15, 90)                       # aktif dakika sayısı
        if V3 and c.ip in NAT_IPS_V3:
            # N2: kampüs IP'leri ders saatlerinde yoğunlaşır, aynı anda çok kullanıcı olur
            blok = rnd.choice([9, 11, 13, 15, 17])
            offset = blok * 60 + rnd.randint(0, 120 - min(session_len, 119))
        else:
            offset = rnd.randint(0, 24 * 60 - session_len)      # günün bir yerinde
        setup_roaming(rnd, c, session_len)
        for k in range(session_len):
            ms = start + timedelta(minutes=offset + k)
            if V3:
                c.ip = ip_for(c, k)
            rows.extend(gen_minute(rnd, c, ms, k == 0))
            client_minutes += 1
    rows.sort(key=lambda e: e["occurred_at"])
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS); w.writeheader(); w.writerows(rows)
    print(f"{len(rows)} olay, {client_minutes} istemci-dakikası, {a.clients} istemci -> {a.out}")

if __name__ == "__main__":
    main()