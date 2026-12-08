#!/usr/bin/env python3
"""
Calibracao do sensor CWT-soil no solo argiloso (umedecimento incremental).
Entrada: leituras registradas pelo servidor (uma lista por etapa).
Saidas: tabela de resultados, equacao, R2/RMSE/MAE/EF e figura.
"""
import numpy as np
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ---- dados do ensaio ----
V_PADRAO = 700.0           # cm3: volume ate a marca (700 mL de agua)
MASSA_SOLO_SECO = 686.0    # g
# etapa: (agua acumulada mL, volume do solo cm3, leituras de umidade do sensor %)
ETAPAS = {
    0:   (0,   700, [19.6]*24),
    35:  (35,  700, [21.2]*12 + [21.3]*3),
    70:  (70,  700, [23.0]*6 + [22.8]*3 + [22.9]*9),
    105: (105, 700, [24.2]*18),
    140: (140, 700, [24.5]*9 + [24.2]*9 + [24.1]*2 + [24.3]*12),
    175: (175, 900, [24.8]*21),   # o solo expandiu: novo volume medido = 900 cm3
}

agua = np.array([e[0] for e in ETAPAS.values()], float)
vol  = np.array([e[1] for e in ETAPAS.values()], float)
theta = agua / vol * 100.0                      # umidade volumetrica de referencia (%)
x = np.array([np.mean(e[2]) for e in ETAPAS.values()])   # leitura media do sensor (%)
dp = np.array([np.std(e[2], ddof=1) for e in ETAPAS.values()])
n = np.array([len(e[2]) for e in ETAPAS.values()])

# ---- regressao linear: theta = a + b * leitura ----
r = stats.linregress(x, theta)
a, b = r.intercept, r.slope
est = a + b * x
res = theta - est
rmse = np.sqrt(np.mean(res**2))
mae = np.mean(np.abs(res))
ef = 1 - np.sum(res**2) / np.sum((theta - theta.mean())**2)
loo = []
for i in range(len(x)):
    m = np.arange(len(x)) != i
    c = np.polyfit(x[m], theta[m], 1)
    loo.append(theta[i] - np.polyval(c, x[i]))
rmse_loo = np.sqrt(np.mean(np.square(loo)))
t95 = stats.t.ppf(0.975, len(x) - 2)

print("etapa  agua  V    theta  leitura  dp    n   estimado  residuo")
for i, k in enumerate(ETAPAS):
    print(f"{k:5d} {agua[i]:5.0f} {vol[i]:4.0f} {theta[i]:6.2f} {x[i]:7.3f} {dp[i]:5.3f} {n[i]:3d} {est[i]:8.2f} {res[i]:8.2f}")
print(f"\ntheta = {b:.4f} * leitura {a:+.4f}")
print(f"R2={r.rvalue**2:.4f}  RMSE={rmse:.3f}  MAE={mae:.3f}  EF={ef:.4f}  RMSE(LOO)={rmse_loo:.3f}")
print(f"IC95% inclinacao: {b - t95*r.stderr:.3f} a {b + t95*r.stderr:.3f}")
print(f"densidade do solo seco: {MASSA_SOLO_SECO/V_PADRAO:.2f} g/cm3 (V=700) / {MASSA_SOLO_SECO/900:.2f} g/cm3 (V=900)")

# ---- figura ----
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
fig, ax = plt.subplots(2, 1, figsize=(4.2, 5.6), gridspec_kw={"height_ratios": [3, 1.6]}, sharex=True)
xx = np.linspace(x.min() - 0.5, x.max() + 0.5, 50)
ax[0].plot(xx, a + b*xx, color="#1f6feb", lw=1.6,
           label=f"$\\theta$ = {b:.2f}$\\cdot$L {a:+.2f}\n$R^2$ = {r.rvalue**2:.3f}, RMSE = {rmse:.2f} %")
ax[0].errorbar(x, theta, xerr=dp, fmt="o", color="#d9480f", ms=5, capsize=2, label="Etapas do ensaio")
ax[0].set_ylabel("Umidade volumétrica de referência $\\theta$ (%)")
ax[0].grid(alpha=.3); ax[0].legend(loc="upper left", frameon=False)
ax[1].axhline(0, color="gray", lw=.8)
ax[1].stem(x, res, linefmt="#d9480f", markerfmt="o", basefmt=" ")
ax[1].set_ylabel("Resíduo (%)"); ax[1].set_xlabel("Leitura do sensor L (%)"); ax[1].grid(alpha=.3)
fig.tight_layout()
fig.savefig("calibracao_ajuste.pdf"); fig.savefig("calibracao_ajuste.png", dpi=200)

# ---- tabela csv ----
import csv
with open("calibracao_tabela.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["agua_acumulada_mL", "volume_solo_cm3", "theta_pct", "leitura_media_pct", "desvio_padrao", "n_registros", "theta_estimado_pct", "residuo_pct"])
    for i in range(len(x)):
        w.writerow([agua[i], vol[i], f"{theta[i]:.2f}", f"{x[i]:.3f}", f"{dp[i]:.3f}", n[i], f"{est[i]:.2f}", f"{res[i]:.2f}"])
