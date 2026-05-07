"""Testes do parser de renda municipal (CSV do IBGE Cidades)."""

from __future__ import annotations

from pathlib import Path

import polars as pl
import pytest

from brasil_2050.ingestion.renda_municipios import parse


@pytest.fixture
def sample_csv(tmp_path: Path) -> Path:
    content = (
        '"CD_MUN";"NM_MUN";"V06001";"V06002";"V06003";"V06004";"V06005"\n'
        '"1100015";"Alta Floresta D\'Oeste";"7668";"21331";"1,72";"2565,13";"17456222,43"\n'
        '"1100023";"Ariquemes";"34760";"96139";"1,85";"2668,81";"11560167,11"\n'
    )
    p = tmp_path / "renda.csv"
    p.write_text(content, encoding="utf-8")
    return p


def test_parse_returns_expected_rows_and_columns(sample_csv: Path):
    df = parse(sample_csv)
    assert df.height == 2
    expected = {
        "cod_ibge",
        "municipio",
        "domicilios_ocupados",
        "pessoas_residentes",
        "media_moradores_domicilio",
        "rendimento_medio_per_capita_brl",
        "rendimento_total_brl",
    }
    assert expected <= set(df.columns)


def test_parse_preserves_seven_digit_code_as_string(sample_csv: Path):
    df = parse(sample_csv)
    assert df["cod_ibge"].dtype == pl.String
    assert df["cod_ibge"][0] == "1100015"
    assert df["cod_ibge"][1] == "1100023"


def test_parse_handles_brazilian_decimals(sample_csv: Path):
    df = parse(sample_csv)
    assert df["rendimento_medio_per_capita_brl"][0] == pytest.approx(2565.13)
    assert df["rendimento_total_brl"][0] == pytest.approx(17456222.43)
    assert df["media_moradores_domicilio"][0] == pytest.approx(1.72)


def test_parse_reads_integer_columns_as_int(sample_csv: Path):
    df = parse(sample_csv)
    assert df["domicilios_ocupados"][0] == 7668
    assert df["pessoas_residentes"][0] == 21331
