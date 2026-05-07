"""Testes unitários do conector SIDRA — sem rede."""

from __future__ import annotations

from pathlib import Path

import polars as pl
import pytest

from brasil_2050.ingestion.sidra import (
    SIDRA_BASE_URL,
    _build_url,
    _cache_path,
    _load_cache,
    _parse_response,
    _save_cache,
)


class TestBuildUrl:
    def test_minimal(self):
        url = _build_url(
            table=9514,
            level="n6",
            geo="all",
            variables="all",
            periods="2022",
            classifications=None,
        )
        assert url == f"{SIDRA_BASE_URL}/t/9514/n6/all/v/all/p/2022/h/n"

    def test_with_classifications(self):
        url = _build_url(
            table=9514,
            level="n6",
            geo="all",
            variables="all",
            periods="2022",
            classifications={2: "all", 58: "all"},
        )
        assert url == (
            f"{SIDRA_BASE_URL}/t/9514/n6/all/v/all/p/2022/c2/all/c58/all/h/n"
        )

    def test_in_uf_filter_kept_with_spaces(self):
        url = _build_url(
            table=9514,
            level="n6",
            geo="in n3 12",
            variables="all",
            periods="2022",
            classifications=None,
        )
        assert "in n3 12" in url

    def test_variable_list(self):
        url = _build_url(
            table=9514,
            level="n6",
            geo="all",
            variables=[93, 94],
            periods="2022",
            classifications=None,
        )
        assert "/v/93,94/" in url

    def test_skip_header_false(self):
        url = _build_url(
            table=9514,
            level="n6",
            geo="all",
            variables="all",
            periods="2022",
            classifications=None,
            skip_header=False,
        )
        assert not url.endswith("/h/n")


class TestParseResponse:
    def test_empty(self):
        assert _parse_response([]).is_empty()

    def test_basic(self):
        payload = [
            {"D1C": "1100015", "V": "12345"},
            {"D1C": "1100023", "V": "67890"},
        ]
        df = _parse_response(payload)
        assert df.height == 2
        assert df["V"].dtype == pl.Float64
        assert df["V"].to_list() == [12345.0, 67890.0]
        assert df["D1C"].to_list() == ["1100015", "1100023"]

    @pytest.mark.parametrize("token", ["...", "-", "X", ".."])
    def test_missing_tokens_become_null(self, token):
        df = _parse_response([{"D1C": "1100015", "V": token}])
        assert df["V"].to_list() == [None]

    def test_no_v_column_passes_through(self):
        df = _parse_response([{"D1C": "1100015", "D1N": "Alta Floresta"}])
        assert df.height == 1
        assert "V" not in df.columns


class TestCache:
    def test_roundtrip(self, tmp_path: Path):
        url = "http://example.com/foo"
        payload = [{"D1C": "1100015", "V": "100"}]

        _save_cache(url, payload, tmp_path)
        loaded = _load_cache(url, tmp_path)

        assert loaded == payload

    def test_miss_returns_none(self, tmp_path: Path):
        assert _load_cache("http://example.com/bar", tmp_path) is None

    def test_path_is_deterministic(self, tmp_path: Path):
        url = "http://example.com/foo"
        assert _cache_path(url, tmp_path) == _cache_path(url, tmp_path)

    def test_distinct_urls_distinct_paths(self, tmp_path: Path):
        p1 = _cache_path("http://example.com/foo", tmp_path)
        p2 = _cache_path("http://example.com/bar", tmp_path)
        assert p1 != p2
