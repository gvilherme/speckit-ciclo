# Agente revisor para o Copilot CLI

## Instalar (uma vez por máquina, vale para todos os repositórios)

    cp -r copilot/. ~/.copilot/                            # macOS e Linux
    Copy-Item copilot\* $HOME\.copilot -Recurse -Force    # Windows (PowerShell)

Precisa de Python no PATH (`python3`; no Windows, `python`) e de git.

Em cada repositório, crie `.github/revisor/contexto.md` (onde estão as RNs e como o teste se liga a elas)
e `.github/revisor/config.json` (`comandoTestes` e `relatorios`). Use `exemplo-java/` como modelo.
Depois, na raiz do repositório:

    copilot --agent revisor --add-dir "$HOME/.copilot/revisor"

Sem o `--add-dir`, o Copilot pode barrar o script (visto no Windows com `-p`). O comando de teste
(`mvn`, por exemplo) e o Java precisam estar no PATH. Fixe um modelo com `--model`.

## Testar o exemplo

Copie `exemplo-java/` para fora daqui, faça `git init` e um commit, e introduza a RN-002 com o erro:
`git apply <caminho>/revisor/mudanca-com-erro.patch`. Os testes ficam verdes e a RN-002 está errada em R$ 5.000,00 exatos.

## O que é garantido e o que é orientação

Garantido por hook ou script (enquanto os hooks estiverem ligados):

- Só leitura de arquivos, `revisor.py diff` e `revisor.py testes`. Criar, editar e outros comandos são negados.
- O resultado dos testes (PASSOU, FALHOU, NAO_PROVADO, FONTES_ALTERADAS) é calculado pelo script.

Só orientação (o modelo pode descumprir): calcular o esperado pela RN antes de ler o código, o formato do
relatório, o veredito final e parar quando o canário executar.

Furos conhecidos:

- `disableAllHooks: true` em `.github/copilot/settings*.json` ou `.claude/settings*.json` do repositório
  desliga a guarda. O canário e o `testes` acusam, mas o terminal fica livre.
- Hook que estoura o tempo deixa a ferramenta seguir (está na documentação).
- Rodar testes executa código do repositório. A checagem de alteração não vê arquivos ignorados pelo git.
- Os hooks dentro do agente são recurso só do CLI. No VS Code, considere a guarda inexistente.

Referências: [custom agents](https://docs.github.com/en/copilot/reference/custom-agents-configuration),
[hooks](https://docs.github.com/en/copilot/reference/hooks-reference),
[CLI](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference#custom-agents-reference).

## Rodar os testes da guarda

    python3 -m unittest discover -s testes
    COPILOT_BIN=$(which copilot) testes/no_copilot.sh <repo> <roteiro.json> <saida.jsonl> --agent revisor
