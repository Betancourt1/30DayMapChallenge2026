from collections import Counter
import zipfile,re,unicodedata
import numpy as np,pandas as pd
def normalized(name):
    return re.sub(r"[^A-Z0-9]+", "_", "".join(c for c in unicodedata.normalize("NFKD",str(name)) if not unicodedata.combining(c)).upper()).strip("_")

def rurality_from_iter(zip_path):
    """Población rural OPERATIVA = total municipal - localidades >= 2,500.

    El residual conserva grupos de 1-2 viviendas agrupados por confidencialidad.
    No identifica cabeceras con <2,500: NO es la clasificación oficial exacta.
    """
    with zipfile.ZipFile(zip_path) as zf:
        candidates = [n for n in zf.namelist()
                      if "conjunto_de_datos_iter" in n.lower() and n.lower().endswith(".csv")]
        if len(candidates) != 1:
            raise ValueError(f"CSV ITER esperado único, encontrados: {candidates}")
        totals = {}
        urban = Counter()
        with zf.open(candidates[0]) as fp:
            chunks = pd.read_csv(
                fp, chunksize=100_000, encoding="utf-8-sig", dtype="string",
                low_memory=False,
                usecols=lambda s: normalized(s) in {
                    "ENTIDAD", "CVE_ENT", "MUN", "CVE_MUN", "LOC", "CVE_LOC",
                    "POBTOT", "NOM_MUN", "NOM_ENT"
                },
            )
            for chunk in chunks:
                chunk.columns = [normalized(c) for c in chunk.columns]
                renames = {"ENTIDAD": "CVE_ENT", "MUN": "CVE_MUN", "LOC": "CVE_LOC"}
                chunk = chunk.rename(columns={k: v for k, v in renames.items()
                                               if k in chunk.columns})
                required = {"CVE_ENT", "CVE_MUN", "CVE_LOC", "POBTOT"}
                if not required.issubset(chunk.columns):
                    raise ValueError(f"Columnas ITER insuficientes: {chunk.columns.tolist()}")
                ent = chunk["CVE_ENT"].str.strip().str.zfill(2)
                mun = chunk["CVE_MUN"].str.strip().str.zfill(3)
                loc = chunk["CVE_LOC"].str.strip().str.zfill(4)
                key = ent + mun
                pop = pd.to_numeric(chunk["POBTOT"], errors="coerce")
                eligible = ent.ne("00") & mun.ne("000") & ent.notna() & mun.notna()
                mask_total = eligible & loc.eq("0000") & pop.notna()
                df_total = pd.DataFrame({"cvegeo": key[mask_total],
                                         "poblacion_total": pop[mask_total]})
                if df_total["cvegeo"].duplicated().any():
                    raise ValueError("ITER incluye duplicados municipales en un mismo bloque")
                for row in df_total.itertuples(index=False):
                    if row.cvegeo in totals:
                        raise ValueError(f"Total municipal repetido: {row.cvegeo}")
                    totals[row.cvegeo] = int(row.poblacion_total)
                mask_urban = eligible & (~loc.isin(["0000", "9998", "9999"])) & pop.ge(2500)
                for geo, subtotal in pd.DataFrame({"geo": key[mask_urban],
                                                    "pop": pop[mask_urban]}).groupby("geo")["pop"].sum().items():
                    urban[geo] += int(subtotal)
    result = pd.DataFrame({"cvegeo": list(totals), "poblacion_total": list(totals.values())})
    result["poblacion_localidades_ge2500"] = result["cvegeo"].map(urban).fillna(0).astype("int64")
    result["poblacion_rural"] = result["poblacion_total"] - result["poblacion_localidades_ge2500"]
    if (result["poblacion_rural"] < 0).any():
        raise ValueError("Existen municipios con suma de localidades urbanas > total municipal")
    result["pct_rural"] = np.where(result["poblacion_total"] > 0,
                                    100.0 * result["poblacion_rural"] / result["poblacion_total"], np.nan)
    return result

