"""Testes do ingest da tabela SIDRA 4709 — sem rede."""

from __future__ import annotations

import polars as pl

from brasil_2050.ingestion.tables.populacao_municipal_2022 import transform


def _sample_raw() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "D1C": [
                "1100015", "1100015", "1100015",
                "1100023", "1100023", "1100023",
            ],
            "D1N": [
                "Alta Floresta", "Alta Floresta", "Alta Floresta",
                "Ariquemes", "Ariquemes", "Ariquemes",
            ],
            "D2C": ["93", "5936", "10605", "93", "5936", "10605"],
            "V": [22516.0, 100.0, 0.05, 109523.0, 200.0, 0.18],
        }
    )


def test_transform_consolidates_to_one_row_per_municipality():
    out = transform(_sample_raw())
    assert out.height == 2


def test_transform_renames_and_includes_expected_columns():
    out = transform(_sample_raw())
    assert {
        "cod_ibge",
        "municipio",
        "populacao_2022",
        "var_absoluta_2010_2022",
        "taxa_crescimento_geom_pct",
    } <= set(out.columns)


def test_transform_assigns_correct_dtypes():
    out = transform(_sample_raw())
    assert out["cod_ibge"].dtype == pl.String
    assert out["populacao_2022"].dtype == pl.Int64
    assert out["var_absoluta_2010_2022"].dtype == pl.Int64
    assert out["taxa_crescimento_geom_pct"].dtype == pl.Float64


def test_transform_preserves_values():
    out = transform(_sample_raw()).sort("cod_ibge")
    row = out.row(0, named=True)
    assert row["cod_ibge"] == "1100015"
    assert row["populacao_2022"] == 22516
    assert row["var_absoluta_2010_2022"] == 100
    assert abs(row["taxa_crescimento_geom_pct"] - 0.05) < 1e-9


def test_transform_handles_empty_input():
    assert transform(pl.DataFrame()).is_empty()
