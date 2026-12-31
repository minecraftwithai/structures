# SPEC-003 — Ligações entre blocos

- **Status:** Done
- **Fase:** 1
- **Depende de:** SPEC-002
- **Pacotes afetados:** `src/structures/core/build/`

## Contexto
No jogo, cerca, muro, vidraça e escada mudam de forma pelo vizinho. No arquivo, isso precisa estar escrito.

## Objetivo
A IA escreve só `oak_fence` ou `oak_door`, e a ferramenta completa.

## Escopo
- Cercas, grades, vidraças e muros (com altura e pilar).
- Cantos de escada.
- A metade de cima de portas e de plantas altas, e o pé da cama.
- Vinhas ligadas à parede em que encostam.

## Regras e comportamento
- O que a IA escreveu no estado vale mais que o cálculo.

## Critérios de aceite
- [x] CA1 Fileira de cercas liga só no sentido dela, e a ponta não liga no ar.
- [x] CA2 Duas escadas em canto dão a forma de canto do jogo.
- [x] CA3 Porta escrita uma vez sai com as duas metades.

## Notas
- Conferido em 2026-12-31 no Minecraft 1.20.1: uma amostra com as ligações lado a lado foi colocada pelo jogo e comparada bloco a bloco. Só diferiram plantas sem apoio, que o relatório já apontava.
