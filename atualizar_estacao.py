import json
import os
import shutil
import tempfile
import zipfile
import gdown
import pandas as pd

# Cole aqui o link da pasta pública do Google Drive
DRIVE_FOLDER_URL = "https://drive.google.com/drive/folders/1G4olW-N9WB_tEPiYpBKa28AeUfnCrS6c?usp=drive_link"
OUTPUT_JSON = "dados/estacao_resumo.json"
OUTPUT_ZIP = "dados/dados_brutos_estacao.zip"


def _carregar_df(caminho, skiprows):
    ext = os.path.splitext(caminho)[1].lower()
    if ext == ".csv":
        for enc in ("utf-8-sig", "latin1", "cp1252"):
            try:
                return pd.read_csv(
                    caminho, skiprows=skiprows, sep=None, engine="python", encoding=enc
                )
            except Exception:
                continue
        return None
    if ext in {".xlsx", ".xls"}:
        try:
            return pd.read_excel(caminho, skiprows=skiprows)
        except Exception:
            return None
    return None


def _parse_data_hora(s_data):
    if pd.api.types.is_datetime64_any_dtype(s_data):
        return s_data
    s_str = (
        s_data.astype(str)
        .str.strip()
        .str.replace(r"(\d+)h(\d+)min(\d+)s", r"\1:\2:\3", regex=True)
    )
    for fmt in (
        "%m/%d/%y %I:%M:%S %p",
        "%m/%d/%Y %I:%M:%S %p",
        "%m/%d/%y %H:%M:%S",
        "%m/%d/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%y %H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%m/%d/%y %H:%M",
        "%d/%m/%Y %H:%M",
    ):
        dt = pd.to_datetime(s_str, format=fmt, errors="coerce")
        if dt.notna().any():
            return dt
    return pd.to_datetime(s_str, errors="coerce", dayfirst=True)


def ler_arquivo_estacao(caminho):
    df = None
    col_data = None
    for skip in (1, 0, 2, 3):
        cand = _carregar_df(caminho, skip)
        if cand is None or cand.empty:
            continue
        col = next(
            (
                c
                for c in cand.columns
                if any(k in str(c).lower() for k in ("data hora", "data/hora", "date", "data"))
            ),
            None,
        )
        if col is not None:
            df = cand
            col_data = col
            break

    if df is None or not col_data:
        print(f"[AVISO] Sem coluna de data em {os.path.basename(caminho)}")
        return None

    col_temp = next(
        (c for c in df.columns if "Temp." in str(c) or "temp" in str(c).lower()), None
    )
    col_hr = next(
        (c for c in df.columns if "HR," in str(c) or "umidade" in str(c).lower()), None
    )
    col_chuva_5m = next(
        (c for c in df.columns if str(c).startswith("Chuva, mm")), None
    )
    col_chuva_dia = next(
        (c for c in df.columns if "Total: Chuva Dia" in str(c)), None
    )

    out = pd.DataFrame()
    out["data_hora"] = _parse_data_hora(df[col_data])
    out["temp"] = pd.to_numeric(df[col_temp], errors="coerce") if col_temp else None
    out["hr"] = pd.to_numeric(df[col_hr], errors="coerce") if col_hr else None
    out["chuva_5m"] = (
        pd.to_numeric(df[col_chuva_5m], errors="coerce") if col_chuva_5m else None
    )
    out["chuva_dia_lgr"] = (
        pd.to_numeric(df[col_chuva_dia], errors="coerce") if col_chuva_dia else None
    )
    res = out.dropna(subset=["data_hora"])
    print(
        f"[OK] {os.path.basename(caminho)}: {len(res)} linhas | colunas={list(df.columns)[:6]}"
    )
    return res


def main():
    pasta_temp = tempfile.mkdtemp()
    try:
        gdown.download_folder(
            url=DRIVE_FOLDER_URL,
            output=pasta_temp,
            quiet=False,
            use_cookies=False,
        )

        todos_arquivos = []
        for root, _, files in os.walk(pasta_temp):
            for name in files:
                todos_arquivos.append(os.path.join(root, name))

        print(
            f"Arquivos baixados ({len(todos_arquivos)}): "
            f"{[os.path.basename(p) for p in todos_arquivos]}"
        )

        arquivos = [
            p
            for p in todos_arquivos
            if os.path.splitext(p)[1].lower() in {".csv", ".xlsx", ".xls"}
        ]

        dfs = [ler_arquivo_estacao(f) for f in arquivos]
        dfs = [d for d in dfs if d is not None and not d.empty]
        if not dfs:
            raise RuntimeError("Nenhum dado válido encontrado nos arquivos do Drive.")

        df_all = pd.concat(dfs, ignore_index=True)
        df_all = df_all.groupby("data_hora", as_index=False).first()
        df_all["data"] = df_all["data_hora"].dt.strftime("%Y-%m-%d")
        df_all["mes"] = df_all["data_hora"].dt.strftime("%Y-%m")

        diario = (
            df_all.groupby("data")
            .agg(
                temp_min=("temp", "min"),
                temp_media=("temp", "mean"),
                temp_max=("temp", "max"),
                hr_media=("hr", "mean"),
                chuva_5m_soma=("chuva_5m", "sum"),
                chuva_5m_count=("chuva_5m", "count"),
                chuva_dia_lgr=("chuva_dia_lgr", "max"),
            )
            .reset_index()
        )

        diario["chuva_mm"] = diario.apply(
            lambda r: r["chuva_dia_lgr"]
            if pd.notna(r["chuva_dia_lgr"])
            else (r["chuva_5m_soma"] if r["chuva_5m_count"] > 0 else None),
            axis=1,
        )

        diario["mes"] = diario["data"].str.slice(0, 7)
        mensal = (
            diario.groupby("mes")
            .agg(
                temp_min=("temp_min", "min"),
                temp_media=("temp_media", "mean"),
                temp_max=("temp_max", "max"),
                hr_media=("hr_media", "mean"),
                chuva_mm=("chuva_mm", "sum"),
                dias_com_dados=("data", "count"),
            )
            .reset_index()
        )

        for df_t in (diario, mensal):
            for col in ["temp_min", "temp_media", "temp_max", "hr_media", "chuva_mm"]:
                df_t[col] = df_t[col].round(2)

        resumo = {
            "atualizado_em": pd.Timestamp.now(tz="America/Sao_Paulo").isoformat(),
            "pasta_drive_brutos": DRIVE_FOLDER_URL,
            "arquivos_processados": sorted([os.path.basename(f) for f in arquivos]),
            "resumo_geral": {
                "data_inicio": diario["data"].min(),
                "data_fim": diario["data"].max(),
                "total_dias": int(len(diario)),
                "temp_media": round(float(diario["temp_media"].mean()), 2),
                "temp_min": round(float(diario["temp_min"].min()), 2),
                "temp_max": round(float(diario["temp_max"].max()), 2),
                "chuva_total_mm": round(float(diario["chuva_mm"].sum()), 1),
            },
            "mensal": json.loads(mensal.to_json(orient="records")),
            "diario": json.loads(
                diario[
                    ["data", "temp_min", "temp_media", "temp_max", "hr_media", "chuva_mm"]
                ].to_json(orient="records")
            ),
        }

        os.makedirs(os.path.dirname(OUTPUT_JSON), exist_ok=True)
        with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
            json.dump(resumo, f, ensure_ascii=False, indent=2)

        with zipfile.ZipFile(OUTPUT_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
            for arq in sorted(arquivos):
                zf.write(arq, arcname=os.path.basename(arq))

        print(
            f"Sucesso! {len(diario)} dias salvos em {OUTPUT_JSON} e brutos em {OUTPUT_ZIP}."
        )
    finally:
        shutil.rmtree(pasta_temp, ignore_errors=True)


if __name__ == "__main__":
    main()
