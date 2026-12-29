#!/usr/bin/env python3
"""UniLink — v3 katman grafikleri.

Veri kaynağı: raporun "Deney sonuçları" tablosu (v3 veri kümesi, PENCERE birimi,
toplam satırı 14 varyantın eşit ağırlıklı ortalaması). Rapordaki sayılarla birebir
aynı olsun diye grafikler bu tablodan üretilir; olay ağırlıklı ölçüm ayrı bir birimdir
ve karıştırılmaz.

Dört katman var ama palet en çok üç kategorik renk güvenli kılıyor; bu yüzden
Şekil 1 tek renkli kategori grafiği, Şekil 2 ve 3 ikişer serili iki ayrı şekildir.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

C_RULE = "#257de0"   # blue
C_ML   = "#f47230"   # orange
C_HYB  = "#00b894"   # aqua
TEXT   = "#191919"
TEXT2  = "#666666"
GRID   = "#e3e3e3"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.edgecolor": GRID,
    "axes.labelcolor": TEXT2,
    "text.color": TEXT,
    "xtick.color": TEXT2,
    "ytick.color": TEXT2,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})

# (varyant, pencere, kural, ml_ip, ml_kullanici | None = kimlik yok, hibrit)
rows = [
    ("admin_probe/anon",     104, 1.000, 1.000, None,  1.000),
    ("admin_probe/stealth",  204, 0.902, 0.701, 1.000, 1.000),
    ("admin_probe/user",      74, 1.000, 1.000, 1.000, 1.000),
    ("brute_force/loud",     144, 1.000, 1.000, None,  1.000),
    ("brute_force/stealth",  431, 0.937, 1.000, None,  1.000),
    ("brute_force/stuffing", 131, 1.000, 1.000, None,  1.000),
    ("idor/anon",             69, 0.000, 1.000, None,  1.000),
    ("idor/auth",            131, 1.000, 1.000, 1.000, 1.000),
    ("idor/rotating",        459, 0.514, 0.495, 0.932, 0.954),
    ("idor/stealth",         491, 0.523, 0.462, 0.923, 0.949),
    ("scan/anon",             70, 0.000, 1.000, None,  1.000),
    ("scan/auth",             80, 1.000, 1.000, 1.000, 1.000),
    ("scraper/fast",         230, 0.000, 0.878, 1.000, 1.000),
    ("stuffing/farm",       1698, 0.000, 0.465, 0.179, 0.559),
]
MEAN = (0.634, 0.857, 0.502, 0.962)      # 14 varyantın eşit ağırlıklı ortalaması
FP   = (0.000, 0.010, 0.004, 0.014)      # her iki eksende de test kimliği olan normal pencereler


def tr(v, d=3):
    return f"{v:.{d}f}".replace(".", ",")


def style_axis(ax, xmax=1.0, pct=False):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.yaxis.grid(False)
    ax.tick_params(length=0)
    ax.set_xlim(0, xmax)
    if pct:
        ax.xaxis.set_major_formatter(
            FuncFormatter(lambda v, _: "%" + f"{v*100:.1f}".replace(".", ",")))
    else:
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"%{v*100:.0f}"))


def ikili(ax, data, series, h=0.30, gap=0.02, fs=9):
    """data: [(etiket, (a, b)), ...]; series: [(ad, renk), (ad, renk)]. None -> 'kimlik yok'."""
    offs = [-(h + gap) / 2, (h + gap) / 2]
    for i, (_, vals) in enumerate(data):
        for off, v, (_, c) in zip(offs, vals, series):
            if v is None:
                ax.text(0.012, i + off, "kimlik yok", va="center", ha="left",
                        fontsize=7.5, color=TEXT2, style="italic")
                continue
            ax.barh(i + off, v, height=h, color=c)
            tam = abs(v - 1.0) < 1e-9
            ax.text(v + 0.012, i + off, tr(v), va="center", ha="left",
                    fontsize=fs, color=(TEXT2 if tam else TEXT),
                    fontweight=("normal" if tam else "bold"))
    ax.set_yticks(range(len(data)), [d[0] for d in data], fontsize=9.5, color=TEXT)
    ax.invert_yaxis()
    style_axis(ax, xmax=1.12)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for _, c in series]
    ax.legend(handles, [a for a, _ in series], loc="lower right", frameon=False,
              fontsize=10, labelcolor=TEXT, ncol=2, bbox_to_anchor=(1.0, -0.085))


# =====================================================================
# ŞEKİL 1 — dört katmanın genel karşılaştırması
# =====================================================================
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 3.9),
                               gridspec_kw={"width_ratios": [1.45, 1]})
katman = ["Kural\n(Java)", "ML — IP\nekseni", "ML — kullanıcı\nekseni", "Hibrit"]
ypos = [3, 2, 1, 0]

ax1.barh(ypos, MEAN, height=0.42, color=C_RULE)
for y, v in zip(ypos, MEAN):
    ax1.text(v + 0.015, y, tr(v), va="center", ha="left",
             fontsize=11, fontweight="bold", color=TEXT)
ax1.set_yticks(ypos, katman, fontsize=9.5, color=TEXT)
style_axis(ax1, xmax=1.08)
ax1.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
ax1.set_title("Yakalama oranı — 14 varyantın ortalaması",
              fontsize=11, color=TEXT, loc="left", pad=12)

ax2.barh(ypos, FP, height=0.42, color=C_RULE)
for y, v in zip(ypos, FP):
    ax2.text(v + 0.0005, y, "%" + tr(v * 100, 1), va="center", ha="left",
             fontsize=11, fontweight="bold", color=TEXT)
ax2.set_yticks(ypos, ["", "", "", ""])
style_axis(ax2, xmax=0.019, pct=True)
ax2.set_xticks([0, 0.005, 0.010, 0.015])
ax2.set_title("Yanlış pozitif — normal pencereler",
              fontsize=11, color=TEXT, loc="left", pad=12)

fig.suptitle("Katman karşılaştırması: kural motoru, iki ML ekseni ve hibrit skor",
             fontsize=13, fontweight="bold", color=TEXT, x=0.012, ha="left", y=1.0)
fig.text(0.012, -0.075,
         "Hibrit = min(100, kural puanı + 0,4 × ML skoru × 100). Kural motoru hiç yanlış alarm "
         "üretmiyor ama 14 varyantın dördünde tamamen kör;\nhibrit 0,962'ye çıkıyor, bedeli %1,4 yanlış pozitif. "
         "Kullanıcı ekseninin düşük görünmesinin sebebi, oturum açmadan yürütülen altı varyantta "
         "kavramsal olarak\nuygulanamaması ve ortalamaya 0 olarak girmesidir; tek başına değil, "
         "IP ekseniyle birlikte çalışır.",
         fontsize=9, color=TEXT2, ha="left")
fig.tight_layout(rect=[0, 0, 1, 0.93])
fig.savefig("/home/claude/figs/v3_sekil1_genel_karsilastirma.png", dpi=300, bbox_inches="tight")
fig.savefig("/home/claude/figs/v3_sekil1_genel_karsilastirma.svg", bbox_inches="tight")
plt.close(fig)

# =====================================================================
# ŞEKİL 2 — varyant bazında: kural motoru tek başına, hibrit birlikte
# =====================================================================
d2 = sorted(rows, key=lambda r: (r[2], r[5]))
data2 = [(f"{r[0]}   (n={r[1]})", (r[2], r[5])) for r in d2]
fig, ax = plt.subplots(figsize=(10, 7.6))
ikili(ax, data2, [("Kural (Java)", C_RULE), ("Hibrit", C_HYB)])
ax.set_title("Saldırı varyantı bazında: kural motoru tek başına ve hibrit skor",
             fontsize=13, fontweight="bold", color=TEXT, loc="left", pad=14)
fig.text(0.012, 0.012,
         "Kural motoru dört varyantta tamamen kör kalıyor (idor/anon, scan/anon, scraper/fast, "
         "stuffing/farm); ilk üçünü hibrit eksiksiz yakalıyor.\n"
         "stuffing/farm tek çözülmemiş varyant: tek IP arkasındaki 20-40 hesaplık çiftlik hiçbir "
         "katmanda net bir imza bırakmıyor (0,559).",
         fontsize=9, color=TEXT2, ha="left")
fig.tight_layout(rect=[0, 0.055, 1, 1])
fig.savefig("/home/claude/figs/v3_sekil2_varyant_bazinda.png", dpi=300, bbox_inches="tight")
fig.savefig("/home/claude/figs/v3_sekil2_varyant_bazinda.svg", bbox_inches="tight")
plt.close(fig)

# =====================================================================
# ŞEKİL 3 — iki ML ekseni
# =====================================================================
d3 = sorted(rows, key=lambda r: (r[3], -1 if r[4] is None else r[4]))
data3 = [(f"{r[0]}   (n={r[1]})", (r[3], r[4])) for r in d3]
fig, ax = plt.subplots(figsize=(10, 7.6))
ikili(ax, data3, [("ML — IP ekseni", C_ML), ("ML — kullanıcı ekseni", C_HYB)])
ax.set_title("İki ML ekseninin karşılaştırması: aynı yöntem, farklı kimlik birimi",
             fontsize=13, fontweight="bold", color=TEXT, loc="left", pad=14)
fig.text(0.012, 0.012,
         "\"Kimlik yok\" işaretli varyantlar oturum açmadan yürütülür; kullanıcı ekseni bunlara "
         "kavramsal olarak uygulanamaz, model başarısız olmuş değildir.\n"
         "Eksenler birbirinin yerine değil, yan yana çalışır: IP ekseni anonim saldırıları, kullanıcı "
         "ekseni IP değiştiren oturumlu saldırıları yakalar. stuffing/farm,\nkullanıcı ekseninin "
         "kaybettiği karşı senaryodur (0,465'e karşı 0,179).",
         fontsize=9, color=TEXT2, ha="left")
fig.tight_layout(rect=[0, 0.06, 1, 1])
fig.savefig("/home/claude/figs/v3_sekil3_iki_eksen.png", dpi=300, bbox_inches="tight")
fig.savefig("/home/claude/figs/v3_sekil3_iki_eksen.svg", bbox_inches="tight")
plt.close(fig)

print("tamam")
