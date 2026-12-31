# structures

Deixa a IA **construir estruturas de Minecraft** (Java) a partir da sua descrição: "uma torre redonda em ruínas, com um porão".
Funciona com os blocos do jogo e com os do seu mod.

A IA escreve a construção em passos, olha a prévia com as texturas do jogo (por fora, por dentro e a planta de cada andar),
corrige e entrega:
- uma **imagem** para você aprovar;
- o **`.nbt`** que o jogo carrega, com baús e criaturas;
- se você pedir, os **arquivos para ela nascer no mundo**, na pasta do seu mod.

É irmã do [texture-gen](https://github.com/minecraftwithai/texture-gen) (texturas e modelos) e do
[anima3d](https://github.com/minecraftwithai/anima3d) (animações).

## Instalar

Precisa do [uv](https://docs.astral.sh/uv/) e do Minecraft instalado e aberto uma vez na versão que você usa: as texturas da prévia
são lidas dele. Nada do jogo vem neste repositório.

```bash
uv sync
```

### Aba Chat do app do Claude
Em Configurações → Desenvolvedor → Editar configuração, junte ao `mcpServers`:

```json
{
  "mcpServers": {
    "structures": {
      "command": "/caminho/para/structures/.venv/bin/structures-mcp",
      "env": {"STRUCTURES_WORKDIR": "/caminho/para/structures-out"}
    }
  }
}
```

Feche o app por completo e abra de novo.

### Claude Code

```bash
claude mcp add structures -- /caminho/para/structures/.venv/bin/structures-mcp
```

## Configurar

| Variável | Para quê | Padrão |
|---|---|---|
| `STRUCTURES_WORKDIR` | Onde gravar | `~/structures-out` |
| `STRUCTURES_MINECRAFT_DIR` | Onde está o jogo | `~/.minecraft` |
| `STRUCTURES_ALLOWED_DIRS` | Pastas que a ferramenta pode ler e gravar | a sua pasta pessoal |

## Limites
- Até 128 blocos por lado.
- Baús, camas, placas e outros blocos que o jogo desenha por código aparecem simplificados na prévia.
- A prévia não mostra luz nem sombra de verdade.

## Desenvolver
O projeto anda por [SPECs](specs/README.md); a arquitetura está no [PLAN.md](PLAN.md) e as regras no [CLAUDE.md](CLAUDE.md).
Licença [MIT](LICENSE).
