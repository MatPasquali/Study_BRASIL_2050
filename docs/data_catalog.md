# Catálogo de Dados — brasil_2050

Este documento lista as fontes de dados utilizadas no projeto, com IDs de tabela, granularidade, periodicidade, classificações relevantes e mapeamento por módulo analítico.

## Fontes incluídas no MVP

| Fonte | Status | Acesso |
|---|---|---|
| **SIDRA / IBGE** (15 tabelas) | ✅ MVP | API REST oficial via `httpx` |
| **Renda municipal** (IBGE site) | ✅ MVP | Download manual em `data/raw/renda_municipios/` |
| **INEP** (Censo Escolar + IDEB) | ✅ MVP | Microdados FTP / portal INEP |

## Fora do MVP (fase 2 ou descartado)

| Fonte | Razão |
|---|---|
| **DataSUS RAW (SIM/SINASC via pysus)** | Tabelas SIDRA 2609/2654 já cobrem nascimentos e óbitos com granularidade municipal. DataSUS volta só se precisarmos de causas detalhadas de óbito (CID-10) ou peso ao nascer. |
| **RAIS / CAGED** | Mercado de trabalho — não-demográfico, gigante |
| **PNAD Contínua** | Sem granularidade municipal (só UF/RM) |
| **Atlas Brasil / IDHM 2010** | Defasado; entra só como benchmark histórico |
| **MDS / Cadastro Único** | Possível adicionar quando entrarmos em inferência causal (Bolsa Família × fecundidade) |

---

## SIDRA — 15 tabelas confirmadas

### População e estrutura demográfica

| Tab | Nome | Períodos | Níveis | Classificações |
|---|---|---|---|---|
| **4709** | Pop. residente, variação absoluta 2010→2022, taxa geométrica | 2022 | N1/N2/N3/**N6** | — |
| **4714** | Pop., área territorial, densidade demográfica | 2022 | N1/N2/N3/**N6** | — |
| **1209** | Pop. por grupos de idade (histórico) | **1872-2022** | N1/N2/N3 ⚠️ sem N6 | c58: Grupo idade (15 cat) |
| **9514** | Pop. residente por sexo × idade | 2022 | N1/N2/N3/**N6** | c2 Sexo (3), c287 Idade (134), c286 Forma decl. (3) |
| **9515** | Índice de envelhecimento, idade mediana, razão de sexo | 2022 | N1/N2/N3/**N6** | — (indicadores prontos) |

### Cor ou raça

| Tab | Nome | Períodos | Níveis | Classificações |
|---|---|---|---|---|
| **9605** | Pop. por cor ou raça nos Censos | 2010, 2022 | N1/N2/N3/**N6**/N131/N134 | c86 Cor ou raça (6) |
| **9606** | Pop. por cor × sexo × idade | 2010, 2022 | N1/N2/N3/**N6**/N131/N134 | c86, c2, c287 |

### Educação / alfabetização

| Tab | Nome | Períodos | Níveis | Classificações |
|---|---|---|---|---|
| **9542** | Pessoas 15+ alfabetizadas por sexo × raça × idade | 2022 | N1/N2/N3/**N6** | c59, c2, c86, c287 (60 cat) |
| **9543** | Taxa de alfabetização (15+) | 2022 | N1/N2/N3/**N6** | c2, c86, c287 |

### Registro civil — nascimentos e óbitos

| Tab | Nome | Períodos | Níveis | Classificações |
|---|---|---|---|---|
| **6740** | Pessoas até 5 anos por registro de nascimento | 2010, 2022 | N1-N3/**N6**/N8/N9/N23 | c297, c86, c287 |
| **2609** | **Nascidos vivos** por ano, idade da mãe, sexo, mun. residência | **2003-2024** | N1-N3/**N6**/N7/N13/N14 + RIs | c232 Ano, c240 Idade mãe, c2 |
| **2654** | **Óbitos** por mês, natureza, sexo, idade, mun. residência | **2003-2024** | N1-N3/**N6**/N7/N13/N14 + RIs | c244, c1836, c2, c260, c257 |

### Domicílios

| Tab | Nome | Períodos | Níveis | Classificações |
|---|---|---|---|---|
| **9866** | Domicílios não ocupados por espécie e tipo | 2022 | N1/N2/N3/**N6** | c3, c125 |

### Projeções e PIB

| Tab | Nome | Períodos | Níveis | Classificações |
|---|---|---|---|---|
| **7358** | Projeções por sexo × idade (revisão 2018) | até 2070 | N1/N2/N3 ⚠️ sem N6 | c2, c287, **c1933 Ano (61)** |
| **5938** | PIB municipal + valor adicionado por setor | 2002-2023 | N1-N3/**N6**/N8/N9 | — (mas **46 variáveis**) |

---

## Mapeamento por módulo analítico

| Módulo | Tabelas SIDRA | Outras fontes |
|---|---|---|
| **1 — Pirâmide etária e envelhecimento** | 9514, 9515, 1209, 4709 | — |
| **2 — Migração e municípios em colapso** | 4709, 4714, 9866 | — |
| **3 — Fecundidade e composição familiar** | 2609, 6740 | INEP (escolaridade feminina como input causal) |
| **4 — Desigualdade regional multidimensional** | 9542, 9543, 9605, 9606, 5938 | Renda municipal, INEP (IDEB) |
| **5 — Cenários 2030/2050** | 7358 + tudo do Módulo 1 + 2609 + 2654 | — |

---

## Renda municipal (não-SIDRA)

Arquivos baixados manualmente do site do IBGE, depositados em `data/raw/renda_municipios/`.

**Fonte:** página de panorama do Censo 2022 / portal IBGE Cidades (a confirmar nos arquivos).

**Pipeline previsto:** parser dedicado em `src/brasil_2050/ingestion/renda_municipios.py` que normaliza para o mesmo schema dos parquets SIDRA (`cod_ibge` String 7 dígitos, valores numéricos).

---

## INEP

A detalhar quando formos atacar o Módulo 3/4. Bases-âncora:

- **Censo Escolar** — microdados anuais (escolas, matrículas, docentes, infraestrutura) — agregação por município via `cod_municipio` da escola
- **IDEB** — Índice de Desenvolvimento da Educação Básica — disponível por escola/município/UF

**Acesso:** download em ZIP/CSV a partir do portal INEP.

---

## Convenções do projeto

- **Chave de join universal:** `cod_ibge` como String de 7 dígitos. DataSUS (futuro) usa 6 — normalizar no ETL.
- **Persistência limpa:** Parquet em `data/raw/{fonte}/{nome_amigavel}.parquet` (gitignored — versionado por DVC numa fase futura).
- **Cache de API:** JSON em `data/raw/sidra/cache/{hash_url}.json` (gitignored).
- **Escolha de períodos:**
  - Censo: 2022 como linha de base; 2010 quando houver série (9605, 9606, 6740) para cálculo de Δ.
  - Registro civil (2609/2654): pegar 2003-2024 inteiro — base ampla para tábuas de vida e taxas longitudinais.
  - PIB (5938): 2010-2023 (alinha com janela do Censo).
  - Projeções (7358): completa, até 2070.

---

## Pendências de validação

Antes de chamar `fetch_table` para cada uma, vale rodar `fetch_metadata(table)` e confirmar IDs específicos das classificações que vamos filtrar. Em particular:

- **5938 (PIB)** — escolher subset entre as 46 variáveis (PIB total, PIB per capita, valor adicionado por setor)
- **9514 (pop por sexo×idade)** — decidir entre c287 com 134 categorias (idade simples) ou subset quinquenal
- **2609/2654 (registro civil)** — categorias de período e idade da mãe a usar
