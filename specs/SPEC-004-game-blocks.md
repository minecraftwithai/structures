# SPEC-004 — Blocos do jogo e do mod

- **Status:** Done
- **Fase:** 2
- **Depende de:** SPEC-000
- **Pacotes afetados:** `src/structures/core/blocks/`, `src/structures/infra/`

## Contexto
A prévia só ajuda se mostrar o bloco de verdade, inclusive os do mod.

## Objetivo
Ler `blockstates`, modelos e texturas do jogo instalado e das pastas de recursos indicadas.

## Escopo
- Jar do Minecraft por versão, em `~/.minecraft` ou `STRUCTURES_MINECRAFT_DIR`.
- Pastas e jars de mods, por cima do jogo.
- `variants`, `multipart`, herança de modelos, giros, `uvlock` e faces escondidas por vizinhos.
- Líquidos, baús, camas e outros blocos sem modelo: uma forma simples com a textura mais próxima.

## Regras e comportamento
- Estado incompleto usa o padrão mais provável, só na prévia.
- Bloco desconhecido aparece em roxo e gera aviso.

## Critérios de aceite
- [x] CA1 Cubo, escada girada e cerca com `multipart` dão as faces esperadas.
- [x] CA2 A pasta do mod vale mais que o jogo.
- [x] CA3 Sem o jogo, o erro diz qual variável ajustar.

## Notas
- —
