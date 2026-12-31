# SPEC-002 — Passos → grade de blocos

- **Status:** Done
- **Fase:** 1
- **Depende de:** SPEC-001
- **Pacotes afetados:** `src/structures/core/build/`

## Contexto
Cada passo vira uma lista de células. As cópias e os filtros valem para todos.

## Objetivo
Construir a grade de qualquer spec, sempre igual para a mesma semente.

## Escopo
- `grid`: planta (`floor`) ou fachada vista de fora (`north`, `south`, `east`, `west`), com altura ou espessura, ou várias camadas.
- `box`, `cylinder` (também cone e anel), `ellipsoid` (também cúpula) e `path` (linha grossa por vários pontos).
- `spiral`: degraus em volta de um centro. `roof`: telhado de duas ou quatro águas.
- `replace`: troca blocos, solto ou em manchas. `erode`: ruína, mais forte no alto. `scatter`: musgo, trepadeira e grama sobre faces livres.
- `paste`: outra estrutura já feita, com giro.

## Regras e comportamento
- Girar e espelhar também muda `facing`, `axis`, `rotation`, as ligações e a forma da escada.
- O que sai da grade é cortado e contado no relatório.

## Critérios de aceite
- [x] CA1 Uma fachada desenhada aparece no lado certo, com a esquerda à esquerda de quem olha.
- [x] CA2 `spin` de quatro voltas volta ao começo, também nos estados (propriedade).
- [x] CA3 Mesma semente dá a mesma grade; outra semente muda a mistura.
- [x] CA4 `on` nunca troca outro bloco.
- [x] CA5 Colar girado é igual a construir e girar.

## Notas
- `path` tem `flat`, para estradas e rios de um bloco de altura.
- A sorte de cada passo depende do `id` e da posição: corrigir um passo não muda os outros.
