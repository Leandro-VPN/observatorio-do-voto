import os
import numpy as np, pandas as pd
T = os.path.join(os.environ["TEMP"], "fech_novos")
KEY = ["uf", "municipality", "zone", "section"]
DIA = {2022: "2022-10-30", 2026: "2026-10-25"}


def painel(ano):
    d = pd.read_parquet(os.path.join(T, f"painel_{ano}.parquet"))
    v2 = (d.t2_A + d.t2_B).astype(float); v1 = (d.t1_A + d.t1_B).astype(float)
    d["fatia_a"] = 100 * d.t2_A / v2.where(v2 > 0)
    d["fatia_a_t1"] = 100 * d.t1_A / v1.where(v1 > 0)
    d["swing"] = d.fatia_a - d.fatia_a_t1
    d["comp2"] = 100 * d.t2_comp / d.t2_aptos.where(d.t2_aptos > 0)
    d["comp1"] = 100 * d.t1_comp / d.t1_aptos.where(d.t1_aptos > 0)
    d["dcomp"] = d.comp2 - d.comp1
    d["enc"] = (d.t2_enc_bsb - 1020).clip(-5, 180)
    d["enc_t1"] = (d.t1_enc_bsb - 1020).clip(-5, 180)
    d["predio"] = d.groupby(["uf", "municipality", "zone", "voting_place"], sort=False).ngroup()
    d["zona"] = d.groupby(["uf", "municipality", "zone"], sort=False).ngroup()
    ts = pd.to_datetime(d.carga_txt, format="%Y%m%dT%H%M%S", errors="coerce")
    d["carga_ts"] = ts
    d["dias_antes"] = (pd.Timestamp(DIA[ano]) - ts.dt.normalize()).dt.days
    d["posto_num"] = d.groupby("predio").section.rank(pct=True)
    d["n_predio"] = d.groupby("predio").section.transform("size")
    return d


def fe(y, X, g, cl=None):
    """MQO com efeito fixo de g (centragem) e erro-padrão agrupado (sanduíche CR0). Implementação própria."""
    y = np.asarray(y, float); X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    g = np.asarray(g); cl = g if cl is None else np.asarray(cl)
    ok = np.isfinite(y) & np.isfinite(X).all(1)
    y, X, g, cl = y[ok], X[ok], g[ok], cl[ok]
    df = pd.DataFrame(X); df["y"] = y; df["g"] = g
    dm = df.drop(columns="g") - df.groupby("g").transform("mean")
    yd = dm["y"].to_numpy(); Xd = dm.drop(columns="y").to_numpy()
    b, *_ = np.linalg.lstsq(Xd, yd, rcond=None)
    e = yd - Xd @ b
    sc = pd.DataFrame(Xd * e[:, None]).groupby(cl).sum().to_numpy()
    iv = np.linalg.pinv(Xd.T @ Xd)
    V = iv @ (sc.T @ sc) @ iv
    se = np.sqrt(np.diag(V))
    return b, se, b / se, int(len(y))


def fmt(b, se, t, n, nomes):
    return "; ".join(f"{nm}: {bb:+.3f} (ep {s:.3f}, t {tt:+.1f})" for nm, bb, s, tt in zip(nomes, b, se, t)) + f"; n={n}"
