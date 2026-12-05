# Desenvolvimento do PLUMA

Guia para preparar o ambiente, verificar o código e seguir as convenções do projeto. Para
publicar uma versão, veja [publicar_release.md](publicar_release.md).

## Ambiente

No Prompt de Comando (`cmd`):

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt

:: O pytest usa sempre uma pasta de dados temporária própria.
pytest

:: IMPORTANTE: para abrir o aplicativo, use uma pasta de dados separada,
:: senão o desenvolvimento mexe no mesmo banco que você usa no dia a dia.
set MAINERP_DATA=%LOCALAPPDATA%\PLUMA-dev-dados
:: Somente para testes em dados isolados, simula o protocolo do launcher.
set MAINERP_SCHEMA_PROTOCOL=1
python main.py
set MAINERP_SCHEMA_PROTOCOL=
```

No PowerShell, ative o ambiente com `.\.venv\Scripts\Activate.ps1` e defina a pasta de dados
com `$env:MAINERP_DATA = Join-Path $env:LOCALAPPDATA 'PLUMA-dev-dados'`. Para executar diretamente com dados
isolados, mantenha o protocolo apenas no processo de teste:

```powershell
cmd /c "set MAINERP_DATA=%LOCALAPPDATA%\PLUMA-dev-dados&&set MAINERP_SCHEMA_PROTOCOL=1&&python main.py"
```

A execução direta de `main.py` não consulta atualizações: essa verificação é feita pelo
launcher do atalho instalado. O protocolo acima não substitui as proteções do launcher e
nunca deve ser usado com os dados de produção.

As dependências de execução ficam em `requirements.txt` e as de desenvolvimento (execução,
pytest e Ruff) em `requirements-dev.txt`.

## Verificação

Antes de gerar uma release, execute `verificar.bat` na raiz do projeto. O script usa `.venv`
quando disponível e interrompe com código de erro se Ruff ou pytest falhar.

Os comandos individuais são:

```powershell
python -m ruff check .
python -m ruff format .
python -m pytest
```

Testes sempre com dados e instalações isolados, nunca com dados de produção. O
`tests/conftest.py` cria, a cada execução do pytest, uma pasta temporária
`pluma-testes-*`, aponta `MAINERP_DATA` para ela (mesmo que a variável já esteja
definida) e a apaga no fim; `tests/test_isolamento_dados.py` falha se a pasta de dados
dos testes for a do usuário. Testes que abrem o aplicativo em outro processo continuam
passando a própria pasta em `MAINERP_DATA`. Scripts executados fora do pytest não têm
essa proteção.

### Falhas conhecidas na suíte local

- **Não defina `QT_QPA_PLATFORM=offscreen` para rodar a suíte no Windows.** Sem as fontes
  do sistema, a plataforma offscreen mede o texto errado, e
  `test_config_view.py::test_botoes_mostram_o_texto_inteiro` falha (largura 180 < 244),
  inclusive na `main`. Sem a variável, a suíte passa. O workflow **Qualidade** usa offscreen
  no Linux, onde esse teste não falha. Para scripts que só renderizam PDFs em imagem,
  offscreen pode ser usado.
- **`test_about_updates_dialog.py::test_inicializacao_mostra_novidades_uma_vez` é instável
  na suíte completa.** O teste abre o aplicativo em um subprocesso, e às vezes esse processo
  termina com o código `3221225477` (`0xC0000005`, violação de acesso no Windows), sem
  saída. A falha não depende da alteração em teste: repetido isoladamente, o teste passa
  (`python -m pytest tests/test_about_updates_dialog.py::test_inicializacao_mostra_novidades_uma_vez`).
  Ao reportar um resultado, informe a falha e a repetição isolada; não a trate como aprovada
  sem repetir.

O workflow **Qualidade** roda os checks **Ruff** e **pytest** em pull requests para
`main`, e o workflow **Interface Windows** roda o check **Interface Windows (125% e 150%)**.
O ruleset **Qualidade da main** exige um pull request e a aprovação dos três checks pelo
GitHub Actions. Isso não aciona a publicação de releases. O check **pytest** também gera o
ZIP e o instalador e confere o conteúdo deles (`publicacao/conferir_pacote.py`).

As actions dos workflows ficam fixadas pelo SHA do commit, com a versão em comentário
(`actions/checkout@<sha> # v6.1.0`): uma tag movida no repositório da action não altera o
que roda aqui. Para atualizar, consulte o SHA da nova tag
(`gh api repos/actions/checkout/commits/v6.1.0 --jq .sha`) e troque o SHA e o comentário em
todos os workflows.

## Fluxo no GitHub

- A `main` não recebe push direto: cada tarefa vai em uma branch com prefixo do tipo
  (`feat/`, `fix/`, `docs/`, `chore/`, `refactor/`, `test/`, `ci/`, `release/`).
- O pull request segue o modelo `.github/pull_request_template.md`.
- A integração é sempre por merge commit (squash e rebase estão desativados), para o
  histórico local continuar igual ao remoto. Depois do merge, a branch remota é apagada
  automaticamente; apague a local com `git branch -d <branch>` após `git pull`.
- `.github/copilot-instructions.md` é uma cópia de `CLAUDE.md`: altere os dois juntos.

## Criar uma migração do banco

O esquema é versionado por `PRAGMA user_version`. Para alterar o banco:

1. crie `_migracao_NNN_descricao` em `mainerp/data/database.py`;
2. registre-a em `Database.MIGRACOES` com o próximo número;
3. prefira mudanças **aditivas** (nova tabela ou coluna). Para uma alteração incompatível,
   como a migração 4, valide a proteção do launcher e o procedimento de recuperação antes de
   distribuí-la.

Teste migrações em bancos isolados ou temporários. O funcionamento dos backups criados antes da
migração está em [banco_e_backups.md](banco_e_backups.md).

## Convenções

- Mensagens de commit no formato `tipo: descrição` (`feat`, `fix`, `refactor`, `chore`,
  `docs`, `style`).
  - `feat` Nova funcionalidade
  - `fix`Correção de erro
  - `refactor`Melhoria no código sem mudar comportamento
  - `chore`Configurações, dependencias e tarefas internas
  - `docs`Apenas testos e documentos
  - `style`Ajustes visuais
- Dados do usuário nunca entram no Git (`*.db`, `config.json`, `backups/`, `relatorios/`).
- Os logs da aplicação vão para `dados\logs\sistema.log` (arquivo de 5 MB e até 5 cópias).
- O launcher mantém seu próprio log em `sistema\logs\launcher.log`.
