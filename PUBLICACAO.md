# Como publicar e atualizar o Task automation project

## Versão 0.6.6 para Windows x64

Enquanto o repositório for privado, a automação confere o programa e mantém o ZIP com o SHA-256 como artefato de teste durante sete dias. A publicação estável fica desativada nesse modo. O acesso pelo atualizador exige uma versão pública. O fluxo de publicação pública continua a exigir a verificação da prova de origem.

Use o GitHub para dois públicos. Quem quer estudar abre o projeto na página inicial. Quem quer usar o programa baixa o aplicativo portátil em Releases.

| Material local | Destino | O que fazer |
|---|---|---|
| Repositorio/ | Raiz do repositório | Envie o conteúdo da pasta, incluindo os arquivos ocultos. |
| Codigo_para_GitHub.zip | Alternativa para transportar o código | Extraia e envie o conteúdo se não estiver usando a pasta Repositorio. |
| Release/Task-automation-project-0.6.6-Windows-x64.zip | Anexo da Release v0.6.6 | Envie o ZIP inteiro, sem extrair. |
| Release/SHA256.txt | Segundo anexo da mesma Release | Permite verificar se o ZIP corresponde ao publicado. |
| Kit_para_publicacao.zip | Arquivo do mantenedor | Guarde para organização. Não suba o kit inteiro. |

Na página inicial do GitHub, README.md deve ficar ao lado da pasta Aplicativo. Evite criar uma segunda pasta com o nome do repositório.

~~~text
README.md
LICENSE
PUBLICACAO.md
CHANGELOG.md
SECURITY.md
CONTRIBUTING.md
.gitignore
.github/
    workflows/windows.yml
    ISSUE_TEMPLATE/
    PULL_REQUEST_TEMPLATE.md
Aplicativo/
    app.py
    README.md
    LEIA_PRIMEIRO.txt
    requirements.txt
    scripts/
    recursos/
    docs/
~~~

## Publicar com o VS Code

1. Se o projeto já existe no GitHub, abra uma cópia local atualizada desse repositório. Use uma ramificação para a nova versão. Preserve o diretório .git e os arquivos próprios do projeto. Confira separadamente os arquivos antigos que devem sair.
2. Copie o conteúdo de Repositorio para a raiz. No VS Code, abra **Controle do Código-Fonte** e revise cada mudança. Confira se não entraram arquivos de clientes, caminhos pessoais, senhas ou histórico. Use somente dados fictícios nos testes e nas imagens.
3. Rode os testes indicados no guia. Prepare as alterações revisadas e faça um commit, por exemplo “Protege o histórico local e adiciona verificação de backup”. Envie a ramificação e revise a mudança antes de integrá-la.
4. O fluxo de Windows testa a versão no GitHub Actions e cria uma Release quando a versão muda na main. Verifique o resultado em Actions. Aguarde a validação antes de divulgar a versão. Se houver falha, revise o log da execução. Não publique um pacote sem a prova de origem. A busca automática ignora pré-lançamentos.
5. Baixe o ZIP publicado em outra pasta. Extraia tudo, abra o executável e confirme a versão em F6. Em uma conta de teste, use Ctrl+E e F8 para verificar um backup com dados fictícios.

O guia do GitHub explica [como enviar arquivos](https://docs.github.com/pt/repositories/working-with-files/managing-files/adding-a-file-to-a-repository) e [como criar uma Release](https://docs.github.com/pt/repositories/releasing-projects-on-github/managing-releases-in-a-repository).

## Próximas atualizações

- Para uma correção pequena, considere 0.6.7. Para um conjunto de recursos, considere 0.7.0. Atualize VERSAO em scripts/versao.py, os dois guias README, este documento e o CHANGELOG. Preserve as versões anteriores.
- No Windows x64, use o Python 3.12 com as dependências do aplicativo e PyInstaller 6 no ambiente de desenvolvimento. Ao criar módulos, inclua-os na lista de scripts/preparar_publicacao.py.
- Execute scripts/verificar_seguranca.py, verificar_historico.py, verificar_fase3.py, verificar_distribuicao.py e os testes das alterações em uma conta de teste. Evite usar o histórico pessoal em testes de interface.
- Para gerar só o código use scripts/preparar_publicacao.py. Para uma entrega completa, execute scripts/preparar_entrega.py no VS Code. A nova pasta aparece em Aplicativo/local. A geração não envia nada ao GitHub.
- O aplicativo compara a versão declarada em um ZIP pelo F6. A atualização pela internet exige ativação opcional. A prova de origem é gerada pelo GitHub. O EXE desta versão não possui assinatura Authenticode. O SHA-256 permite comparar os bytes quando a referência vem de fonte confiável. Ele não comprova a autoria do programa.

## Nunca incluir

Não publique a pasta de desenvolvimento inteira, .venv, work, outputs, local, dados, bancos, arquivos .tap ou .tapbak, perfis, exportações ou configurações pessoais. O .gitignore não remove arquivos já rastreados ou enviados. Revise o histórico do repositório antes de tornar um projeto público.

## Origem da edição pública

O fluxo compila no Windows e prepara um rascunho exclusivo da execução. No segundo trabalho, o GitHub verifica o pacote, gera uma prova de origem para o ZIP e o executável e confere ambos contra o commit antes de publicar. A versão final inclui SHA256.txt e proveniencia.jsonl. Uma compilação feita na sua máquina tem outros bytes e não pode usar esses comprovantes.

## Assinatura opcional de editor Windows

1. Consulte as [condições da SignPath Foundation](https://signpath.org/terms) e [solicite aprovação](https://signpath.org/apply). O responsável deve completar a verificação de identidade, as políticas de acesso e a aprovação da versão. A licença MIT e a publicação do código por si só não garantem elegibilidade.
2. Após a aprovação, configure o acesso do serviço ao repositório conforme a [documentação do GitHub Actions para SignPath](https://docs.signpath.io/trusted-build-systems/github). Use o artefato que contém somente o executável principal. O restante do pacote não é enviado a esse serviço. Confira com a fundação a configuração e as exigências de distribuição das dependências.
3. Defina o segredo de Actions SIGNPATH_API_TOKEN e as variáveis SIGNPATH_ORGANIZATION_ID, SIGNPATH_PROJECT_SLUG e SIGNPATH_SIGNING_POLICY_SLUG. Nunca escreva o token no repositório. Teste a política e o fluxo de aprovação em um ambiente de testes. Defina SIGNPATH_ENABLED como true somente com a política de produção aprovada e ativa. Uma falha nessa etapa bloqueia a publicação.
4. Revise o nome do editor no Windows, o certificado e os avisos da fundação antes de anunciar a assinatura. Atualize os documentos que indicam que o executável ainda está sem certificado. Preserve o crédito do autor.

Exemplo de configuração do artefato para revisão com o provedor

~~~xml
<artifact-configuration xmlns="http://signpath.io/artifact-configuration/v1">
  <zip-file>
    <pe-file path="Task automation project.exe"><authenticode-sign/></pe-file>
  </zip-file>
</artifact-configuration>
~~~
