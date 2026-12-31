# SPECs — structures

Cada SPEC é uma unidade entregável: escopo fechado e critérios de aceite que viram testes.
**A SPEC é a fonte da verdade**: se a implementação precisar divergir, atualize a SPEC primeiro.

Arquitetura geral: [`../PLAN.md`](../PLAN.md).

| SPEC | Título | Fase | Depende de | MVP | Status |
|---|---|---|---|---|---|
| [000](SPEC-000-bootstrap.md) | Bootstrap do projeto | 0 | — | ✅ | Done |
| [001](SPEC-001-structure-spec.md) | `StructureSpec`: paleta e passos | 1 | 000 | ✅ | Done |
| [002](SPEC-002-build.md) | Passos → grade de blocos | 1 | 001 | ✅ | Done |
| [003](SPEC-003-connections.md) | Ligações entre blocos | 1 | 002 | ✅ | Done |
| [004](SPEC-004-game-blocks.md) | Blocos do jogo e do mod | 2 | 000 | ✅ | Done |
| [005](SPEC-005-views.md) | Vistas | 2 | 002, 004 | ✅ | Done |
| [006](SPEC-006-checks.md) | Avisos | 2 | 002, 004 | ✅ | Done |
| [007](SPEC-007-export.md) | Exportar para o jogo | 3 | 002 | ✅ | Done |
| [008](SPEC-008-service.md) | `StructureService` | 3 | 005, 006, 007 | ✅ | Done |
| [009](SPEC-009-mcp-guide.md) | Servidor MCP e guia de construção | 3 | 008 | ✅ | Review |
| 010 | Peças que se encaixam (`jigsaw`) | 4 | 009 | — | Todo |
| 011 | Ler um `.nbt` existente | 4 | 009 | — | Todo |
| 012 | Conferir a luz e onde nascem monstros | 4 | 009 | — | Todo |

Status possíveis: `Todo` → `In progress` → `Review` → `Done`. As SPECs 010 a 012 serão escritas depois do MVP.

## Definição de pronto (vale para toda SPEC)
- [ ] Critérios de aceite cobertos por testes que passam. Os marcados como *manual* têm o resultado nas Notas.
- [ ] `uv run ruff check .`, `uv run ruff format --check .` e `uv run mypy src` limpos.
- [ ] Docstrings nas APIs públicas novas.
- [ ] Status atualizado nesta tabela e na SPEC.
