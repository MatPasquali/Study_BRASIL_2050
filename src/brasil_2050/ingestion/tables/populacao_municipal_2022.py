"""Ingest da tabela SIDRA 4709.

Tabela: "População residente, Variação absoluta de população residente e Taxa
de crescimento geométrico" — por município, Censo 2022.

Saída em ``data/raw/sidra/populacao_municipal_2022.parquet`` no schema:
    cod_ibge (String, 7 dígitos), municipio (String),
    populacao_2022 (Int64),
    var_absoluta_2010_2022 (Int64),
    taxa_crescimento_geom_pct (Float64).

Uma linha por município (5.570 esperadas).
"""

from __future__ import annotations

from pathlib import Path

import polars as pl

from brasil_2050.ingestion.sidra import fetch_all_municipios

TABLE_ID = 4709
DEFAULT_OUTPUT = Path("data/raw/sidra/populacao_municipal_2022.parquet")

# Códigos de variável da tabela 4709 (confirmados via fetch_metadata).
VAR_COLUMN_MAP = {
    "93": "populacao_2022",
    "5936": "var_absoluta_2010_2022",
    "10605": "taxa_crescimento_geom_pct",
}


def transform(df_raw: pl.DataFrame) -> pl.DataFrame:
    """Pivota a resposta longa do SIDRA em wide-format por município.

    A tabela 4709 não tem classificações, então cada município gera uma linha
    por variável (3 ao todo). Esta função consolida em uma linha por município.
    """
    if df_raw.is_empty():
        return df_raw

    df_long = df_raw.select(
        pl.col("D1C").cast(pl.String).alias("cod_ibge"),
        pl.col("D1N").alias("municipio"),
        pl.col("D2C").alias("var_id"),
        pl.col("V").alias("valor"),
    )

    df_wide = df_long.pivot(
        on="var_id",
        index=["cod_ibge", "municipio"],
        values="valor",
        aggregate_function="first",
    )

    df_wide = df_wide.rename(
        {k: v for k, v in VAR_COLUMN_MAP.items() if k in df_wide.columns}
    )

    casts: list[pl.Expr] = []
    if "populacao_2022" in df_wide.columns:
        casts.append(pl.col("populacao_2022").cast(pl.Int64, strict=False))
    if "var_absoluta_2010_2022" in df_wide.columns:
        casts.append(pl.col("var_absoluta_2010_2022").cast(pl.Int64, strict=False))
    if "taxa_crescimento_geom_pct" in df_wide.columns:
        casts.append(pl.col("taxa_crescimento_geom_pct").cast(pl.Float64, strict=False))
    if casts:
        df_wide = df_wide.with_columns(casts)

    return df_wide


def ingest(output_path: Path | None = None) -> Path:
    """Busca a tabela 4709 para todos os municípios e salva como parquet."""
    df_raw = fetch_all_municipios(table=TABLE_ID, periods="2022")
    df_clean = transform(df_raw)

    output = output_path or DEFAULT_OUTPUT
    output.parent.mkdir(parents=True, exist_ok=True)
    df_clean.write_parquet(output)
    return output


def main() -> None:
    import sys

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    path = ingest()
    df = pl.read_parquet(path)
    print(f"Salvo em: {path}")
    print(f"Linhas: {df.height}")
    print(f"Colunas: {df.columns}")
    print(df.head())


if __name__ == "__main__":
    main()
