# Instalação e atualização do PLUMA

Guia para instalar, atualizar, diagnosticar e voltar de versão no computador do usuário. Para
publicar uma nova release, veja [publicar_release.md](publicar_release.md).

O nome do produto é PLUMA; pastas, variáveis e pacotes mantêm o identificador técnico
`MainERP` (por exemplo, `%LOCALAPPDATA%\MainERP`, `MAINERP_DATA` e `MainERP-<versão>.zip`).

## Como funciona

```
%LOCALAPPDATA%\MainERP\
  sistema\                  <- launcher, runtime e releases
    Pluma.lnk               atalho de reserva
    runtime\                Python + bibliotecas (venv principal)
    runtimes\<versão>\      ambiente Python de cada atualização (versões antigas usam runtime\)
    launcher.pyw            o atalho aponta SEMPRE para ele
    releases\<versão>\      uma pasta por versão (as 3 últimas são mantidas)
    current.txt             versão ativa
    atualizacoes\           fila de pacotes .zip; aplicados\ e invalidas\ guardam histórico
    launcher.json           URL do manifesto de atualização online
    logs\                   launcher.log
  dados\                    <- NUNCA é tocada por atualizações
    erp.db, config.json, backup_settings.json, backups\, relatorios\, novidades\,
    logs\sistema.log
```

O launcher é fixo: o atalho sempre abre `sistema\launcher.pyw`. Antes de iniciar o
aplicativo, ele procura atualizações locais e consulta o servidor online, se configurado. O
código de cada versão fica isolado em `releases\<versão>\`; banco, configurações, backups e
relatórios ficam em `dados\`.

## Primeira instalação

1. Tenha o Python 3.10 ou superior instalado (recomendado: 3.12), com o "py launcher".
2. Baixe `MainERP-Instalador-<versão>.pyz` nos artefatos da release e execute no PowerShell:

   ```powershell
   py -3 MainERP-Instalador-<versão>.pyz
   ```

   O instalador extrai os arquivos necessários em uma pasta temporária própria, removida ao
   terminar, inclusive em falhas normais; interrupções abruptas podem deixar resíduos
   temporários. O arquivo baixado permanece e pode ser apagado manualmente depois. O ZIP
   `MainERP-<versão>.zip` é somente para atualização.
3. Abra o PLUMA pelo atalho (Área de Trabalho ou Menu Iniciar). Há também uma cópia em
   `%LOCALAPPDATA%\MainERP\sistema\Pluma.lnk`.
4. Em uma instalação nova, restaure seu backup pela tela de Configurações; o sistema reinicia
   sozinho. A instalação não apaga uma pasta `dados\` que já exista.
5. Se estiver migrando do executável antigo (PyInstaller), confira a restauração e os dados no
   novo sistema antes de remover a instalação antiga.

### Instalação pelo ZIP completo do código

Também é possível usar `instalador\instalar.bat` do ZIP de código-fonte da release. Esse ZIP
traz somente o necessário para instalar (`instalador\`, `mainerp\` e os arquivos da raiz):
testes, documentação e ferramentas de publicação ficam de fora (veja `.gitattributes`). O
instalador não remove nem altera arquivos da pasta de origem: o ZIP extraído permanece
completo e pode ser reutilizado. Ele pode ser executado de novo quando quiser; reinstala o
launcher e recria os atalhos, sem apagar dados.

### Local de instalação

Use o destino padrão para instalações de clientes. Destinos alternativos de `--destino` são
restritos a testes sem atalhos: exigem `--sem-atalhos` e `MAINERP_DATA` com caminho absoluto
fora da pasta de dados padrão e separado da pasta `sistema`. Defina uma pasta de dados
exclusiva para o teste antes de executar o instalador e mantenha a variável definida sempre
que abrir esse launcher. A opção não altera o local de dados de instalações existentes nem
configura atalhos para ele.

Instalações anteriores em destinos alternativos não são migradas automaticamente. Para
atualizar seu launcher com este instalador, use `--sem-atalhos` e informe explicitamente o
local de dados existente em `MAINERP_DATA`; o instalador recusa a pasta de dados padrão.
Se o atalho anterior depender de outra configuração de ambiente, preserve-a. Em caso de
dúvida sobre o local dos dados, interrompa e procure suporte.

### Atalhos

Os atalhos se chamam "Pluma", identificam o PLUMA para o Windows e usam o ícone da aplicação.
Ao reinstalar, o instalador remove os atalhos antigos chamados "MainERP" que abrem o mesmo
launcher; atalhos com esse nome que abrem outro programa são mantidos. Para corrigir
os atalhos de uma instalação existente, feche o sistema, execute novamente o instalador
atualizado e desafixe e fixe novamente o programa na barra de tarefas. O instalador preserva a
pasta de dados. Uma atualização automática de código, por si só, não substitui o instalador
nem recria os atalhos já existentes.

## Como a atualização funciona

Ao abrir pelo atalho com conexão à internet, o launcher consulta o manifesto antes de iniciar
o aplicativo. Se encontrar uma versão superior, baixa o ZIP, confere a assinatura Ed25519, o
SHA-256 e a versão, e instala. Se a consulta ou o download falharem, mantém a versão já
instalada e registra o erro em `sistema\logs\launcher.log`. Para atualizar, feche o sistema e
abra-o novamente pelo atalho.

O launcher cria um ambiente Python em `sistema\runtimes\<versão>` para cada atualização,
instala nele as dependências antes de ativar a release e preserva o ambiente das versões
anteriores para o rollback. Isso requer espaço em disco e acesso às dependências. Não apague
nem substitua esse ambiente durante uma atualização normal.

Pacotes locais colocados em `sistema\atualizacoes\` também são instalados na abertura
(consulte [publicar_release.md](publicar_release.md) para gerá-los). Os inválidos vão para
`atualizacoes\invalidas\` e os instalados para `atualizacoes\aplicadas\`.

### Janela de atualização

Enquanto instala uma atualização, o launcher mostra uma janela mínima (Tkinter, não a
interface Qt do aplicativo), com o mesmo desenho da splash: fundo em gradiente, símbolo e
nome Pluma, uma barra fina, a palavra "Atualizando" e o percentual. A barra avança com o trabalho realmente feito: bytes baixados (quando o
servidor informa o tamanho), arquivos extraídos e pacotes coletados pelo `pip`. A criação do
ambiente e a instalação final dos pacotes pelo `pip` não informam andamento, então a barra
pode permanecer parada nessas etapas por algum tempo. Se a janela não puder ser aberta, a
atualização continua sem ela.

A janela pertence ao launcher fixo: instalações existentes só a recebem ao executar o
instalador atualizado.

### Novidades após atualizar

Após atualizar e abrir a nova versão pelo launcher, o aplicativo apresenta uma vez as
novidades do `CHANGELOG.md`, incluindo as versões intermediárias disponíveis. A leitura é
registrada em `dados\novidades\`; falhas de leitura ou gravação são avisadas e permitem nova
tentativa. Instalações novas e regressões a versões anteriores não exibem o diálogo. A
detecção depende de uma release anterior confirmada ainda presente; por segurança, o diálogo
também é suprimido enquanto existir uma release mais nova, mesmo marcada como ruim.

### Atualizações que alteram o banco

Quando uma release inclui migração, o aplicativo cria automaticamente um backup
`dados\backups\pre_migracao_*.db` antes de atualizar o esquema. As migrações são executadas
uma vez; a migração 4 remove colunas monetárias antigas e não é compatível com versões
anteriores do aplicativo. Mesmo assim, faça um backup próprio antes de atualizar um
banco importante e confirme que ele pode ser restaurado; não confie em uma release de código
anterior para desfazer uma migração. Detalhes dos backups em
[banco_e_backups.md](banco_e_backups.md); para criar migrações, veja
[desenvolvimento.md](desenvolvimento.md).

## Atualização online: configuração

O instalador grava o manifesto padrão em `%LOCALAPPDATA%\MainERP\sistema\launcher.json` em
instalações novas ou quando a URL está vazia. Se o arquivo já tiver uma URL própria, ela é
preservada.

- **Atualizações anônimas:** o repositório e os artefatos da release precisam estar públicos.
  Enquanto o repositório estiver privado, os usuários sem acesso não conseguem baixar os
  arquivos; o aplicativo instalado continua abrindo e o launcher registra a falha em
  `sistema\logs\launcher.log`.
- **Desativar atualizações online:** defina `"disable_online_updates": true` no
  `launcher.json`. Pacotes locais continuam sendo processados.
- **Instalações antigas:** se o launcher não tiver o endereço padrão ou o suporte a Ed25519,
  atualize-o uma vez (por exemplo, executando o instalador atual) e confirme a configuração em
  `launcher.json`. Publicar uma release do código do aplicativo não substitui o launcher fixo
  instalado.

## Rollback

### Falha ao iniciar uma versão nova

Ao iniciar uma versão recém-instalada, o launcher verifica se a janela principal abriu. Se a
nova release falhar antes dessa confirmação, o launcher verifica novamente o esquema. Só
marca a release como ruim (`.ruim`) e volta se houver outra versão válida e compatível. A
checagem considera o banco configurado e qualquer restauração pendente. Se o aplicativo já
abriu e falhar depois, o launcher não volta automaticamente à versão anterior.

Se não houver uma versão compatível para abrir o banco, preserve a pasta `dados\` e instale
uma atualização compatível. Para recuperação offline, solicite ao suporte um ZIP compatível,
mais recente que as versões instaladas, coloque-o em `sistema\atualizacoes\` e abra pelo atalho.
O launcher não reverte migrações nem restaura backups automaticamente. Não restaure um
backup pré-migração só para desbloquear a abertura: ele não contém os lançamentos posteriores.

Esta proteção exige atualizar o launcher pelo instalador antes de distribuir uma migração
incompatível com versões antigas. Atualizar apenas a release do aplicativo não troca o launcher.
Versões que registram o esquema 4 exigem o novo launcher antes de abrir ou restaurar o banco.

### Voltar manualmente para uma versão anterior

1. Feche o sistema.
2. Faça uma cópia do banco atual e dos arquivos importantes em `dados\`.
3. Edite `%LOCALAPPDATA%\MainERP\sistema\current.txt` e informe a versão anterior, cuja pasta
   ainda exista em `releases\`.
4. Abra pelo atalho. O launcher usa o código selecionado se for compatível com o banco e
   mantém os dados e as configurações atuais.

O launcher conserva as três releases válidas mais recentes, a versão atual e a versão válida
compatível mais recente, caso ela esteja fora desse grupo. Releases mais antigas podem já ter
sido removidas. Os backups pré-migração ficam em `dados\backups\`.

## Diagnóstico

- **Launcher e instalação:** `%LOCALAPPDATA%\MainERP\sistema\logs\launcher.log`.
- **Saída e erros do aplicativo:** `%LOCALAPPDATA%\MainERP\dados\logs\sistema.log` (ou a pasta
  definida por `MAINERP_DATA`).
- **A versão instalada não abre:** preserve os logs e a pasta `releases\` antes de qualquer
  remoção; confirme `current.txt` e o espaço livre em disco.
- **Não apague `.ruim` esperando reinstalar o mesmo ZIP:** releases já existentes não são
  instaladas novamente. Corrija o problema, aumente a versão e gere um novo pacote.

### Trava legada de atualização

Se `launcher.log` registrar `Trava de launcher antigo encontrada; atualização adiada.`,
o launcher encontrou `sistema\.update.lock` e não processou as atualizações nessa abertura.
A trava legada era uma pasta e não identifica de forma confiável quem a está usando. A data
de modificação, por si só, não prova que ela esteja abandonada.

Para recuperar uma instalação local, somente com acesso exclusivo ao computador e à pasta
de instalação:

1. Feche o PLUMA e aguarde o término de qualquer instalador ou atualização. Impeça novas
   aberturas por atalhos, tarefas agendadas e outras sessões de usuário.
2. Reinicie o Windows em modo de segurança, sem rede, e não abra o PLUMA nem o instalador.
   Confirme que nenhum processo, tarefa ou outra sessão possa acessar a instalação enquanto
   o procedimento é realizado. Se a pasta for compartilhada ou não for possível garantir
   acesso exclusivo, interrompa e procure suporte.
3. Na pasta `sistema` da instalação afetada, confira se `.update.lock` é uma pasta vazia.
   Se for arquivo, link, não estiver vazia ou houver dúvida sobre sua origem, não a altere
   e procure suporte. Não altere `.update.lockfile`: ela pertence à trava atual.
4. Renomeie somente `.update.lock` para `.update.lock.inativa`, preservando a pasta para
   diagnóstico. Se o nome de destino já existir ou a renomeação falhar, interrompa; não
   sobrescreva nem remova arquivos.
5. Reinicie o Windows normalmente, abra o PLUMA pelo atalho e confira o resultado em
   `sistema\logs\launcher.log`. A ausência da mensagem de trava não confirma, por si só,
   que uma atualização foi instalada.

Não execute esse procedimento durante uma atualização, nem remova a trava automaticamente
por idade. A renomeação não altera `dados\`, releases ou runtimes.

### Mensagem `No module named 'cryptography'`

Confira a mensagem e feche o sistema. No PowerShell da mesma conta do Windows, para uma
instalação no caminho padrão:

```powershell
$python = Join-Path $env:LOCALAPPDATA 'MainERP\sistema\runtime\Scripts\python.exe'
& $python -m pip install 'cryptography>=44,<47'
if ($LASTEXITCODE -eq 0) {
    & $python -c 'from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey'
}
```

O comando exige acesso ao repositório de pacotes configurado para o `pip`. Se falhar, preserve
a mensagem e consulte `sistema\logs\launcher.log`; não desative a verificação de assinatura.
Depois que o comando terminar sem erros, abra o atalho novamente. Para instalações em outro
destino, use o `python.exe` do runtime principal desse destino. Os instaladores que incluem
esta correção preparam a dependência no runtime principal antes de instalar ou atualizar o
launcher; as releases do código não substituem o launcher fixo.

## Dados em outro local

Defina a variável de ambiente `MAINERP_DATA` com a pasta desejada. As atualizações não
removem nem substituem essa pasta.

## Desinstalar

Apague `sistema\` e os atalhos. Preserve `%LOCALAPPDATA%\MainERP\dados\` se precisar do banco,
das configurações, dos backups ou dos relatórios.
