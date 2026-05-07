"""Conector para a API SIDRA do IBGE.

API base: https://apisidra.ibge.gov.br/values/

Padrão de URL:
    /values/t/{table}/n{level}/{geo}/v/{vars}/p/{periods}/c{class}/{cats}/h/n

Convenções relevantes:
    - {table}    ID numérico da tabela (ex.: 9514).
    - {level}    Nível geográfico: n1=Brasil, n3=UF, n6=Município, etc.
    - {geo}      "all", lista CSV de códigos, ou expressão "in n3 12"
                 (todos os municípios da UF 12 - Acre).
    - {vars}     "all" ou IDs de variáveis separados por vírgula.
    - {periods}  "last" ou códigos de período (ex.: "2022", "201001-201012").
    - /c{n}/{x}  Filtros de classificação.
    - /h/n       Suprime a primeira linha de cabeçalho descritivo.

Limite prático: consultas com level="n6" e geo="all" tendem a estourar o
tamanho de resposta da API. Para varrer todos os municípios use
``fetch_all_municipios``, que faz chunking automático por UF.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

import httpx
import polars as pl

SIDRA_BASE_URL = "https://apisidra.ibge.gov.br/values"
SIDRA_METADATA_URL = "https://servicodados.ibge.gov.br/api/v3/agregados/{table}/metadados"
DEFAULT_TIMEOUT = 60.0
DEFAULT_RETRIES = 3
DEFAULT_BACKOFF = 2.0

UF_CODES: tuple[str, ...] = (
    "11", "12", "13", "14", "15", "16", "17",
    "21", "22", "23", "24", "25", "26", "27", "28", "29",
    "31", "32", "33", "35",
    "41", "42", "43",
    "50", "51", "52", "53",
)

MISSING_TOKENS: frozenset[str] = frozenset({"...", "-", "X", ".."})


class SidraError(Exception):
    """Erro ao consultar a API SIDRA."""


def _build_url(
    *,
    table: int,
    level: str,
    geo: str,
    variables: str | list[int],
    periods: str,
    classifications: dict[int, str] | None,
    skip_header: bool = True,
) -> str:
    """Monta uma URL para a API SIDRA segundo a convenção de path-segments."""
    var_part = (
        variables
        if isinstance(variables, str)
        else ",".join(str(v) for v in variables)
    )

    parts: list[str] = [
        SIDRA_BASE_URL,
        "t", str(table),
        level, geo,
        "v", var_part,
        "p", periods,
    ]

    if classifications:
        for class_id, categories in classifications.items():
            parts.extend([f"c{class_id}", categories])

    if skip_header:
        parts.extend(["h", "n"])

    return "/".join(parts)


def _parse_response(payload: list[dict[str, Any]]) -> pl.DataFrame:
    """Converte resposta JSON do SIDRA (com /h/n) em DataFrame polars.

    Trata "...", "-", "X", ".." como nulos na coluna `V` e a converte para
    Float64. As demais colunas (NC, NN, D1C, D1N, ...) permanecem como String.
    """
    if not payload:
        return pl.DataFrame()

    df = pl.DataFrame(payload)

    if "V" in df.columns:
        df = df.with_columns(
            pl.when(pl.col("V").is_in(list(MISSING_TOKENS)))
            .then(None)
            .otherwise(pl.col("V"))
            .cast(pl.Float64, strict=False)
            .alias("V")
        )

    return df


def _cache_path(url: str, cache_dir: Path) -> Path:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
    return cache_dir / f"{digest}.json"


def _load_cache(url: str, cache_dir: Path) -> list[dict[str, Any]] | None:
    path = _cache_path(url, cache_dir)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _save_cache(url: str, payload: list[dict[str, Any]], cache_dir: Path) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    _cache_path(url, cache_dir).write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8"
    )


def _request_with_retry(
    client: httpx.Client,
    url: str,
    *,
    retries: int,
    backoff: float,
) -> list[dict[str, Any]]:
    """GET com retry exponencial. Lança SidraError ao esgotar tentativas."""
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            resp = client.get(url)
            resp.raise_for_status()
            payload = resp.json()

            if isinstance(payload, dict):
                msg = payload.get("msg") or "Resposta inesperada da API."
                raise SidraError(f"SIDRA: {msg}")

            return payload

        except (httpx.HTTPError, json.JSONDecodeError, SidraError) as exc:
            last_exc = exc
            if attempt < retries - 1:
                time.sleep(backoff ** attempt)

    raise SidraError(f"Falha após {retries} tentativas: {last_exc}") from last_exc


def fetch_table(
    table: int,
    *,
    level: str = "n6",
    geo: str = "all",
    variables: str | list[int] = "all",
    periods: str = "last",
    classifications: dict[int, str] | None = None,
    cache_dir: Path | str | None = "data/raw/sidra/cache",
    timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    backoff: float = DEFAULT_BACKOFF,
    client: httpx.Client | None = None,
) -> pl.DataFrame:
    """Busca dados de uma tabela SIDRA.

    Args:
        table: ID numérico da tabela.
        level: nível geográfico no formato "nN".
        geo: códigos geográficos. "all", lista CSV ou expressão "in n3 12".
        variables: "all" ou lista de IDs de variáveis.
        periods: "last" ou códigos de período.
        classifications: filtros de classificação {id: codigos}.
        cache_dir: diretório de cache local. None desabilita cache.
        timeout: timeout HTTP em segundos.
        retries: número de tentativas em caso de falha transitória.
        backoff: base do backoff exponencial entre retries.
        client: httpx.Client opcional reutilizável (chunking).

    Returns:
        DataFrame polars com colunas raw da API. `V` em Float64; demais em
        String. DataFrame vazio se a consulta não retornou dados.
    """
    url = _build_url(
        table=table,
        level=level,
        geo=geo,
        variables=variables,
        periods=periods,
        classifications=classifications,
    )

    cache_path = Path(cache_dir) if cache_dir else None

    if cache_path is not None:
        cached = _load_cache(url, cache_path)
        if cached is not None:
            return _parse_response(cached)

    owns_client = client is None
    if owns_client:
        client = httpx.Client(timeout=timeout, follow_redirects=True)

    try:
        payload = _request_with_retry(client, url, retries=retries, backoff=backoff)
    finally:
        if owns_client:
            client.close()

    if cache_path is not None:
        _save_cache(url, payload, cache_path)

    return _parse_response(payload)


def fetch_all_municipios(
    table: int,
    *,
    variables: str | list[int] = "all",
    periods: str = "last",
    classifications: dict[int, str] | None = None,
    cache_dir: Path | str | None = "data/raw/sidra/cache",
    timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    backoff: float = DEFAULT_BACKOFF,
    uf_codes: tuple[str, ...] = UF_CODES,
) -> pl.DataFrame:
    """Busca dados municipais varrendo todas as UFs e concatena o resultado.

    Necessário porque a consulta combinada para os 5.570 municípios costuma
    estourar o limite de resposta da API.
    """
    dfs: list[pl.DataFrame] = []
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        for uf in uf_codes:
            df = fetch_table(
                table=table,
                level="n6",
                geo=f"in n3 {uf}",
                variables=variables,
                periods=periods,
                classifications=classifications,
                cache_dir=cache_dir,
                retries=retries,
                backoff=backoff,
                client=client,
            )
            if not df.is_empty():
                dfs.append(df)

    if not dfs:
        return pl.DataFrame()

    return pl.concat(dfs, how="vertical_relaxed")


def fetch_metadata(
    table: int,
    *,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict[str, Any]:
    """Busca metadados de uma tabela SIDRA: variáveis, classificações, períodos.

    Útil para descobrir os IDs corretos antes de chamar `fetch_table`.
    Endpoint: API v3 de agregados (separada da API SIDRA principal).
    """
    url = SIDRA_METADATA_URL.format(table=table)
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        resp = client.get(url)
        resp.raise_for_status()
        return resp.json()


def _smoke_test() -> None:
    """Smoke test contra a API real — população do Acre por sexo (Censo 2022).

    Tabela 9514 ("População residente, por sexo, idade e forma de declaração
    da idade"). Usa só a classificação c2 (Sexo) — c287 (Idade) tem 134
    categorias e geraria volume desproporcional para um smoke test.
    """
    import sys

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    df = fetch_table(
        table=9514,
        level="n6",
        geo="in n3 12",
        variables="all",
        periods="2022",
        classifications={2: "all"},
    )
    print(f"Linhas retornadas: {df.height}")
    print(f"Colunas: {df.columns}")
    if not df.is_empty():
        print(df.head())


if __name__ == "__main__":
    _smoke_test()
