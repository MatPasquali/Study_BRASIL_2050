"""Parser do CSV de rendimento por município (Censo 2022, IBGE).

Entrada: ``data/raw/renda_municipios/Agregados_por_municipios_renda_responsavel_BR.csv``
Saída:   ``data/raw/renda_municipios/renda_responsavel_2022.parquet``

CSV no padrão BR: separador ``;``, decimal ``,``, encoding UTF-8.

Os códigos ``V06xxx`` vêm do dicionário do Censo 2022. Os nomes amigáveis
abaixo são palpites baseados nos valores observados — a confirmar com o
codebook oficial do IBGE.
"""

from __future__ import annotations

import io
from pathlib import Path

import polars as pl

DEFAULT_INPUT = Path(
    "data/raw/renda_municipios/Agregados_por_municipios_renda_responsavel_BR.csv"
)
DEFAULT_OUTPUT = Path("data/raw/renda_municipios/renda_responsavel_2022.parquet")

COLUMN_MAP = {
    "CD_MUN": "cod_ibge",
    "NM_MUN": "municipio",
    "V06001": "domicilios_ocupados",
    "V06002": "pessoas_residentes",
    "V06003": "media_moradores_domicilio",
    "V06004": "rendimento_medio_per_capita_brl",
    "V06005": "rendimento_total_brl",
}


def parse(input_path: Path | None = None, encoding: str = "latin-1") -> pl.DataFrame:
    """Lê o CSV e devolve um DataFrame com nomes e tipos padronizados.

    O IBGE distribui o CSV em Latin-1 (default). Como o polars só lê UTF-8
    direto, re-codificamos em memória antes de passar para o parser.
    """
    path = input_path or DEFAULT_INPUT

    text = path.read_text(encoding=encoding)
    buf = io.BytesIO(text.encode("utf-8"))

    df = pl.read_csv(
        buf,
        separator=";",
        decimal_comma=True,
        schema_overrides={"CD_MUN": pl.String},
    )

    df = df.rename({k: v for k, v in COLUMN_MAP.items() if k in df.columns})
    return df


def ingest(
    input_path: Path | None = None,
    output_path: Path | None = None,
) -> Path:
    df = parse(input_path)
    output = output_path or DEFAULT_OUTPUT
    output.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(output)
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
