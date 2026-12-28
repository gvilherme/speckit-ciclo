# Segurança

## Relatar uma vulnerabilidade

Se a opção **Security → Report a vulnerability** estiver disponível, envie um relato privado pelo GitHub. Se ela estiver indisponível, abra uma issue pedindo um canal privado, sem incluir detalhes da falha.

No relato privado, inclua a revisão afetada, versões das ferramentas, impacto e uma reprodução mínima com dados fictícios. Remova credenciais, dados pessoais e informações internas. Se uma credencial real tiver sido exposta, revogue-a ou faça a rotação no serviço de origem.

## Executar o fluxo com segurança

- Use repositórios confiáveis. Revise as instruções do projeto, extensões, MCPs, scripts de build e mudanças no workflow antes de autorizar execução. Um agente com acesso ao terminal pode executar código do projeto.
- Conceda somente as permissões necessárias. O iniciador desativa a inclusão automática de `--yolo` na versão testada do Spec Kit. Configurações locais já existentes podem conceder acesso adicional.
- Use dados fictícios nos testes. Evite segredos na linha de comando, nas specs e nos prompts. Revise alterações antes de publicar, inclusive os arquivos novos.
- Mantenha `.specify/workflows/runs/` fora do controle de versão no projeto em que o fluxo roda. O arquivo de exclusões deste repositório vale apenas para esta cópia.
- Revise manualmente atualizações de dependências e repita os testes de integração antes do merge. Confira se a versão proposta continua respeitando as permissões configuradas.
