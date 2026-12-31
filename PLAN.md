# PLAN — structures

> Ferramenta para a **IA construir estruturas de Minecraft**: torres, casas, ruínas, templos, castelos. A IA descreve a construção
> em passos, vê a construção desenhada com as texturas de verdade, corrige, e o resultado é um `.nbt` que o jogo carrega.

Documento de arquitetura e roadmap. O desenvolvimento é dividido em [SPECs](specs/README.md).

## 1. Visão geral

### 1.1 Problema
- O Minecraft guarda construções em arquivos `.nbt`, que só se fazem dentro do jogo, bloco a bloco.
- A IA consegue escrever o arquivo, mas constrói às cegas: não vê parede torta, sala sem porta nem bloco no ar.
- Os geradores prontos ("faz um castelo") dão sempre o mesmo castelo.

### 1.2 Solução

```
 pedido ──► a IA escreve a StructureSpec (paleta + passos) ──► grade de blocos ──► ligações (cercas, escadas, portas)
                 ▲                                                                       │
                 │                                                                       ▼
                 └──── a IA olha as vistas e o relatório, e corrige ◄──── vistas com as texturas do jogo + avisos
                                                                                         │
                                                                                         ▼
                                                                    .nbt + arquivos de geração no mundo ──► mod
```

**Construção livre.** Quem projeta é a IA. Disso saem quatro regras para todas as SPECs:
1. Não existe construção pronta: nada de `castle()` nem `tower()`. Os passos são formas (plantas em texto, caixas, cilindros,
   linhas) e acabamentos (trocar, desgastar, espalhar).
2. O passo mais livre é o `grid`: um desenho em texto, um caractere por bloco. Tudo que as outras formas fazem dá para fazer nele.
3. Avisos informam e nunca impedem. Se o pedido é uma ilha no ar, está certo.
4. A ferramenta não conhece nenhum mod. Blocos de mod entram pela pasta de recursos dele.

## 2. Coordenadas
- `x` cresce para o leste, `y` para cima e `z` para o sul. O bloco `0, 0, 0` é o canto noroeste, embaixo.
- `ground` é a camada que fica no lugar da grama. O que está abaixo dela é alicerce ou porão.
- Célula não pintada (`keep`) não entra no arquivo: o terreno do mundo continua ali. `air` entra e abre espaço.

## 3. Arquitetura

```
adapters (MCP) ──► application (StructureService) ──► core (puro) ──► domain
                          └──► infra (jogo instalado, recursos do mod, arquivos)
```

| Camada | Conteúdo |
|---|---|
| `domain/` | `StructureSpec`, `Step`, `BlockState`, `Report` (Pydantic, imutáveis) |
| `core/build/` | Passos → grade de blocos, giros, espelhos e ligações |
| `core/blocks/` | Estados e modelos do jogo → faces desenháveis |
| `core/render/` | Vistas: isométrica, de lado, planta e corte |
| `core/validation/` | Avisos, por registry |
| `core/export/` | NBT e arquivos de geração no mundo |
| `application/` | `StructureService` e o guia de construção |
| `infra/` | Jar do Minecraft instalado, pastas de recursos, pasta de trabalho |
| `adapters/mcp/` | Ferramentas MCP, sem regra de negócio |

## 4. Decisões
- **Nada da Mojang no repositório.** Modelos e texturas são lidos, na hora, do Minecraft que o usuário já tem. Os testes usam
  recursos inventados.
- **Nada é baixado.** Sem o jogo instalado, a ferramenta explica como apontar a pasta.
- **A versão vem do jar.** O `version.json` diz o `DataVersion` e se a pasta é `structures` (até 1.20) ou `structure` (1.21+).
- **Até 128 blocos por lado.** O limite de 48 é só do bloco de estrutura; a geração por `jigsaw` aceita peças maiores.
- **Determinismo:** mesma spec e mesma semente = mesmos bytes.

## 5. Fases
1. **MVP** (SPECs 000 a 009): construir, ver, conferir, exportar e usar pelo chat.
2. **Depois:** peças que se encaixam (vilas e masmorras com `jigsaw`), ler `.nbt` existente, vistas com luz.
