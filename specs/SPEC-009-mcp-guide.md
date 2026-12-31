# SPEC-009 — Servidor MCP e guia de construção

- **Status:** Review
- **Fase:** 3
- **Depende de:** SPEC-008
- **Pacotes afetados:** `src/structures/adapters/mcp/`, `src/structures/application/`

## Contexto
O uso principal é pelo chat.

## Objetivo
Ferramentas MCP e um guia que ensina a construir bem, sem dar construções prontas.

## Escopo
- `get_building_guide`, `find_blocks`, `use_resources`, `build_structure`, `patch_structure`, `view_structure`, `list_structures`, `get_structure_spec`, `export_structure`.
- Guia: planejar tamanhos, camadas, profundidade na parede, paleta, telhado, ruína, interior e conferência.

## Regras e comportamento
- A IA olha a folha antes de mostrar ao usuário.
- Só lê e grava nas pastas permitidas.

## Critérios de aceite
- [x] CA1 Todo exemplo do guia é construído sem avisos.
- [x] CA2 Os erros chegam ao chat como texto que diz o que fazer.

## Notas
- Falta usar pelo Chat em uma conversa de verdade.
