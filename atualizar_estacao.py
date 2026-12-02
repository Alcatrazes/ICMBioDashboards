import glob
import json
import os
import shutil
import tempfile
import gdown
import pandas as pd
import zipfile

# Cole aqui o link da pasta pública do Google Drive
DRIVE_FOLDER_URL = "https://drive.google.com/drive/folders/1G4olW-N9WB_tEPiYpBKa28AeUfnCrS6c?usp=drive_link"
OUTPUT_JSON = "dados/estacao_resumo.json"


def ler_arquivo_estacao(caminho):
    ext = os.path.splitext(caminho)[1].lower()
    if ext == ".csv":
        df = pd.read_csv(caminho, skiprows=1, encoding="utf-8-sig")
    elif ext in [".xlsx", ".xls"]:
        df = pd.read_excel(caminho, skiprows=1)
    else:
        return None

    col_data = next((c for c in df.columns if "Data Hora" in str(c)), None)
    col_temp = next((c for c in df.columns if "Temp." in str(c)), None)
    col_hr = next((c for c in df.columns if "HR," in str(c)), None)
    col_chuva_5m = next((c for c in df.columns if str(c).startswith("Chuva, mm")), None)
    col_chuva_dia = next((c for c in df.columns if "Total: Chuva Dia" in str(c)), None)

    if not col_data:
        return None

    out = pd.DataFrame()
    s_data = df[col_data]
    if pd.api.types.is_datetime64_any_dtype(s_data):
        out["data_hora"] = s_data
    else:
        s_str = s_data.astype(str).str.replace(
            r"(\d+)h(\d+)min(\d+)s", r"\1:\2:\3", regex=True
        )
        out["data_hora"] = pd.to_datetime(
            s_str, format="%m/%d/%y %H:%M:%S", errors="coerce"
        )

    out["temp"] = pd.to_numeric(df[col_temp], errors="coerce") if col_temp else None
    out["hr"] = pd.to_numeric(df[col_hr], errors="coerce") if col_hr else None
    out["chuva_5m"] = (
        pd.to_numeric(df[col_chuva_5m], errors="coerce") if col_chuva_5m else None
    )
    out["chuva_dia_lgr"] = (
        pd.to_numeric(df[col_chuva_dia], errors="coerce") if col_chuva_dia else None
    )
    return out.dropna(subset=["data_hora"])


def main():
    pasta_temp = tempfile.mkdtemp()
    try:
        # Baixa todos os arquivos da pasta pública do Drive
        gdown.download_folder(
            url=DRIVE_FOLDER_URL, output=pasta_temp, quiet=False, use_cookies=False
        )

        arquivos = glob.glob(os.path.join(pasta_temp, "**", "*.csv"), recursive=True)
        arquivos += glob.glob(os.path.join(pasta_temp, "**", "*.xlsx"), recursive=True)

        dfs = [ler_arquivo_estacao(f) for f in arquivos]
        dfs = [d for d in dfs if d is not None and not d.empty]
        if not dfs:
            raise RuntimeError("Nenhum dado válido encontrado nos arquivos do Drive.")

        # Consolida e remove sobreposições de data/hora
        df_all = pd.concat(dfs, ignore_index=True)
        df_all = df_all.groupby("data_hora", as_index=False).first()
        df_all["data"] = df_all["data_hora"].dt.strftime("%Y-%m-%d")
        df_all["mes"] = df_all["data_hora"].dt.strftime("%Y-%m")

        # Síntese diária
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

        # Síntese mensal a partir da diária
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

        # Arredonda valores para deixar o JSON enxuto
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

                OUTPUT_ZIP = "dados/dados_brutos_estacao.zip"
        with zipfile.ZipFile(OUTPUT_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
            for arq in sorted(arquivos):
                zf.write(arq, arcname=os.path.basename(arq))
                
        print(f"Sucesso! {len(diario)} dias salvos em {OUTPUT_JSON}.")
    finally:
        shutil.rmtree(pasta_temp, ignore_errors=True)


if __name__ == "__main__":
    main()
