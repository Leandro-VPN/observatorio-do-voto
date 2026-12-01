import duckdb, glob, json, os
import numpy as np, pandas as pd
from scipy.stats import norm, multivariate_normal
T = os.path.join(os.environ["TEMP"], "fech_novos")
R = "E:/voto/research"
c = duckdb.connect(); c.execute("SET memory_limit='3GB'; SET threads=2")
KEY = ["uf", "municipality", "zone", "section"]


def zres(d, g):
    """z próprio: voto de A no 2º turno contra a fatia da seção no 1º turno + mudança das OUTRAS seções do prédio."""
    a2, b2, a1, b1 = (d[x].to_numpy(float) for x in ("t2_A", "t2_B", "t1_A", "t1_B"))
    v2, v1 = a2 + b2, a1 + b1
    ok = (v2 > 0) & (v1 > 0)
    gi = pd.factorize(g)[0]; k = gi.max() + 1
    S = lambda x: np.bincount(gi, weights=np.where(ok, x, 0.0), minlength=k)[gi]
    n = np.bincount(gi, weights=ok.astype(float), minlength=k)[gi]
    with np.errstate(divide="ignore", invalid="ignore"):
        d2 = S(v2) - v2; d1 = S(v1) - v1
        loo2 = np.where(d2 > 0, (S(a2) - a2) / d2, np.nan); loo1 = np.where(d1 > 0, (S(a1) - a1) / d1, np.nan)
        q = np.clip(a1 / np.where(v1 > 0, v1, np.nan) + (loo2 - loo1), 0.01, 0.99)
        z = (a2 - v2 * q) / np.sqrt(v2 * q * (1 - q))
    z[~(ok & (n >= 3))] = np.nan
    return z


def gov(ano, uf, turno):
    f = f"{R}/bu/{ano}-t{turno}/{uf}_GOVERNADOR.parquet"
    v = c.execute(f"""WITH u AS (SELECT DISTINCT try_cast(CD_MUNICIPIO AS BIGINT) municipality, try_cast(NR_ZONA AS BIGINT) zone, try_cast(NR_SECAO AS BIGINT) section,
              try_cast(NR_VOTAVEL AS BIGINT) num, try_cast(QT_VOTOS AS BIGINT) votos FROM read_parquet('{f}'))
        SELECT municipality, zone, section, num, sum(votos) votos, count(*) k FROM u GROUP BY ALL""").df()
    cols = {x[0] for x in c.execute(f"DESCRIBE SELECT * FROM read_parquet('{f}')").fetchall()}
    def col(nome, expr=None):
        return (expr or f"any_value({nome})") if nome in cols else "NULL"
    s = c.execute(f"""SELECT try_cast(CD_MUNICIPIO AS BIGINT) municipality, try_cast(NR_ZONA AS BIGINT) zone, try_cast(NR_SECAO AS BIGINT) section,
              {col('QT_APTOS', 'any_value(try_cast(QT_APTOS AS BIGINT))')} aptos, {col('QT_COMPARECIMENTO', 'any_value(try_cast(QT_COMPARECIMENTO AS BIGINT))')} comp,
              {col('DS_AGREGADAS')} agregadas, {col('NR_URNA_EFETIVADA')} urna, {col('DS_TIPO_URNA')} tipo_urna, {col('NM_MUNICIPIO')} nm_municipio
        FROM read_parquet('{f}') GROUP BY ALL""").df()
    if ano == 2014 and turno == 2 and uf == 'CE':
        print('colunas 2014:', sorted(cols))
    return v, s


linhas, ext, resumo = [], [], []
rng = np.random.default_rng(7)
for ano in (2014, 2018, 2022):
    b = c.execute(f"SELECT uf, municipality, zone, section, voting_place, municipio, t2_aptos, t2_comp, t1_aptos, t1_comp, t2_A, t2_B, t1_A, t1_B FROM read_parquet('{R}/padroes_2t/base_{ano}.parquet')").df()
    b["predio"] = b.groupby(["uf", "municipality", "zone", "voting_place"], sort=False).ngroup()
    b["z_pres"] = zres(b, b.predio)
    ufs = sorted(os.path.basename(f)[:2] for f in glob.glob(f"{R}/bu/{ano}-t2/*_GOVERNADOR.parquet"))
    for uf in ufs:
        if not os.path.exists(f"{R}/bu/{ano}-t1/{uf}_GOVERNADOR.parquet"):
            continue
        v2, s2 = gov(ano, uf, 2); v1, s1 = gov(ano, uf, 1)
        rep = int((v2.k > 1).sum()) + int((v1.k > 1).sum())
        v2 = v2[~v2.num.isin([95, 96])]; v1 = v1[~v1.num.isin([95, 96])]
        fin = v2.groupby("num").votos.sum().sort_values(ascending=False).head(2).index.tolist()
        def larga(v, pre):
            w = v[v.num.isin(fin)].pivot_table(index=["municipality", "zone", "section"], columns="num", values="votos", aggfunc="sum").fillna(0)
            for f_ in fin:
                if f_ not in w: w[f_] = 0.0
            return w.rename(columns={fin[0]: f"{pre}_A", fin[1]: f"{pre}_B"}).reset_index()
        g = larga(v2, "t2").merge(larga(v1, "t1"), on=["municipality", "zone", "section"])
        bu = b[b.uf == uf]
        m = bu[KEY + ["predio", "z_pres", "municipio", "voting_place", "t2_aptos", "t2_comp", "t1_aptos", "t1_comp"]].rename(columns={"t2_aptos": "p_t2_aptos", "t2_comp": "p_t2_comp", "t1_aptos": "p_t1_aptos", "t1_comp": "p_t1_comp"}) \
            .merge(bu[KEY + ["t2_A", "t2_B", "t1_A", "t1_B"]].rename(columns={"t2_A": "p_t2_A", "t2_B": "p_t2_B", "t1_A": "p_t1_A", "t1_B": "p_t1_B"}), on=KEY) \
            .merge(g, on=["municipality", "zone", "section"], how="inner")
        m["z_gov"] = zres(m, m.predio)
        m = m.dropna(subset=["z_pres", "z_gov"]).copy()
        m = m.merge(s2.add_suffix("_g2").rename(columns={"municipality_g2": "municipality", "zone_g2": "zone", "section_g2": "section"}), on=["municipality", "zone", "section"], how="left") \
             .merge(s1.add_suffix("_g1").rename(columns={"municipality_g1": "municipality", "zone_g1": "zone", "section_g1": "section"}), on=["municipality", "zone", "section"], how="left")
        N = len(m); sp, sg = m.z_pres.std(), m.z_gov.std()
        tp, tg = 3 * sp, 3 * sg
        A, B = m.z_pres.abs() > tp, m.z_gov.abs() > tg
        obs = int((A & B).sum()); indep = A.sum() * B.sum() / N
        rho = float(np.corrcoef(m.z_pres, m.z_gov)[0, 1]); rs = float(m[["z_pres", "z_gov"]].rank().corr().iloc[0, 1])
        # (1) normal bivariada com a correlação medida, limiares em 3 dp
        def q2(x, y, r): return float(multivariate_normal(mean=[0, 0], cov=[[1, r], [r, 1]]).cdf([x, y]))
        bvn = N * 2 * (q2(-3, -3, rho) + q2(-3, -3, -rho))
        # (2) cópula gaussiana com as caudas marginais observadas, por quadrante
        rg = 2 * np.sin(np.pi * rs / 6)
        pa = {+1: (m.z_pres > tp).mean(), -1: (m.z_pres < -tp).mean()}; pb = {+1: (m.z_gov > tg).mean(), -1: (m.z_gov < -tg).mean()}
        cop = 0.0
        for sa in (+1, -1):
            for sb in (+1, -1):
                if pa[sa] > 0 and pb[sb] > 0:
                    cop += N * q2(norm.ppf(pa[sa]), norm.ppf(pb[sb]), rg * sa * sb)
        # (3) permutação dos resíduos de z_gov sobre z_pres (preserva a dependência linear e as caudas do resíduo)
        beta = np.polyfit(m.z_pres, m.z_gov, 1); e = np.sort((m.z_gov - np.polyval(beta, m.z_pres)).to_numpy())
        mu = np.polyval(beta, m.z_pres[A].to_numpy())
        perm = float(sum((np.searchsorted(e, -tg - x, side="left") + (len(e) - np.searchsorted(e, tg - x, side="right"))) / len(e) for x in mu))
        # idem, resíduo em função de z_pres por faixas de |z_pres| (resíduo sorteado só entre seções de |z_pres| parecido): preserva a dependência de escala fora da cauda
        m["faixa"] = pd.qcut(m.z_pres.abs(), 20, labels=False, duplicates="drop")
        # referência (4): entre as seções do vigésimo superior de |z_pres| que NÃO são extremas, fração com |z_gov| > limiar
        topo = m[(m.faixa == m.faixa.max()) & ~A]
        ref4 = float(A.sum() * (topo.z_gov.abs() > tg).mean())
        # alinhamento por nível: correlação entre fatia do finalista 1 de governador e fatia de A (presidente) no 2º turno
        fg = m.t2_A / (m.t2_A + m.t2_B).where((m.t2_A + m.t2_B) > 0); fp = m.p_t2_A / (m.p_t2_A + m.p_t2_B).where((m.p_t2_A + m.p_t2_B) > 0)
        niv = float(pd.concat([fg, fp], axis=1).corr().iloc[0, 1])
        resumo.append(dict(ano=ano, uf=uf, secoes=N, finalistas=str(fin), rep_votavel=rep, rho_z=rho, spearman_z=rs, corr_nivel_fatias=niv, dp_pres=sp, dp_gov=sg, ext_pres=int(A.sum()), ext_gov=int(B.sum()),
                           nos_dois=obs, esp_independencia=float(indep), esp_normal_bivariada=bvn, esp_copula_gauss=cop, esp_perm_residuo=perm, esp_vigesimo_superior=ref4))
        m["ano"] = ano; m["ext_pres"] = A; m["ext_gov"] = B; m["rho_uf"] = rho; m["niv_uf"] = niv
        m["dcomp_p"] = 100 * (m.p_t2_comp / m.p_t2_aptos - m.p_t1_comp / m.p_t1_aptos)
        m["rel_comp"] = (m.p_t2_comp - m.p_t1_comp) / m.p_t1_comp
        m["dcomp_dev"] = m.dcomp_p - m.groupby("predio").dcomp_p.transform("median")
        m["daptos"] = m.p_t2_aptos - m.p_t1_aptos
        m["agreg_mudou"] = m.agregadas_g2.fillna("") != m.agregadas_g1.fillna("")
        m["tem_agreg"] = ~m.agregadas_g2.fillna("#NULO#").isin(["#NULO#", "", "-1"]) | ~m.agregadas_g1.fillna("#NULO#").isin(["#NULO#", "", "-1"])
        m["urna_mudou"] = m.urna_g2.astype(str) != m.urna_g1.astype(str)
        m["coerente"] = np.sign(m.z_pres * m.z_gov) == np.sign(rho)
        m["coerente_nivel"] = np.sign(m.z_pres * m.z_gov) == np.sign(niv)
        linhas.append(m)
        print(ano, uf, N, "fin", fin, "rho %.3f nivel %.3f" % (rho, niv), "ext", int(A.sum()), int(B.sum()), "dois", obs, "| indep %.2f bvn %.2f cop %.2f perm %.2f top5%% %.2f" % (indep, bvn, cop, perm, ref4), flush=True)
r = pd.DataFrame(resumo); r.to_csv(os.path.join(T, "c611_resumo.csv"), sep=";", decimal=",", index=False, encoding="utf-8-sig")
M = pd.concat(linhas, ignore_index=True)
M.to_parquet(os.path.join(T, "c611_todas.parquet"))
print(r.groupby("ano")[["secoes", "nos_dois", "esp_independencia", "esp_normal_bivariada", "esp_copula_gauss", "esp_perm_residuo", "esp_vigesimo_superior"]].sum().round(2).to_string())
print("TOTAL", r[["secoes", "nos_dois", "esp_independencia", "esp_normal_bivariada", "esp_copula_gauss", "esp_perm_residuo", "esp_vigesimo_superior"]].sum().round(2).to_dict())
