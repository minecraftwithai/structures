# SPEC-006 — Avisos

- **Status:** Done
- **Fase:** 2
- **Depende de:** SPEC-002, SPEC-004
- **Pacotes afetados:** `src/structures/core/validation/`

## Contexto
Erros comuns: bloco no ar, sala sem entrada, tocha sem apoio.

## Objetivo
Medir e contar para a IA, sem impedir nada.

## Escopo
- Bloco ou estado que não existe na versão.
- Partes soltas no ar.
- Salas sem entrada, e baús ou criaturas aonde o jogador não chega.
- Tocha, tapete, escada de mão e planta sem apoio; areia e cascalho sem nada embaixo.
- O que foi cortado por sair da grade, e passo que não pintou nada.

## Regras e comportamento
- Cada aviso diz onde, quantos e o que tentar.
- Um aviso por assunto, com até cinco posições.

## Critérios de aceite
- [x] CA1 Cada regra aponta o seu caso e fica quieta numa casa simples correta.
- [x] CA2 Uma sala fechada é achada; com porta ou escada, não.

## Notas
- Partes que se tocam só pela quina contam como juntas: ruínas e escadas em espiral são assim.
