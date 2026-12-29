# Regras do portão do coordinator (escritas antes do código)

Cada regra tem pelo menos um teste em `testes/test_portao.py`, com o ID no nome.

| RN | Regra |
|----|-------|
| C1 | Editar o arquivo de RNs ou a configuração (`.github/revisor/`, `.github/coordinator/`) pergunta ao usuário. |
| C2 | Editar teste que já existe no HEAD pergunta ao usuário. Arquivo de teste novo passa. |
| C3 | Criar arquivo novo em `port/in/` ou `port/out/` pergunta ao usuário. |
| C4 | Editar código de produção com RN criada ou alterada (em relação ao HEAD) sem teste é negado. |
| C5 | Só pode acionar os agentes `revisor` e `explore`: o que os outros fazem escapa dos hooks. |
| C6 | Depois de 3 REPROVADO na mesma demanda, editar é negado. Uma nova mensagem do usuário zera; o bloqueio que o próprio portão injeta não conta. |
| C7 | O turno não termina com teste existente ou arquivo de RNs alterado sem edição aprovada (vale para alteração via terminal). |
| C8 | O turno não termina com RN criada ou alterada sem teste. RN antiga sem teste fica para o revisor. |
| C9 | O turno não termina com código de produção alterado que o revisor não viu. |
| C10 | `git commit/push/reset/rebase/stash`, mexer em `.copilot` e o canário são negados. |
| C11 | Entrada que o portão não entende, ou pasta fora do git, é negada. |

C7, C8 e C9 barram o fim do turno no máximo 3 vezes por mensagem; depois liberam, para não prender a sessão.
