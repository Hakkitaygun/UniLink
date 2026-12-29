#!/usr/bin/env python3
"""UniLink sentetik güvenlik olayı üreticisi - ADIM 2: SALDIRI profilleri.

generate_normal.py ile aynı klasörde durmalı (ondan yardımcıları içe aktarır).
Çıktı: security_events sütunları + label (saldırı tipi) + profile (varyasyon).
Kullanım:  python generate_attacks.py --seed 7 --out data/attack_events.csv
NOT: 429 olayı üretilmez (özelliklerin dışında tutuluyor). path_pattern değerleri,
düzelttiğimiz SecurityEventFilter davranışıyla uyumludur:
  anonim bilinmeyen yol -> /api/**, kimlikli bilinmeyen yol -> /**, admin -> /api/admin/**
"""
import argparse, csv, os, random, uuid
from datetime import datetime, timedelta, timezone
from generate_normal import (Client, make_event, browse_pick, browse_status, COLUMNS,
                             DETAIL, FEED, APPLY, MINE)

V3 = False          # yeni varyantlar yalnızca --v3 ile üretilir (eski dosya korunur)

ATTACK_UAS = ["python-requests/2.31.0", "curl/8.4.0", "Go-http-client/1.1", "sqlmap-like-scanner/1.0"]

def pick_ua(rnd, c):
    # saldırganların bir kısmı tarayıcı kimliğini taklit eder
    return c.ua if rnd.random() < 0.3 else rnd.choice(ATTACK_UAS)

def ev(rnd, c, ts, label, variant, method, path, status, etype="REQUEST", anon=False, login=False):
    e = make_event(rnd, ts, c, method, path, status, etype, anon=anon, login=login)
    e["label"], e["profile"] = label, variant
    return e

def blend(rnd, c, label, variant, t, lo, hi):
    """Saldırganın normal görünmek için yaptığı meşru istekler (200)."""
    out = []
    for _ in range(rnd.randint(lo, hi)):
        m, p = browse_pick(rnd)
        out.append(ev(rnd, c, t(), label, variant, m, p, 200))
    return out

# ---- varyasyon üreticileri: (rnd, c, t) -> olay listesi (bir dakika) ----
def brute_loud(rnd, c, t, label="brute_force", variant="loud"):
    out = []
    for _ in range(rnd.randint(10, 60)):
        c.email = rnd.choice(c.targets)
        out.append(ev(rnd, c, t(), label, variant, "POST", "/api/auth/login", 401, "LOGIN_FAILURE", login=True))
    return out

def brute_stealth(rnd, c, t):
    out = []
    for _ in range(rnd.randint(2, 3)):
        c.email = rnd.choice(c.targets)
        out.append(ev(rnd, c, t(), "brute_force", "stealth", "POST", "/api/auth/login", 401, "LOGIN_FAILURE", login=True))
    return out

def stuffing(rnd, c, t):
    out = []
    for _ in range(rnd.randint(5, 30)):
        c.email = f"leak{rnd.randint(0, 10**6)}@uni.edu.tr"          # her denemede farklı hesap
        if rnd.random() < 0.03:
            out.append(ev(rnd, c, t(), "brute_force", "stuffing", "POST", "/api/auth/login", 200, "LOGIN_SUCCESS", login=True))
        else:
            out.append(ev(rnd, c, t(), "brute_force", "stuffing", "POST", "/api/auth/login", 401, "LOGIN_FAILURE", login=True))
    return out

def idor_auth(rnd, c, t):
    return [ev(rnd, c, t(), "idor", "auth", DETAIL[0], DETAIL[1], 200 if rnd.random() < 0.05 else 404)
            for _ in range(rnd.randint(20, 100))]

def idor_anon(rnd, c, t):
    return [ev(rnd, c, t(), "idor", "anon", "GET", "/api/postings/**", 401, "ACCESS_DENIED", anon=True)
            for _ in range(rnd.randint(20, 100))]

def idor_stealth(rnd, c, t):
    out = [ev(rnd, c, t(), "idor", "stealth", DETAIL[0], DETAIL[1], 404) for _ in range(rnd.randint(3, 4))]
    return out + blend(rnd, c, "idor", "stealth", t, 3, 8)

def scan_auth(rnd, c, t):
    return [ev(rnd, c, t(), "scan", "auth", "GET", "/**", 404) for _ in range(rnd.randint(20, 80))]

def scan_anon(rnd, c, t):
    return [ev(rnd, c, t(), "scan", "anon", "GET", "/api/**", 401, "ACCESS_DENIED", anon=True)
            for _ in range(rnd.randint(20, 80))]

def admin_anon(rnd, c, t):
    return [ev(rnd, c, t(), "admin_probe", "anon", "GET", "/api/admin/**", 401, "ACCESS_DENIED", anon=True)
            for _ in range(rnd.randint(3, 30))]

def admin_user(rnd, c, t):
    return [ev(rnd, c, t(), "admin_probe", "user", "GET", "/api/admin/**", 403, "ACCESS_DENIED")
            for _ in range(rnd.randint(3, 30))]

def admin_stealth(rnd, c, t):
    out = [ev(rnd, c, t(), "admin_probe", "stealth", "GET", "/api/admin/**", 403, "ACCESS_DENIED")
           for _ in range(rnd.randint(1, 2))]
    return out + blend(rnd, c, "admin_probe", "stealth", t, 2, 6)

def idor_rotating(rnd, c, t):
    """A1: oturum açmış, yavaş yoklayan, birkaç dakikada bir IP değiştiren saldırgan.

    Kimlik (user_id) sabit kalır, IP değişir: kullanıcı bazlı kimliğin yakalamak için
    var olduğu durum. VPN veya proxy havuzu kullanan saldırganı temsil eder.
    """
    if not hasattr(c, "rot_ips"):
        c.rot_ips = [f"203.0.{rnd.randint(0, 255)}.{rnd.randint(1, 250)}"
                     for _ in range(rnd.randint(3, 6))]
        c.rot_i = 0
    if rnd.random() < 0.40:                      # ortalama 2-3 dakikada bir IP değişir
        c.rot_i = (c.rot_i + 1) % len(c.rot_ips)
    c.ip = c.rot_ips[c.rot_i]
    out = [ev(rnd, c, t(), "idor", "rotating", DETAIL[0], DETAIL[1], 404)
           for _ in range(rnd.randint(3, 4))]
    return out + blend(rnd, c, "idor", "rotating", t, 3, 8)


def stuffing_farm(rnd, c, t):
    """A2: tek IP, çok sayıda hesap; hesap başına çok az istek.

    Toplam IP seviyesinde görünür (yüksek istek sayısı ve yazma oranı), hesap
    seviyesinde neredeyse görünmez. Kullanıcı bazlı kimliğin KAYBETTİĞİ durum.
    """
    if not hasattr(c, "farm_users"):
        c.farm_users = [str(uuid.UUID(int=rnd.getrandbits(128), version=4))
                        for _ in range(rnd.randint(20, 40))]
    gercek = c.user_id
    out = []
    for _ in range(rnd.randint(10, 20)):
        c.user_id = rnd.choice(c.farm_users)     # her istek başka bir hesaptan
        r = rnd.random()
        if r < 0.70:
            m, path, st = APPLY[0], APPLY[1], (409 if rnd.random() < 0.15 else 201)
        elif r < 0.85:
            m, path, st = MINE[0], MINE[1], 200
        else:
            m, path = browse_pick(rnd)
            st = browse_status(rnd, m, path)
        out.append(ev(rnd, c, t(), "stuffing", "farm", m, path, st))
    c.user_id = gercek
    return out


def scraper(rnd, c, t):
    out = []
    for _ in range(rnd.randint(60, 200)):
        m, p = (FEED if rnd.random() < 0.05 else DETAIL)
        out.append(ev(rnd, c, t(), "scraper", "fast", m, p, 200))
    return out

# (variant_name, attackers, min_minutes, max_minutes, fn, needs_targets)
VARIANTS = [
    ("brute_loud", 25, 3, 10, brute_loud),
    ("brute_stealth", 25, 8, 25, brute_stealth),
    ("stuffing", 20, 3, 10, stuffing),
    ("idor_auth", 25, 2, 8, idor_auth),
    ("idor_anon", 15, 2, 8, idor_anon),
    ("idor_stealth", 25, 10, 30, idor_stealth),
    ("scan_auth", 15, 2, 8, scan_auth),
    ("scan_anon", 15, 2, 8, scan_anon),
    ("admin_anon", 20, 2, 8, admin_anon),
    ("admin_user", 15, 2, 8, admin_user),
    ("admin_stealth", 15, 8, 20, admin_stealth),
    ("scraper", 20, 5, 20, scraper),
]

# v3 ile eklenen senaryolar (deney tasarımı A1 ve A2)
VARIANTS_V3 = [
    ("idor_rotating", 25, 10, 30, idor_rotating),
    ("stuffing_farm", 20, 3, 12, stuffing_farm),
]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--scale", type=float, default=1.0, help="saldırgan sayısı çarpanı")
    ap.add_argument("--out", default="data/attack_events.csv")
    ap.add_argument("--v3", action="store_true", help="A1 ve A2 senaryolarını da üret")
    a = ap.parse_args()
    global V3
    V3 = a.v3
    rnd = random.Random(a.seed)
    start = datetime(2026, 11, 1, 6, 0, tzinfo=timezone.utc)
    rows, attacker_minutes, idx = [], 0, 0
    for name, n_attackers, lo, hi, fn in (VARIANTS + VARIANTS_V3 if V3 else VARIANTS):
        for _ in range(max(1, int(n_attackers * a.scale))):
            c = Client(rnd, name, 1000 + idx)
            c.ip = f"198.51.{idx // 250}.{idx % 250 + 1}"
            c.ua = pick_ua(rnd, c)
            c.targets = [f"victim{rnd.randint(1, 50)}@uni.edu.tr" for _ in range(rnd.randint(1, 3))]
            idx += 1
            length = rnd.randint(lo, hi)
            offset = rnd.randint(0, 24 * 60 - length)
            for k in range(length):
                ms = start + timedelta(minutes=offset + k)
                t = lambda ms=ms: ms + timedelta(seconds=rnd.uniform(0, 59.9))
                rows.extend(fn(rnd, c, t))
                attacker_minutes += 1
    rows.sort(key=lambda e: e["occurred_at"])
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS); w.writeheader(); w.writerows(rows)
    print(f"{len(rows)} olay, {attacker_minutes} saldırgan-dakikası, {idx} saldırgan -> {a.out}")

if __name__ == "__main__":
    main()