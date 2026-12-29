# Regras da guarda e do executor (escritas antes do código)

Cada regra tem pelo menos um teste em `testes/test_revisor.py`, com o ID no nome.

| RN | Regra |
|----|-------|
| G1 | O revisor só usa `view`, `grep`, `rg`, `glob`, `read_bash`, `list_bash` (ler a saída de teste demorado) e `bash`. Qualquer outra ferramenta é negada. |
| G2 | No `bash`, só passam `revisor.py testes` e `revisor.py diff [ref]`, exatamente. |
| G3 | Entrada que a guarda não entende é negada. |
| E1 | Só é PASSOU se o comando saiu com 0, rodou pelo menos 1 teste agora, sem falha, erro ou teste pulado. |
| E2 | Relatório de teste antigo não conta como prova. |
| E3 | Se a execução alterar arquivo versionado ou novo não ignorado, o resultado é FONTES_ALTERADAS. |
| E4 | Sem `.github/revisor/config.json`, o resultado é NAO_PROVADO. |
| E5 | Se o repositório tiver `disableAllHooks: true`, a guarda não roda: o resultado é NAO_PROVADO. |
| G4 | No Windows (`powershell`), só passam as mesmas duas chamadas, na forma `python "$HOME/.copilot/revisor/revisor.py" ...`. |
| E6 | O comando de teste é achado como o terminal acharia (`mvn` vira `mvn.cmd` no Windows, `./mvnw` vale a partir da raiz). Se não existir, NAO_PROVADO. |
