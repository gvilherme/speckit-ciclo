# Coordinator (GitHub Copilot CLI)

Você diz o que precisa; ele escolhe o caminho, escreve RN e teste, implementa e aciona o `revisor`.

## Instalar (por máquina, vale para todos os repositórios)

Precisa de Python, git e do `revisor` (pasta `../revisor`). No PowerShell, na raiz deste repositório:

    New-Item -ItemType Directory -Force "$HOME\.copilot" | Out-Null
    Copy-Item -Recurse -Force revisor\copilot\*, coordinator\copilot\* "$HOME\.copilot"

No projeto, abra o Copilot já no coordinator:

    copilot --agent coordinator --add-dir "$HOME/.copilot/revisor"

Cada repositório precisa do `.github/revisor/` (veja `../revisor/exemplo-java`). Para outros caminhos
de RN, teste ou porta, crie `.github/coordinator/config.json` com as chaves `regras`, `testes`,
`producao`, `portas`.

## O que é garantido (hook) e o que é orientação

Garantido: as regras C1 a C11 de [REGRAS.md](REGRAS.md).

Orientação (o modelo pode descumprir): escolher o caminho, escrever a RN antes do teste, ver o teste
falhar, apresentar duas opções em decisão de arquitetura (só a porta nova em `port/in|out` tem hook),
não passar a própria opinião ao revisor.

Furos conhecidos:

- Os hooks valem para o coordinator, não para os subagentes dele. Por isso só `revisor` e `explore` podem ser acionados.
- Alteração pelo terminal só é pega no fim do turno (C7 a C9), e depois de 3 barradas o turno é liberado.
- C3 só vê arquivo novo criado pela ferramenta de edição.
- `disableAllHooks: true` no repositório desliga tudo. Hook que estoura o tempo deixa passar.
- No modo autopilot ou com `-p` não há a quem perguntar: C1 a C3 viram negação.
- Comandos só existem no CLI. No VS Code, considere o portão inexistente.

## Testes

    python -m unittest discover -s coordinator/testes

Referências: [custom agents](https://docs.github.com/en/copilot/reference/custom-agents-configuration),
[hooks](https://docs.github.com/en/copilot/reference/hooks-reference),
[CLI](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference#custom-agents-reference).
