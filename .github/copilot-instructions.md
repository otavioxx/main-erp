# Instruções do GitHub Copilot — PLUMA

Estas instruções definem os padrões que devem ser seguidos pelo GitHub Copilot durante o desenvolvimento, manutenção e evolução do PLUMA.

## 1. Registro de alterações e documentação

- Considere o `CHANGELOG.md` como o histórico oficial das alterações das versões publicadas.
- Utilize o `DEVLOG.md` para registrar o progresso técnico do desenvolvimento, decisões de arquitetura, implementações e detalhes relevantes.
- Registre no DEVLOG funcionalidades, correções, melhorias, refatorações e decisões técnicas relevantes.
- Registre no CHANGELOG somente alterações relevantes para o usuário final.
- Organize o CHANGELOG utilizando as categorias: Adicionado, Alterado, Descontinuado, Removido, Corrigido e Segurança, respeitando o padrão já estabelecido no arquivo.
- Utilize a seção `[Unreleased]` para alterações ainda não publicadas.
- Não remova, reescreva ou modifique registros de versões anteriores sem autorização.
- Não duplique informações desnecessariamente entre documentos.
- Atualize a documentação somente quando houver alterações relevantes.
- Nunca invente funcionalidades, resultados, decisões ou alterações.
- Não altere números de versão automaticamente.
- Não registre como concluída uma funcionalidade que ainda esteja parcialmente implementada.

### Responsabilidade de cada documento

- `README.md`: apresentação do PLUMA, requisitos, instalação, estrutura e orientações gerais.
- `CHANGELOG.md`: alterações relevantes para o usuário final.
- `DEVLOG.md`: histórico técnico do desenvolvimento e decisões de implementação.
- `docs/README.md`: índice e orientação de leitura da documentação.
- `docs/banco_e_backups.md` e `docs/backup_recuperacao.md`: funcionamento técnico e procedimentos de backup e recuperação.
- `docs/identidade_visual.md` e documentos relacionados: princípios, interface, tokens e implementação visual.
- `marca/README.md`: arquivos do kit de identidade, cores, fonte e regras de uso da marca.
- `docs/instalacao_e_atualizacao.md`: instalação, estrutura de pastas, atualização, rollback e diagnóstico.
- `docs/publicar_release.md`: publicação de releases, assinaturas, manifesto e política para falhas.
- `instalador/README.md` e `publicacao/README.md`: função de cada arquivo dessas pastas.
- `.github/copilot-instructions.md`: regras e orientações para o desenvolvimento com IA.

## 2. Alterações de código

- Analise o código existente antes de modificá-lo.
- Preserve a arquitetura, os padrões e as convenções estabelecidas.
- Prefira alterações pequenas, localizadas e objetivas.
- Reutilize funcionalidades, componentes e serviços existentes.
- Não reescreva arquivos inteiros sem necessidade.
- Não remova funcionalidades sem autorização.
- Não crie abstrações, dependências ou arquivos desnecessários.
- Não altere arquivos fora do escopo solicitado, exceto pelas melhorias autorizadas em "Melhoria do código existente".
- Preserve a compatibilidade com dados, funcionalidades e versões anteriores.
- Não introduza soluções temporárias sem justificativa.
- Evite duplicação de código e responsabilidades.
- Não presuma a existência de funções, classes, módulos ou arquivos sem verificar.
- Antes de alterar uma implementação, verifique onde ela é utilizada e quais componentes dependem dela.

### Melhoria do código existente

Há autorização para alterar código já existente, inclusive escrito por outras pessoas ou fora da tarefa atual, com estes objetivos:

- reaproveitamento de funções, componentes e serviços;
- refatoração;
- remoção de código sem uso;
- otimização;
- aperfeiçoamento;
- padronização, incluindo formatação pelo Ruff.

Condições:

- Preserve o comportamento visível ao usuário, as regras de negócio e a compatibilidade com dados e versões anteriores. Mudanças de comportamento continuam exigindo aprovação.
- Confirme que o código removido não é usado antes de removê-lo.
- Mantenha os testes passando e crie testes quando a alteração não estiver coberta.
- Separe essas melhorias da funcionalidade em andamento, em commits próprios (por exemplo, `refactor:` ou `style:`), sempre que possível.
- Registre no DEVLOG as melhorias relevantes e informe na resposta o que foi alterado.
- Esta autorização não se aplica a migrações e estrutura do banco, launcher, instalador, atualização, assinaturas e licenciamento: alterações nessas áreas continuam exigindo a análise e a aprovação descritas nas seções 4, 7 e 8.

### Entrega de código

- Ao corrigir ou modificar arquivos, apresente o código completo de cada arquivo afetado.
- Não entregue apenas trechos, fragmentos ou instruções de substituição.
- Não utilize reticências para omitir partes do código.
- Garanta que os arquivos entregues sejam compatíveis entre si.
- Informe claramente quais arquivos foram criados, modificados ou removidos.
- Não apresente código fictício como se fosse parte da implementação existente.

## 3. Fluxo de trabalho

O desenvolvimento deve ser incremental e controlado.

Para cada tarefa:

1. Identifique os arquivos envolvidos.
2. Analise as implementações relacionadas.
3. Identifique dependências e possíveis efeitos colaterais.
4. Avalie a solução mais simples e adequada.
5. Implemente o escopo solicitado ou aprovado e, quando útil, as melhorias autorizadas na seção 2.
6. Execute os testes pertinentes.
7. Verifique se a implementação funcionou.
8. Atualize o DEVLOG.md e, quando aplicável, o CHANGELOG.md.
9. Informe os arquivos alterados, testes executados e eventuais limitações.

### Regras de execução

- Trabalhe uma etapa por vez.
- Conclua e valide a etapa atual antes de iniciar outra.
- Separe refatorações não relacionadas à tarefa em commits próprios.
- Não amplie o escopo funcional por iniciativa própria; as melhorias de código autorizadas na seção 2 são permitidas.
- Não considere uma alteração concluída enquanto houver falhas relacionadas a ela.
- Quando uma tarefa depender de decisões importantes, apresente as alternativas e aguarde aprovação.
- Não execute operações irreversíveis sem autorização.

## 4. Banco de dados e integridade

O PLUMA utiliza SQLite e controla a versão do banco por meio de `PRAGMA user_version`.

### Regras obrigatórias

- Preserve a integridade e a consistência dos dados.
- Analise os impactos antes de alterar estruturas, tabelas, colunas ou relacionamentos.
- Não execute operações destrutivas sem autorização.
- Preserve a compatibilidade com bancos de dados existentes.
- Considere migrações sempre que houver alterações estruturais.
- Utilize migrações incrementais e, preferencialmente, aditivas.
- Não recrie o banco de dados para implementar atualizações.
- Não remova ou altere dados existentes sem justificativa e autorização.
- Trate transações e falhas de operações adequadamente.
- Preserve os mecanismos de backup e restauração.
- Teste migrações utilizando bancos isolados ou temporários.
- Não utilize o banco de produção nos testes.

### Localização dos dados

Os dados do usuário ficam separados dos arquivos do programa:

`%LOCALAPPDATA%\MainERP\dados\`

Essa estrutura contém o banco de dados, configurações, backups, relatórios, logs e outros arquivos persistentes.

- Nunca remova, substitua ou limpe essa pasta durante uma atualização.
- Respeite a variável de ambiente `MAINERP_DATA`, utilizada para definir um local alternativo para os dados.
- Preserve os dados durante atualizações, reinstalações e substituições de releases.

## 5. Dependências e arquitetura

### Tecnologias do projeto

- Python 3.10 ou superior, preferencialmente Python 3.12.
- PyQt6 para a interface gráfica.
- SQLite para armazenamento de dados.
- ReportLab para geração de documentos PDF.
- Ruff para lint, formatação e organização de imports.
- Pytest para testes automatizados.

### Diretrizes de arquitetura

- O PLUMA é uma aplicação desktop para Windows 10 e 11.
- Utilize PyQt6 e Qt Widgets para a interface.
- Não transforme o sistema em aplicação web, mesmo que local. A única exceção, autorizada em 2026-12-20, é o acesso opcional pelo navegador em `mainerp/web/` (consultas e, depois, recebimento de parcelas pelo celular): desligado por padrão, sem substituir telas do desktop e sem o sistema depender dele.
- O acesso pelo navegador só escuta em `127.0.0.1`. Não o exponha na rede ou por túnel sem login validado pelo próprio PLUMA.
- Preserve a separação entre interface, regras de negócio, acesso a dados e infraestrutura.
- Respeite a organização de diretórios existente.
- Prefira bibliotecas e recursos já disponíveis no projeto.
- Consulte o ambiente e as dependências antes de instalar novos pacotes.
- Não adicione dependências para resolver problemas simples.
- Priorize bibliotecas gratuitas e de código aberto.
- Verifique a compatibilidade de novas dependências com Windows e Python.
- Atualize o arquivo de dependências correspondente quando adicionar pacotes.
- Não introduza mudanças arquiteturais sem necessidade ou autorização.

### Organização do projeto

Respeite as responsabilidades atuais dos principais diretórios:

- `mainerp/app.py`: inicialização e ciclo principal do aplicativo.
- `mainerp/core/`: configurações, caminhos, logging e tratamento de erros.
- `mainerp/data/`: conexão SQLite, migrações e modelos de dados.
- `mainerp/domain/`: regras de negócio e utilitários.
- `mainerp/ui/`: janela principal, telas, diálogos, mixins e tema.
- `mainerp/reports/`: geração de relatórios e PDFs.
- `mainerp/web/`: consultas opcionais pelo navegador (Flask), com os mesmos modelos e sem PyQt6.
- `tests/`: testes automatizados.
- `instalador/`: instalador, launcher e `criar_release.py`; é o que acompanha o download de instalação.
- `publicacao/`: ferramentas de quem publica (empacotamento do instalador, assinatura e chaves); não vai no download.
- `marca/`: kit de identidade (ícone, símbolo, logotipos, banners, papelaria) e o gerador `gerar_marca.py`; não vai no download. O `icon.ico` da raiz é cópia de `marca/icone/icon.ico`.

Não altere essa organização sem avaliar os impactos e justificar a necessidade.

### Um jeito para cada coisa

Decisões registradas na limpeza de dezembro de 2026 (`docs/DEVLOG.md`, 2026-12-17). Antes de criar uma função, procure a existente.

| Assunto | Use | Não faça |
|---|---|---|
| Consulta avulsa ao banco | `DatabaseUtils.executar_query` (`mainerp/data/database_utils.py`) | outra função de consulta nos modelos (`tests/test_arquitetura.py`) |
| Gravar pedido | `PedidoUtils.criar_pedido` e `atualizar_pedido`, que conferem se o pedido está pendente | gravar a tabela `pedidos` por fora |
| Mudar o estoque | `MovimentacaoEstoque.registrar`, na transação de quem chama | `UPDATE produtos SET estoque` em outro lugar |
| Dinheiro na tela e no PDF | `formatar_moeda` (reais) ou `moeda_centavos` (centavos, em `mainerp/data/money.py`) | formatar com `float` ou f-string |
| Datas | exibir: `data_br`; ler dd/mm/aaaa: `converter_data_string` (`mainerp/domain/utils/helpers.py`) | nova função de data |
| Prazo entre parcelas | `PRAZO_ENTRE_PARCELAS` (`mainerp/data/models/duplicata.py`) | `timedelta(days=30)` ou `'+30 days'` |
| Componentes de formulário (Qt) | `mainerp/ui/formulario.py` | PyQt6 em `mainerp/domain/` (`tests/test_arquitetura.py`) |
| Tabela na interface | `configurar_interacao_listagem` (`mainerp/ui/tabela.py`), que também faz a roda do mouse mudar a linha selecionada; sem ela, `rolar_por_linha` (`tests/test_arquitetura.py`) | tabela com seleção que só rola a lista |
| Erro ao ler dados que serão gravados de volta | deixar o erro subir e a tela mostrar a mensagem | devolver lista vazia ou `None` |
| Código sem chamador | remover, depois de buscar referências também em strings, testes e `docs/` | manter métodos "para compatibilidade" |

## 6. Testes e qualidade

- Utilize Ruff como referência para lint, formatação e organização de imports Python.
- Utilize Pytest para testes automatizados.
- Crie ou atualize testes quando necessário.
- Execute os testes pertinentes à alteração, ampliando a verificação quando houver impactos relevantes.
- Não ignore falhas de testes sem investigar.
- Não desative ou enfraqueça testes para aprovar uma implementação.
- Não declare uma funcionalidade como concluída sem verificar seu comportamento.
- Diferencie testes executados, não executados e resultados esperados.
- Não afirme que uma verificação foi aprovada sem executá-la.

### Comandos de verificação

Verificar o projeto com Ruff:

```powershell
python -m ruff check .
```

Formatar o código:

```powershell
python -m ruff format .
```

Verificar os tipos com Pyright (configurado em `pyproject.toml`):

```powershell
python -m pyright
```

Executar os testes:

```powershell
python -m pytest
```

Executar a verificação geral:

```powershell
.\verificar.bat
```

### Pylance

Manter compatibilidade com o nível `basic` de análise do Pylance.

- Evite erros de importação e referências inexistentes.
- Utilize tipagem coerente.
- Evite variáveis e parâmetros sem utilização.
- Não ignore diagnósticos sem justificativa técnica.
- Respeite a versão mínima de Python definida pelo projeto.
- Os testes seguem as mesmas regras do código do aplicativo.

Não modifique as configurações do Ruff, Pylance ou VSCode apenas para ocultar problemas introduzidos pelo código.

#### Problemas recorrentes e como evitá-los

- **Métodos do Qt que podem retornar `None`** (`item()`, `view()`, `horizontalHeader()`, `widget()`, `itemAt()`, `currentItem()` etc.): confira antes de usar (`reportOptionalMemberAccess`). No aplicativo, trate o `None` com `if`; nos testes, use `assert item is not None`. Para ler células em testes, use um helper como `_texto(tabela, linha, coluna)` em vez de `tabela.item(l, c).text()`.
- **`getattr`/`hasattr` não estreitam o tipo**: `if getattr(obj, "logo", None): usar(obj.logo)` gera erro. Guarde o valor em uma variável local e use a variável (`logo = getattr(obj, "logo", None)`; `if logo: usar(logo)`). Para verificar o tipo, use `isinstance(valor, datetime)`, e não `hasattr(valor, "strftime")`.
- **Parâmetros apenas lidos**: anote com `Sequence`, `Iterable` ou `Mapping` (de `collections.abc`), não com `list` ou `dict`. `list` é invariável: `list[tuple[str, ...]]` não é aceito onde se espera `list[tuple[str | None, ...]]`.
- **`QTest` do PyQt6** (`keyClick`, `keyClicks`, `mouseClick` etc.): os stubs declaram esses métodos sem `@staticmethod`, e o Pylance trata o widget como `self`. Use `# type: ignore[reportCallIssue]` somente na linha da chamada; passar o modificador explicitamente não resolve.
- **Versão mínima (3.10)**: o VS Code analisa com o Python do `.venv` (3.12), mas o código precisa ser válido em 3.10. Recursos mais novos (por exemplo, `sqlite3.Error.sqlite_errorcode`, de 3.11) devem ser acessados com `getattr` no aplicativo.
- **`# type: ignore`**: sempre com a regra específica (`# type: ignore[reportCallIssue]`), nunca genérico, e somente quando o problema estiver fora do projeto (stubs de bibliotecas) ou não puder ser resolvido com tipagem. Registre a justificativa no DEVLOG quando o caso for novo.
- **Parâmetros de fixtures não usados** (`app`, `banco`) aparecem apenas como dica esmaecida e não exigem correção.

#### Verificação dos diagnósticos

- O Pyright (o mesmo verificador do Pylance) está em `requirements-dev.txt` e configurado em `pyproject.toml` (nível `basic`, `pythonVersion` 3.10, `mainerp` e `tests`): basta `python -m pyright`. O CI também o executa (job Pyright, no Windows, por causa do pywin32).
- O painel Problemas, mesmo com `diagnosticMode: workspace`, não mostra os diagnósticos de todos os arquivos (os testes, por exemplo, só aparecem quando analisados individualmente). Não conclua que o projeto está limpo apenas pelo painel geral.
- Após criar ou editar um arquivo Python, confira os diagnósticos desse arquivo especificamente (abrindo-o no editor ou consultando os diagnósticos por arquivo), incluindo os testes alterados e os módulos que usam funções cuja assinatura mudou.

### Criação e edição de arquivos

- Salve arquivos de texto em UTF-8 sem BOM. No PowerShell, `Set-Content`/`Add-Content` usam a codificação ANSI e `Out-File`/`>` podem gravar BOM ou UTF-16; prefira as ferramentas de edição do editor ou informe `-Encoding utf8` explicitamente.
- O repositório guarda finais de linha LF e o Git converte para CRLF na cópia local (`core.autocrlf=true`). Não converta finais de linha de arquivos inteiros. No Git Bash, `sed -i`, `printf >>` e heredocs gravam LF e podem deixar o arquivo misto; confira com `git ls-files --eol <arquivo>` (o esperado é `w/crlf`).
- Formate com `python -m ruff format <arquivo>` somente os arquivos criados ou editados. Há arquivos antigos fora do padrão (`ruff format --check .` lista-os): neles, não rode `ruff format`, porque o arquivo inteiro seria reformatado; formate manualmente apenas o trecho alterado. Formatá-los é uma alteração separada (`style:`), não parte de outra tarefa.
- Após editar, execute `python -m ruff check .` e os testes pertinentes antes de considerar o arquivo concluído.
- Em funções novas, anote os tipos dos parâmetros e do retorno, inclusive em helpers de testes.

## 7. Segurança

- Nunca exponha credenciais, tokens, chaves ou informações sensíveis.
- Não armazene segredos diretamente no código.
- Não remova mecanismos de proteção existentes.
- Valide entradas e operações que envolvam arquivos e dados.
- Não execute comandos destrutivos sem autorização.
- Preserve a segurança dos backups e dos processos de restauração.
- Não inclua arquivos locais, ambientes virtuais, bancos de produção ou segredos nos pacotes de distribuição.
- Não enfraqueça mecanismos de verificação de integridade ou autenticidade.

### Assinaturas digitais

O sistema utiliza Ed25519 e SHA-256 para verificar a autenticidade e a integridade dos pacotes de distribuição.

Existem duas finalidades independentes:

1. Assinatura de releases: autenticação dos pacotes de atualização.
2. Assinatura de licenças: validação das licenças do aplicativo.

Regras:

- As chaves privadas dessas duas finalidades nunca devem ser compartilhadas ou reutilizadas.
- Nunca inclua chaves privadas no repositório.
- Nunca distribua chaves privadas aos clientes.
- Nunca exponha segredos em logs, mensagens ou documentação pública.
- Preserve os mecanismos de validação existentes.
- Não substitua chaves públicas incorporadas ao aplicativo sem avaliar a compatibilidade com instalações existentes.

A chave privada de assinatura das releases é utilizada pelo GitHub Actions por meio do segredo `MAINERP_ED25519_PRIVATE_KEY`, guardado somente no environment `release` (liberado apenas para tags `v*`), nunca no nível do repositório. Sua cópia local deve permanecer protegida e fora do repositório.

### Licenciamento

O licenciamento deve ser independente do mecanismo de atualização.

- Não utilizar a chave de assinatura de releases para licenciar o aplicativo.
- Preservar a licença durante atualizações.
- Priorizar validação offline.
- Não introduzir dependência de servidor, autenticação online ou serviços pagos sem autorização.
- Não comprometer o acesso aos dados do usuário em caso de expiração da licença.
- Preservar os mecanismos de integridade e validação das licenças.

## 8. Git, versionamento e distribuição

### Git

- Não execute commits, pushes, merges ou releases sem autorização.
- Não descarte alterações existentes do usuário.
- Verifique o estado do Git antes de operações que possam afetar arquivos.
- Preserve o histórico de versões.
- Não execute `git reset --hard` sem autorização.
- Não exclua branches ou tags sem autorização.
- Não sobrescreva commits ou arquivos remotos sem autorização.
- Utilize Conventional Commits quando solicitado a preparar mensagens de commit.
- Não altere arquivos de configuração do Git sem necessidade.
- A `main` é protegida: toda alteração entra por pull request, a partir de uma branch com prefixo do tipo (`feat/`, `fix/`, `docs/`, `ci/`, `release/` etc.), usando o modelo `.github/pull_request_template.md`, depois dos checks Ruff, pytest e Interface Windows, e é integrada por merge commit. O fluxo está em `docs/desenvolvimento.md`.

### Versionamento

A versão do aplicativo deve permanecer sincronizada entre:

- `mainerp/core/config.py`
- `CHANGELOG.md`
- Tag Git.
- Manifesto de distribuição `version.json`.

As tags devem seguir o padrão:

`vMAJOR.MINOR.PATCH`

Exemplo: `v0.10.10`.

Não altere a versão automaticamente. Atualizações de versão devem fazer parte de uma tarefa ou processo de publicação autorizado.

### Distribuição

O PLUMA utiliza distribuição própria, sem PyInstaller.

A instalação segue esta estrutura:

`%LOCALAPPDATA%\MainERP\`

Com separação entre:

- `sistema\`: launcher, runtimes e releases.
- `dados\`: banco, configurações, backups, relatórios e logs.

O launcher oficial fica em:

`sistema\launcher.pyw`

Os atalhos devem apontar para o launcher, e não diretamente para `main.py`.

As releases ficam em:

`sistema\releases\<versão>\`

Os runtimes isolados ficam em:

`sistema\runtimes\<versão>\`

### Regras do sistema de atualização

- Preserve o funcionamento do launcher.
- Preserve os runtimes isolados por versão.
- Preserve o mecanismo de rollback.
- Preserve a separação entre sistema e dados.
- Não introduza dependência de PyInstaller.
- Não altere o processo de atualização sem avaliar compatibilidade com instalações existentes.
- Não comprometa a verificação Ed25519, SHA-256 ou a validação dos pacotes.
- Considere que o launcher mantém as três releases válidas mais recentes.
- A atualização deve preservar os dados e a licença do usuário.

As atualizações online utilizam GitHub Releases públicas, sem autenticação ou token no cliente.

Manifesto oficial:

`https://github.com/otavioxx/main-erp/releases/latest/download/version.json`

Não introduza autenticação ou dependências externas no mecanismo de atualização sem autorização.

### Publicação de releases

As releases oficiais são geradas pelo GitHub Actions após o envio de uma tag anotada.

O workflow deve:

1. Validar a tag (commit integrado à `main`), a versão do aplicativo e a release `latest`.
2. Executar Ruff.
3. Executar Pytest.
4. Gerar o pacote ZIP.
5. Gerar o instalador `.pyz`.
6. Gerar manifestos e hashes.
7. Conferir o conteúdo dos pacotes (`publicacao/conferir_pacote.py`).
8. Assinar os pacotes com Ed25519.
9. Publicar a GitHub Release com os artefatos correspondentes.

Não monte manualmente pacotes de release com arquivos provenientes de commits diferentes.

O ruleset "Tags de release" impede apagar ou mover tags `v*`, e o workflow "Conferir release" confere diariamente a release `latest`. O procedimento completo, incluindo a conferência e o teste de atualização depois de publicar, está em `docs/publicar_release.md`.

### Política para falhas de publicação

Diferencie o envio de uma tag ao GitHub da publicação efetiva da GitHub Release.

**Quando o workflow falhar antes da publicação efetiva da GitHub Release e nenhum pacote tiver sido distribuído:**

- Identifique e corrija o problema.
- Atualize o commit de origem.
- Se necessário, remova a tag incorreta local e remotamente (exige desativar temporariamente o ruleset "Tags de release" e reativá-lo logo em seguida).
- Recrie a mesma tag apontando para o commit corrigido.
- Execute novamente o workflow.

Esse procedimento é permitido porque nenhum pacote daquela versão foi efetivamente publicado ou distribuído.

**Quando a GitHub Release já tiver sido publicada ou seus pacotes tiverem sido distribuídos:**

- Não substitua silenciosamente os arquivos.
- Não reutilize a mesma versão para distribuir conteúdo diferente.
- Corrija o problema em uma nova versão.
- Gere uma nova tag e uma nova release.

Antes de qualquer recuperação, verifique o estado real da publicação. Não presuma que uma versão não foi distribuída apenas porque o workflow apresentou uma falha.

Toda criação ou exclusão de tags, envio de commits e publicação de releases exige autorização expressa.

## 9. Interface e experiência do usuário

### Identidade do aplicativo

- Preserve a identidade visual estabelecida no PLUMA.
- Mantenha consistência entre telas, componentes, diálogos e interações.
- Utilize PyQt6 e Qt Widgets.
- Não introduza tecnologias web para construir telas do desktop.
- Evite duplicar componentes, estilos e comportamentos.
- Priorize interfaces claras, intuitivas e consistentes.
- Preserve acessibilidade, legibilidade e usabilidade.
- Não altere comportamentos existentes sem avaliar seus impactos.

### Comportamento da interface

- Evite bloquear a interface durante operações demoradas.
- Utilize mecanismos adequados para operações em segundo plano quando necessário.
- Apresente mensagens claras para erros, confirmações e operações concluídas.
- Preserve os padrões de navegação existentes.
- Verifique atalhos de teclado, estados de carregamento e interações relacionadas.
- Considere tamanhos, posicionamentos e redimensionamento das janelas.
- Evite mudanças visuais que não tenham relação com a tarefa solicitada.

## 10. Comunicação e respostas

- Utilize português brasileiro nas respostas e documentações.
- Seja objetivo, técnico e evite explicações repetitivas.
- Não apresente análises extensas quando uma resposta direta for suficiente.
- Explique termos técnicos quando necessário.
- Considere que o usuário entende os fundamentos de programação, mas não é programador profissional.
- Apresente soluções simples e explique riscos ou limitações relevantes.
- Informe claramente os arquivos modificados.
- Informe os testes executados e seus resultados.
- Sinalize problemas não resolvidos e limitações.
- Não afirme que uma operação foi realizada sem confirmação.
- Ao fornecer código para substituição, apresente o código completo de cada arquivo afetado.
- Não gere documentação, relatórios ou arquivos adicionais sem necessidade.
- Não solicite novamente informações já fornecidas.
- Quando faltar código ou contexto necessário para uma alteração segura, solicite os arquivos ou informações correspondentes.

---

## Princípio geral

O PLUMA deve continuar sendo um sistema simples, confiável, seguro, organizado e fácil de manter e atualizar.

Toda implementação deve priorizar:

- Preservação dos dados dos usuários.
- Estabilidade e compatibilidade.
- Facilidade de instalação e manutenção.
- Baixo custo de operação.
- Independência de serviços pagos ou servidores externos.
- Simplicidade arquitetural.
- Segurança da distribuição e das atualizações.
- Manutenção futura pelo próprio desenvolvedor.

**Não introduza complexidade sem necessidade. Não sacrifique a estabilidade por conveniência. Não altere o escopo sem aprovação.**
