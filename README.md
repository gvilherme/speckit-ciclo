# Spec Kit Ciclo

Um fluxo em português para trabalhar em vários repositórios com GitHub Copilot CLI. A configuração pessoal oferece o comando interativo `/ciclo` e dois agentes de leitura. Um segundo caminho usa o motor de workflows do Spec Kit para despachar comandos em sequência e pausar em três revisões humanas.

**Comece pelo modo interativo** se o seu ambiente exige aprovação de ferramentas, usa MCP ou se você quer responder perguntas do clarify. Para inspecionar a sequência e retomar por ID, use o modo terminal. Escolha um modo por demanda.

## Instalação local

Extraia a pasta em um diretório de ferramentas ou use uma cópia aprovada internamente. O instalador usa Python 3.10+ e a biblioteca padrão, sem clonar repositórios, baixar pacotes ou modificar o projeto. Em Windows, use `py -3` se for o comando local do Python.

```sh
python ciclo.py instalar
```

O instalador copia os arquivos abaixo para o diretório pessoal do Copilot. Respeita `COPILOT_HOME` e preserva arquivos diferentes já existentes. Para atualizar, compare e guarde as versões anteriores primeiro. A cópia manual também funciona.

| Arquivo | Destino padrão | Papel |
| --- | --- | --- |
| `skills/ciclo/SKILL.md` | `~/.copilot/skills/ciclo/SKILL.md` | Coordena a sessão |
| `agents/ciclo-cenarios.agent.md` | `~/.copilot/agents/ciclo-cenarios.agent.md` | Deriva exemplos antes da solução |
| `agents/ciclo-revisao.agent.md` | `~/.copilot/agents/ciclo-revisao.agent.md` | Procura regressões e testes insuficientes |

Para remover, retire apenas os arquivos que você copiou e restaure versões anteriores. O YAML e o iniciador ficam na pasta de ferramentas. Reinicie o Copilot após atualizar perfis. Use `/skills list` e `/agent` para conferir a descoberta e `/tasks` para observar delegações.

## Modo interativo

Abra `copilot` no repositório. Digite uma linha por vez no chat.

```text
/ciclo mapear
/ciclo feature Aceitar exatamente 100 itens por página e devolver HTTP 400 acima desse limite.
/ciclo revisar origin/main com testes
```

Use a base real do PR no último comando. A feature solicita as skills nativas do projeto em ordem e orienta o coordenador a parar quando faltar uma invocação ou uma resposta. Confira as chamadas na sessão. O modelo decide como usar as ferramentas disponíveis. Para um bug pequeno, use `/ciclo executar <reprodução e resultado esperado>`. Para explorar antes de alterar arquivos, use `/ciclo planejar <demanda>`. Esses modos menores funcionam mesmo sem Spec Kit.

## Modo terminal com Spec Kit

Testado com Specify CLI 1.5.1 e projeto inicializado para Copilot em modo skills, com as sete skills instaladas em `.github/skills`. Confira a integração antes de começar. Mantenha o preset `copilot-sub-agents` que já estiver configurado. Para um projeto novo com as ferramentas disponíveis, use `specify init --here --integration copilot`. Não reinicialize um projeto existente sem analisar o impacto.

Execute a partir da raiz do projeto alvo, com caminho absoluto para o iniciador. Use uma branch limpa e revise a configuração do projeto e suas extensões. O iniciador roda o YAML local pela CLI do Spec Kit. O Copilot precisa de modelo, permissões e acesso aos serviços permitidos no ambiente.

```sh
python /ferramentas/speckit-ciclo/ciclo.py diagnostico
python /ferramentas/speckit-ciclo/ciclo.py iniciar "Aceitar até 100 itens por página"
```

Guarde o `run_id` mostrado ao final. A cada pausa, leia o relatório e os arquivos antes de prosseguir. Substitua `ID` e `specs/001-paginacao` pelos valores reais. A etapa deve corresponder à pausa atual. Os comandos abaixo são decisões separadas.

| Pausa | O que revisar | Ação a partir da raiz do projeto |
| --- | --- | --- |
| Depois de specify, clarify e cenários | Responda dúvidas no Copilot interativo e confirme exemplos em spec.md | `python /ferramentas/speckit-ciclo/ciclo.py aprovar ID requisitos specs/001-paginacao` |
| Depois de plan, tasks e analyze | Confira tarefas e resolva bloqueios. A aprovação inicia a implementação | `python /ferramentas/speckit-ciclo/ciclo.py aprovar ID desenho specs/001-paginacao` |
| Depois de implement, testes, revisão e converge | Confira diff, relatórios, contagem de testes e tarefas pendentes | `python /ferramentas/speckit-ciclo/ciclo.py aprovar ID entrega specs/001-paginacao` |

Para encerrar sem avançar, use por exemplo `python /ferramentas/speckit-ciclo/ciclo.py rejeitar ID desenho`. Isso aborta o fluxo e preserva o trabalho local. Após uma falha, inspecione os efeitos parciais antes de usar `python /ferramentas/speckit-ciclo/ciclo.py retomar ID`. A retomada pode repetir o passo que falhou.

Se converge acrescentar tarefas, permaneça na última pausa. Rode `/speckit-implement` para as pendências, `/ciclo revisar com testes` e `/speckit-converge` no Copilot interativo. Reavalie o plano se duas passagens não resolverem. Não execute dois fluxos simultâneos na mesma árvore de trabalho.

### O que a automação garante

- O YAML despacha sete comandos nativos e três prompts. O Spec Kit guarda o progresso. O iniciador confere a etapa, o diretório ativo, arquivos obrigatórios não vazios e caixas de tarefa abertas na entrega. A aprovação final encerra o fluxo sem publicar ou fazer commit.
- O iniciador define `SPECKIT_COPILOT_ALLOW_ALL_TOOLS=0` e a variável anterior para evitar que a integração testada acrescente `--yolo`. Use o iniciador também para retomar. As permissões já configuradas no ambiente continuam em vigor. O YAML sozinho não define essas variáveis.
- O despacho usa o modo não interativo do Copilot. Uma pergunta, permissão ausente ou chamada de skill indisponível pode impedir progresso mesmo com código de saída zero. Confira as evidências e use o modo interativo quando necessário. O sucesso do processo não certifica a qualidade do resultado.
- Os nomes dos agentes aparecem nos prompts. A delegação e a execução dos testes dependem do modelo e das políticas do projeto. Mantenha verificações obrigatórias na CI. Em Maven ou Gradle, confira os perfis e tarefas que realmente executam integração. Para a fronteira do exemplo, teste 99, 100 e 101.
- O preset pode paralelizar tarefas independentes. Revise marcações `[P]` e mantenha um único responsável por arquivo compartilhado. O fluxo não cria worktrees.
- Use apenas dados autorizados. A instalação local dispensa acesso ao repositório externo. O uso de modelos, MCP, RAG, wrappers e dependências pode exigir rede. Não publique os estados, logs ou entradas de execução em `.specify/workflows/runs/` do projeto alvo. Revise o Git antes de enviar qualquer alteração.

## Testes reproduzíveis

Em uma virtualenv de desenvolvimento com Python compatível com Specify CLI, instale a versão testada por um índice autorizado. Dentro desta pasta, rode os testes.

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

Os testes de integração usam o Spec Kit real e um executável Copilot simulado em diretórios temporários POSIX. Verificam instalação, colisões, argumentos enviados, rejeição, ordem, validação dos artefatos, retomada das pausas e término. Em outros ambientes ou sem specify, confira testes ignorados. Não há validação de respostas de um modelo real ou de um build Spring neste repositório.

## Referências

- [Workflows do Spec Kit](https://github.github.com/spec-kit/workflows/overview.html)
- [CLI de workflows](https://github.github.com/spec-kit/workflows/cli.html)
- [Preset copilot-sub-agents](https://github.com/github/spec-kit-copilot/blob/main/spec-kit-presets/copilot-sub-agents/README.md)
- [Agentes do Copilot CLI](https://docs.github.com/pt/copilot/how-tos/copilot-cli/use-copilot-cli/invoke-custom-agents)
