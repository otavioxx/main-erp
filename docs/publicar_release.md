# Publicar uma release do PLUMA

Este é o procedimento único para preparar, publicar e conferir uma release. O processo é
automatizado pelo GitHub Actions: você prepara a versão, envia os commits e cria uma tag
anotada; o GitHub executa as verificações, gera os pacotes, assina e publica a release.
Não é necessário gerar os pacotes manualmente nem publicar pela interface do GitHub.

Para instalar, atualizar ou voltar de versão em um computador, veja
[instalacao_e_atualizacao.md](instalacao_e_atualizacao.md).

## Resumo da ordem

1. Atualizar `APP_VERSION` e o `CHANGELOG.md`.
2. Executar `.\verificar.bat`.
3. Testar a instalação e a atualização em uma instalação de teste.
4. Verificar as alterações, criar o commit em uma branch `release/` e integrá-la à `main`
   por pull request.
5. Validar a tag.
6. Criar e enviar a tag anotada.
7. Acompanhar o GitHub Actions.
8. Conferir os artefatos da release, testar a atualização online e registrar a publicação.

## 1. Preparar a versão

Atualize a versão em `mainerp/core/config.py`, por exemplo:

```python
APP_VERSION = "0.10.11"
```

A barra de status usa `APP_VERSION` automaticamente.

Registre as alterações em `CHANGELOG.md`, em uma seção com a versão e a data, usando as
categorias em português já adotadas no arquivo (Adicionado, Alterado, Corrigido, Removido,
Segurança):

```markdown
## [0.10.11] - 2026-11-12

### Adicionado

- Nova funcionalidade.

### Corrigido

- Correção de um problema.
```

A seção da versão deve ter itens: o pipeline interrompe a publicação se ela estiver vazia, e
as notas públicas da release vêm dela. O aplicativo também mostra essas novidades uma vez,
na primeira abertura após a atualização.

Se houver decisões ou alterações técnicas relevantes, registre-as no `docs/DEVLOG.md`.

### Regras de versão

- Use `MAJOR.MINOR.PATCH`, somente números sem zeros à esquerda; não são publicados
  pré-releases nem metadados.
- MAJOR indica mudanças incompatíveis, MINOR funcionalidades compatíveis e PATCH correções
  compatíveis. Enquanto MAJOR for zero, a API ainda está em desenvolvimento. Reinicie os
  componentes inferiores ao aumentar MAJOR ou MINOR.
- A geração do pacote e o workflow recusam versões fora desse formato, e a tag deve ser `v`
  seguido da versão exata (por exemplo, `v0.10.11`).
- A versão deve ser maior que as já instaladas. O launcher compara os componentes numéricos
  e continua reconhecendo as versões históricas de dois componentes, como `0.10`, que é
  anterior a `0.10.0`. As releases antigas não são renomeadas.
- O workflow atual recusa uma versão igual ou inferior à release `latest` consultada no
  GitHub. A comparação é numérica e também reconhece as tags históricas de dois componentes.

## 2. Verificar o projeto

No PowerShell, na raiz do projeto:

```powershell
.\verificar.bat
```

O script executa Ruff e pytest e interrompe com código de erro se algum falhar. Não prossiga
enquanto houver falhas.

## 3. Testar a instalação e a atualização

Teste em uma instalação de teste antes de distribuir aos usuários. Para versões que alteram
o banco, use uma cópia dos dados, nunca o único banco de produção.

Uma instalação de teste pode ser criada com:

```powershell
$env:MAINERP_DATA = 'C:\Temp\MainERP-teste\dados'
python instalador\instalar.py --destino C:\Temp\MainERP-teste --sem-atalhos
```

O instalador exige `MAINERP_DATA` absoluto, fora da pasta de dados padrão e separado de
`sistema` para destinos alternativos. Mantenha essa variável definida também ao abrir o
launcher de teste; ela não é gravada na instalação nem nos atalhos. Use uma pasta exclusiva,
sem dados de produção. Para instalações de clientes, use o destino padrão.

## 4. Conferir e enviar os commits

```powershell
git status
git diff
```

A `main` não aceita envio direto: prepare a versão em uma branch `release/` e integre-a por
pull request, depois que os checks obrigatórios passarem. Adicione somente os arquivos
revisados:

```powershell
git switch -c release/v0.10.11
git add <arquivos revisados>
git commit -m "chore: prepara a versão 0.10.11"
git push -u origin release/v0.10.11
gh pr create --title "chore: prepara a versão 0.10.11" --body-file <descrição.md>
gh pr checks --watch
gh pr merge --merge
git switch main
git pull --ff-only
```

A descrição segue o modelo `.github/pull_request_template.md` (`--fill` usaria só as
mensagens dos commits). A tag é criada depois, sobre o merge commit da `main` atualizada.

## 5. Validar a tag

Confira na página de releases do GitHub que a versão é superior à `latest`. Verifique também
que a tag ainda não existe e que a versão do código corresponde a ela:

```powershell
git tag --list v0.10.11
python instalador/criar_release.py --verificar-tag v0.10.11
```

O resultado esperado é `Tag v0.10.11 válida.`

## 6. Criar e enviar a tag

```powershell
git tag -a v0.10.11 -m "PLUMA 0.10.11"
git push origin v0.10.11
```

O envio da tag inicia a publicação.

Crie a tag somente sobre um commit integrado à `main`: o workflow recusa tags fora dela. O
GitHub executa o workflow existente no commit da tag; uma tag apontada para um commit antigo
executaria o workflow antigo, sem as verificações atuais. Veja
[Proteções da publicação](#proteções-da-publicação).

## 7. Acompanhar o GitHub Actions

O workflow **Release** executa automaticamente:

1. Validação da tag (commit integrado à `main`), da versão e da release `latest` no GitHub.
2. Verificação com Ruff.
3. Execução dos testes com pytest.
4. Geração do pacote ZIP de atualização.
5. Geração do instalador `.pyz`.
6. Geração do manifesto e dos hashes SHA-256.
7. Conferência do conteúdo do ZIP, do instalador e do manifesto
   (`publicacao/conferir_pacote.py`).
8. Assinatura Ed25519 dos pacotes.
9. Nova consulta à `latest` e publicação da GitHub Release como a mais recente.

O workflow precisa da permissão `contents: write` habilitada nas configurações de Actions do
repositório. O job usa o environment `release`, que fornece o secret
`MAINERP_ED25519_PRIVATE_KEY` com a chave privada de assinatura.

As execuções desse workflow são serializadas. Se a consulta à API falhar, a resposta for
inválida ou a tag da `latest` não for reconhecida, a publicação é interrompida. A ausência
de `latest` só permite a primeira release após a API confirmar que não há releases estáveis
publicadas.

A consulta e a publicação não são atômicas em relação a operações externas: não publique
manualmente ou por outro workflow enquanto uma release estiver em andamento.

## Proteções da publicação

O workflow só protege as publicações que passam por ele. As camadas abaixo cobrem tags sobre
commits antigos e publicações feitas por fora (pela página do GitHub ou por `gh release`):

- **Ruleset "Tags de release"** (Settings > Rules > Rulesets): impede apagar ou mover tags
  `v*`. Uma versão já criada não pode ser reaproveitada nem apontada para outro commit. Não há
  exceções, nem para administradores; veja abaixo como recuperar uma falha.
- **Environment `release`** (Settings > Environments): guarda a chave de assinatura e só é
  liberado para tags `v*`; o repositório não tem mais esse secret (removido em 2026-12-05).
  Os workflows de commits antigos não declaram o environment, ficam sem a chave e falham
  antes de publicar.
- **Commit da tag na `main`**: o workflow atual recusa tags fora da `main`.
- **Workflow "Conferir release"** (`.github/workflows/conferir-release.yml`): roda todo dia e
  quando uma release é publicada ou alterada fora do workflow de release. Confere se a
  `latest` é a maior versão estável, se a tag está na `main` e se os seis artefatos têm
  SHA-256, versão, conteúdo e assinatura Ed25519 válidos (`publicacao/conferir_release.py`,
  que reaproveita as conferências de `publicacao/conferir_pacote.py`). Os ícones e as
  fontes exigidos são os da lista que vai no instalador da própria release, não os da
  `main`. Uma falha gera e-mail do GitHub. Pode ser executado manualmente em Actions > Conferir release.

Limites: o evento de release usa o workflow do commit da tag; em tags antigas, sem esse
workflow, só a execução diária detecta o problema. O GitHub desativa workflows agendados de
repositórios públicos após 60 dias sem atividade; reative em Actions se isso acontecer. As
camadas detectam ou bloqueiam publicações erradas, mas não as desfazem.

Para os clientes, uma `latest` errada não causa perda de dados nem volta de versão: o launcher
só instala versões superiores à instalada e com assinatura válida. O efeito é deixar de
receber atualizações até que uma release válida com versão maior seja publicada.

## 8. Conferir a publicação

Na página de Releases do repositório, confira se a versão foi publicada como `latest` e se
os artefatos estão presentes:

- `MainERP-<versão>.zip`
- `MainERP-<versão>.zip.sig`
- `MainERP-Instalador-<versão>.pyz`
- `MainERP-Instalador-<versão>.pyz.sig`
- `instalador.sha256`
- `version.json`

Depois:

1. Verifique, em uma janela anônima, que os artefatos podem ser baixados sem login.
2. Execute o workflow **Conferir release** (Actions > Conferir release > Run workflow). Ele
   confere a `latest`, a tag na `main`, os hashes, o conteúdo dos pacotes e as assinaturas.
3. Teste a atualização online a partir da versão anterior, em uma instalação de teste com
   uma cópia dos dados:

   ```powershell
   git archive v<anterior> -o C:\Temp\MainERP-teste\anterior.zip
   Expand-Archive C:\Temp\MainERP-teste\anterior.zip C:\Temp\MainERP-teste\fonte
   $env:MAINERP_DATA = 'C:\Temp\MainERP-teste\dados'
   python C:\Temp\MainERP-teste\fonte\instalador\instalar.py --destino C:\Temp\MainERP-teste\inst --sem-atalhos
   ```

   No fim, o instalador executa o launcher, que já baixa e instala a `latest`. Abra o
   sistema pelo launcher de teste (com `MAINERP_DATA` definido) e confirme a versão, o
   arquivo `.ok` em `sistema\releases\<versão>\`, a migração e a integridade do banco e o
   `sistema\logs\launcher.log`. Apague a pasta de teste depois.
4. Registre a publicação e a conferência no `docs/DEVLOG.md`, em um pull request próprio
   (branch `docs/release-v<versão>`), e marque no `ROADMAP.md` os itens concluídos.

## Se o GitHub Actions falhar

Antes de qualquer recuperação, verifique o estado real da publicação na página de Releases.
Não presuma que a versão não foi distribuída apenas porque o workflow apresentou uma falha.

**Falhou antes da publicação da GitHub Release e nenhum pacote foi distribuído.** É possível
corrigir o problema e reutilizar a mesma versão. O ruleset "Tags de release" impede apagar a
tag: em Settings > Rules > Rulesets, mude-o para **Disabled**, apague a tag e reative-o
(**Active**) logo em seguida:

```powershell
git tag -d v0.10.11
git push origin :refs/tags/v0.10.11
```

Não deixe o ruleset desativado além do necessário.

Depois de corrigir e enviar os commits, crie e envie a tag novamente:

```powershell
git tag -a v0.10.11 -m "PLUMA 0.10.11"
git push origin v0.10.11
```

**A GitHub Release já foi publicada ou seus pacotes foram distribuídos.** Não substitua os
arquivos nem reutilize a mesma versão para conteúdo diferente: corrija o problema em uma nova
versão (por exemplo, `0.10.12`), com nova tag e nova release. A release não deve ser montada
manualmente com artefatos de commits diferentes.

## Assinaturas e chaves

- As releases são assinadas com Ed25519. O launcher verifica a assinatura, o SHA-256 e a
  versão antes de instalar atualizações online; atualizações online sem assinatura válida são
  recusadas.
- O secret `MAINERP_ED25519_PRIVATE_KEY`, com o conteúdo do PEM da chave privada, fica no
  environment `release` (**Settings > Environments > release > Environment secrets**). Não o
  mantenha também em **Settings > Secrets and variables > Actions**: no nível do
  repositório, ele fica disponível para qualquer workflow, inclusive os antigos.
- Gere a chave uma única vez com `python publicacao\gerar_chave_assinatura.py`. O PEM
  privado fica fora do repositório, em `%LOCALAPPDATA%\MainERP\signing\ed25519-private.pem`.
  Nunca o inclua em commits, logs, mensagens ou chats, e mantenha uma cópia segura. O
  launcher contém somente a chave pública.
- Para rotacionar a chave, atualize a chave pública embutida no launcher e o secret do
  environment `release` antes de publicar a próxima release. Instalações existentes só recebem um launcher novo
  pelo instalador.
- A chave de assinatura de releases é independente da chave de licenciamento: nunca
  reutilize uma para a outra.
- Releases até a 0.09 não têm assinatura Ed25519. Instalações anteriores ao launcher com
  suporte a Ed25519 precisam atualizá-lo uma vez (por exemplo, executando o instalador
  atualizado).
- O manifesto não é assinado, mas não pode substituir um pacote assinado válido. Proteja a
  conta do GitHub com autenticação multifator e limite quem pode publicar releases. O
  instalador padrão é público e não usa tokens de acesso.

## Manifesto de atualização

O launcher consulta, por padrão:

`https://github.com/otavioxx/main-erp/releases/latest/download/version.json`

- O repositório e os artefatos da release precisam estar públicos para as atualizações
  anônimas funcionarem.
- O manifesto contém a versão, o nome do ZIP e o SHA-256. Mantenha o campo `url` como o
  nome do ZIP (por exemplo, `MainERP-0.10.1.zip`): o launcher o resolve a partir do endereço
  `latest/download/version.json`, que leva ao artefato da mesma release.
- Não edite manualmente o SHA-256 nem reutilize artefatos ou `version.json` de builds
  diferentes. Se recriar o ZIP, regenere e publique também o manifesto correspondente.
- A configuração do launcher no computador do usuário (URL própria, desativar atualizações) está
  em [instalacao_e_atualizacao.md](instalacao_e_atualizacao.md).

## Conteúdo do pacote

O gerador inclui os arquivos de runtime da raiz e os arquivos Python dos pacotes listados em
`PACOTES`, em `instalador/criar_release.py`. Ao criar um pacote novo, atualize essa lista e
execute os testes. Não inclua arquivos locais ou dados pessoais entre os arquivos Python
desses pacotes.

`publicacao/conferir_pacote.py` confere os pacotes gerados em `dist/` em cada pull request
(check **pytest**) e no workflow de release, antes de assinar. Ele recusa o pacote quando:

- falta um arquivo obrigatório, um módulo `mainerp` importado (pacote ausente de `PACOTES`),
  um ícone referenciado no código ou uma fonte;
- há arquivos que não devem ser distribuídos (bancos, chaves, `tests/`, `__pycache__`,
  `publicacao/`, `.env`, logs) ou caminhos inválidos;
- algum `.py` tem erro de sintaxe;
- `release.json`, `APP_VERSION`, a seção do `CHANGELOG.md` ou o `version.json` não
  conferem com a versão;
- o instalador `.pyz` não leva o mesmo código do ZIP ou os arquivos de instalação deste
  checkout.

Para conferir localmente, gere os pacotes e execute `python -m publicacao.conferir_pacote`.

## Pacote local, sem GitHub

Para gerar e inspecionar o pacote localmente, sem publicar:

```powershell
python instalador/criar_release.py
```

Isso cria `dist/MainERP-<versão>.zip` e `dist/version.json`; não publica a release.

Para atualizar o computador onde o código está disponível, execute
`publicacao\publicar_atualizacao.bat`: ele gera o ZIP da versão configurada e o coloca em
`%LOCALAPPDATA%\MainERP\sistema\atualizacoes\` do usuário atual. Feche o sistema e abra-o
novamente pelo atalho; o launcher instala os pacotes da fila antes de abrir o aplicativo.

Para atualizar outro computador sem servidor online, copie o ZIP gerado para
`%LOCALAPPDATA%\MainERP\sistema\atualizacoes\` desse computador e abra o sistema pelo atalho.
Não copie o ZIP para `releases\` nem execute `main.py` diretamente: é o launcher que verifica
a estrutura do pacote, seleciona a versão e mantém o rollback. Transfira o arquivo por um
meio confiável e, antes de copiá-lo, compare o resultado de
`Get-FileHash .\MainERP-<versão>.zip -Algorithm SHA256` com o campo `sha256` do
`dist\version.json` gerado junto com ele. O instalador local não valida esse hash por conta
própria; pacotes locais são aceitos como transferência manual confiável.

Pacotes locais inválidos vão para `atualizacoes\invalidas\` e os instalados para
`atualizacoes\aplicadas\`. Se a versão já existir ou não for mais nova, o pacote é
ignorado e arquivado. Para corrigir uma release já distribuída, publique uma nova versão com
número maior.
