# SPEC-007 — Exportar para o jogo

- **Status:** Done
- **Fase:** 3
- **Depende de:** SPEC-002
- **Pacotes afetados:** `src/structures/core/export/`, `src/structures/infra/`

## Contexto
O jogo lê NBT comprimido. Para nascer no mundo, um mod precisa de mais quatro arquivos.

## Objetivo
Gravar o `.nbt` e, se pedido, os arquivos de geração, na pasta certa da versão.

## Escopo
- NBT próprio: escrever e ler.
- `data/<mod>/structures/` (ou `structure/` a partir da 1.21).
- Estrutura `jigsaw` de uma peça, grupo, conjunto e etiqueta de biomas.

## Regras e comportamento
- Não troca arquivo que mudou fora da ferramenta sem `overwrite`.
- Só grava em pasta de recursos (que tenha `assets/`, `data/` ou `pack.mcmeta`).

## Critérios de aceite
- [x] CA1 O arquivo gravado é lido de volta igual, com estados, dados e criaturas.
- [x] CA2 Mesma spec dá os mesmos bytes.
- [x] CA3 *Manual:* o Minecraft 1.20.1 carrega e coloca a estrutura.

## Notas
- CA3 conferido em 2026-12-31 no servidor de testes do 1.20.1: seis estruturas colocadas, a maior com 4.430 posições, todas iguais ao arquivo; baús com saque e criaturas presentes. A geração (`jigsaw`) deu um começo válido, com a camada `ground` na altura da grama.
