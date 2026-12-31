# SPEC-000 — Bootstrap do projeto

- **Status:** Done
- **Fase:** 0
- **Depende de:** —
- **Pacotes afetados:** `pyproject.toml`, `src/structures/`, `tests/`

## Contexto
Mesma base do texture-gen e do anima3d: uv, Ruff, mypy estrito e pytest.

## Objetivo
Projeto instalável, com as camadas do PLAN §3 protegidas por teste.

## Escopo
- Pacote `structures`, comando `structures-mcp`.
- Teste de arquitetura: quem pode importar quem, e nada de I/O em `core/`.

## Critérios de aceite
- [x] CA1 `uv run ruff check .`, `uv run mypy src` e `uv run pytest` passam.
- [x] CA2 Import proibido e I/O em `core/` são apontados pelo teste.

## Notas
- —
