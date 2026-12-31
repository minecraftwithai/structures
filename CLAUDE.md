# CLAUDE.md — structures

Ferramenta para a IA construir estruturas de Minecraft (`.nbt`). Arquitetura em `PLAN.md`; escopo em `specs/`.

## Como trabalhar neste repo
- O trabalho é feito **por SPEC** (`specs/SPEC-XXX-*.md`). Se precisar divergir, atualize a SPEC primeiro.
- Ao terminar: rode os comandos abaixo e atualize o status em `specs/README.md` e na SPEC.

## Comandos
- Instalar: `uv sync --all-groups`
- Testes: `uv run pytest -n 6`
- Lint/format: `uv run ruff check . --fix` e `uv run ruff format .`
- Tipos: `uv run mypy src`

## Regras obrigatórias
- **Construção livre** (PLAN §1.2): não crie construções prontas, e nenhum aviso impede a gravação.
- Camadas: `domain` ← `core` ← `application` ← `adapters`; `infra` é usada por `application`. `core/` é **puro**: sem I/O.
  `tests/test_architecture.py` protege isso.
- Adapters chamam **somente** `application.StructureService`.
- Determinismo: mesma spec = mesmos bytes.
- **Nenhum arquivo da Mojang** no repositório, nem nos testes. A ferramenta não cita nenhum mod.
- Avisos novos entram pelo registry (`core/validation/registry.py`).

## Estilo de código
- Python 3.15, `mypy --strict`, Ruff (100 colunas). Código em inglês; documentação e SPECs em português.
- Docstrings estilo Google nas APIs públicas. Modelos Pydantic `frozen=True, extra="forbid"`.
- Exceções de `structures.errors`, com mensagens que dizem o que fazer: a IA lê e corrige.
- Todo exemplo do guia (`application/building_guide.md`) é executado nos testes.

## Commits
- Conventional Commits, citando a SPEC: `feat(core): add spiral stairs (SPEC-002)`.
