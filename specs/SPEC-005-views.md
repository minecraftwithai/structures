# SPEC-005 — Vistas

- **Status:** Done
- **Fase:** 2
- **Depende de:** SPEC-002, SPEC-004
- **Pacotes afetados:** `src/structures/core/render/`

## Contexto
A IA precisa ver por fora, por dentro e por andar.

## Objetivo
Desenhar a estrutura com as texturas, em poucos segundos.

## Escopo
- Isométrica dos quatro cantos, os quatro lados e de cima.
- `cut`: tirar o que está na frente, acima de uma altura ou fora de uma área, para ver dentro.
- Folha com duas vistas externas, um corte e as plantas dos andares, com um jogador de 1,8 bloco para comparar o tamanho.
- Marcas numeradas onde ficam as criaturas.

## Regras e comportamento
- Faces encostadas em cubo cheio não são desenhadas.
- A escala se ajusta para a imagem caber no chat.

## Critérios de aceite
- [x] CA1 O bloco da frente cobre o de trás, em todas as vistas.
- [x] CA2 O corte mostra o interior.
- [x] CA3 A mesma estrutura dá a mesma imagem.
- [x] CA4 48×48×48 cheia sai em menos de 10 segundos.

## Notas
- Os blocos são desenhados uma vez por aparência e montados do mais longe para o mais perto. 48×48×48 cheia sai em poucos segundos.
