# SPEC-001 — `StructureSpec`: paleta e passos

- **Status:** Done
- **Fase:** 1
- **Depende de:** SPEC-000
- **Pacotes afetados:** `src/structures/domain/`

## Contexto
A IA escreve JSON. O formato precisa ser curto para uma torre e suficiente para um castelo.

## Objetivo
Um formato imutável e validado, com erros que ensinam a corrigir.

## Escopo
- `palette`: nome curto → bloco (`stone_bricks`, `mod:block`, `oak_stairs[facing=east]`) ou mistura com pesos.
- `steps`: formas e acabamentos, em ordem; o de baixo é pintado por cima.
- Em qualquer passo: `on` (só troca estes blocos), `chance`, `repeat`, `spin` (cópias giradas em volta de um centro) e `mirror`.
- `contents`: dados de um bloco, como a tabela de saque de um baú. `entities`: criaturas.
- `worldgen`: biomas e distância entre uma e outra, opcional.
- `keep` apaga o que foi pintado e deixa o terreno do mundo; `air` abre espaço.

## Regras e comportamento
- Bloco sem `:` é do `minecraft`.
- Tamanho de 1 a 128 por lado.
- Nome de paleta com um caractere pode ser usado nas linhas do `grid`; `.` e espaço não pintam.

## Critérios de aceite
- [x] CA1 Bloco com estado é lido e escrito igual.
- [x] CA2 Campo desconhecido, bloco mal escrito e nome fora da paleta dão erro que diz o que fazer.
- [x] CA3 Mistura com peso zero ou vazia dá erro.

## Notas
- `ground` diz qual camada fica no lugar da grama; o que está abaixo é porão.
