# Histórico de Desenvolvimento

## 2026-12-20

### Publicação da release 0.19.1

- Tag `v0.19.1` sobre o merge do PR #111 (42eea79). O workflow Release foi concluído com sucesso, e a `latest` passou a ser a 0.19.1, com os artefatos assinados.
- Download sem login a partir de `releases/latest/download`: o SHA-256 do ZIP confere com o `version.json` e o do `.pyz` com o `instalador.sha256`. O workflow "Conferir release", disparado manualmente, foi concluído com sucesso.
- Atualização online: a instalação isolada pelo `.pyz` publicado da 0.19.0 (`--sem-atalhos`, `MAINERP_DATA` de teste) baixou e instalou a 0.19.1 pelo launcher. Aberta pelo launcher, a 0.19.1 criou o `.ok` em cerca de 8 s. Com o código instalado, `/`, `/parcelas?pagina=2`, `/apple-touch-icon.png`, `/manifest.webmanifest` e `/estilo.css` responderam 200 com os tipos certos.
- Sem teste com cópia do backup real: não há migração nem mudança no desktop. A instalação de teste foi apagada.

### Preparação da release 0.19.1

- Versão 0.19.1 (PATCH), com o PR #110 desde a 0.19.0: ajustes do acesso pelo navegador no celular (total da lista de parcelas, listas em páginas, tela de início do iPhone).
- Sem migração (o esquema continua 14), sem dependência nova, e o launcher não mudou. Um rollback para a 0.19.0 abre o mesmo banco.
- Validação antes do PR: Ruff e Pyright sem erros; pytest completo em quatro grupos, 1.668 aprovados e 3 ignorados; checks do PR aprovados. Testado num iPhone pelo atalho da tela de início.

### Total da lista de parcelas no navegador

- O rótulo do destaque em `/parcelas` era só "Total" e não dizia o que somava. Agora é "Total vencido" no filtro Vencidas e "Total em aberto" em Todas em aberto (`mainerp/web/paginas.py`). A soma continua a mesma: o valor em aberto das parcelas filtradas, inclusive as que passam do limite de cartões exibidos.
- O destaque (`.total`, usado também no cliente, na venda e na parcela) ficou menor: fonte de 22 para 18px e menos espaço vertical.
- Teste: `tests/test_web.py` confere os dois rótulos.

### Páginas nas listas do navegador

- As listas mostravam só os `LIMITE` (100) primeiros registros e pediam para usar a busca; com 484 parcelas vencidas nos dados reais, o resto ficava inacessível sem buscar por nome. `_pagina_lista` agora fatia por `?pagina=N` (`_pagina()`: ausente, zero, negativa ou não numérica vira 1; acima do fim vira a última) e o modelo `lista.html` mostra "Anteriores", "Página N de M" e "Próximas", mantendo filtro e busca nos links. Buscar ou trocar de filtro volta à página 1.
- Os botões ficam num `<p class="paginas">`, não em `<nav>`, porque o CSS de `nav` é o do menu fixo embaixo.
- Testes: `test_lista_longa_em_paginas` e `test_lista_curta_sem_paginas`.

### Tela de início do iPhone

- `base.html` ganhou as metatags `apple-mobile-web-app-*` (tela cheia, título "Pluma", barra de status `black-translucent`), `theme-color` com `nav_bg` e o link `apple-touch-icon`.
- O ícone (`/apple-touch-icon.png`) é o PNG de 256 px guardado no `icon.ico` da raiz, lido por `icone_png()` em `mainerp/web/modelos.py`. Assim não foi preciso pôr arquivo novo no pacote (`criar_release.py` não mudou). A CSP passou a permitir `img-src 'self'`, porque sem isso o navegador bloqueava o ícone.
- Zoom: o viewport tem `maximum-scale=1, user-scalable=no`, mas o Safari do iOS ignora essas opções. Quem bloqueia a pinça e os dois toques é `touch-action: pan-x pan-y` no `html`. Os campos já usam 16 px ou mais, então o iOS também não amplia ao tocar neles. Por pedido do usuário, a página perde a ampliação por pinça, recurso de acessibilidade.
- `viewport-fit=cover`: o cabeçalho soma `env(safe-area-inset-top)` para não ficar sob o relógio. O menu de baixo já somava `safe-area-inset-bottom`.
- Manifesto (`/manifest.webmanifest`, `display: standalone`, `scope: /`): no primeiro teste num iPhone, as metatags sozinhas não bastaram, e o atalho abria com os botões do Safari. O link usa `crossorigin="use-credentials"`, porque o navegador busca o manifesto sem cookies e a Cloudflare Access desviaria essa busca para o login. A CSP ganhou `manifest-src 'self'`.
- Teste: `test_pronto_para_tela_de_inicio_do_iphone`. A conferência visual foi feita no Chrome, imitando um iPhone. Ainda falta testar num iPhone de verdade.

### Publicação da release 0.19.0

- Tag `v0.19.0` sobre o merge do PR #109 (c278133). Workflow Release concluído; os seis artefatos foram baixados sem login, o ZIP e o instalador com os SHA-256 dos manifestos, e o workflow "Conferir release" aprovou hashes, conteúdo e assinaturas.
- Atualização online da 0.18.0 para a 0.19.0, pelo launcher, em instalação isolada com cópia de um backup real: migração do esquema 13 para o 14 com todas as tabelas idênticas e só a coluna `recebido_por` nova; `.ok`, integridade e chaves estrangeiras OK e sem erros nos logs. Flask, Waitress e PyJWT foram instalados nessa atualização. Com o código instalado, as 2.121 páginas do navegador abriram sem erro e 73 recebimentos mantiveram o total de cada venda.
- Instalação nova pelo `.pyz` publicado, aberta com `.ok`. As cópias foram apagadas.
- Não testados: login real da Cloudflare, celular e leitor de código de barras no inventário.

### Preparação da release 0.19.0

- Versão 0.19.0 (MINOR): PRs #106 a #108 desde a 0.18.0, o acesso opcional pelo navegador com recebimento de parcelas. O CHANGELOG avisa que o acesso de fora da loja ainda está em fase de teste.
- Migração 14 (esquema 13 para 14). A 0.18.0 não abre o banco atualizado: se a 0.19.0 falhar depois de migrar, o launcher não volta, e a correção precisa sair em versão nova.
- `requirements.txt` ganhou Flask, Waitress e PyJWT, instalados na atualização. O launcher não mudou.
- Atualização testada em instalação isolada, pelo launcher da 0.18.0 e com pacote local, sobre cópia de um backup real (esquema 13): todas as tabelas idênticas, só a coluna `recebido_por` nova, integridade e chaves estrangeiras OK.
- Com o código instalado e cópias do mesmo banco: ciclo de venda, cancelamento, crediário, recebimento, devolução, condicional, conversão, pedido, ajuste, inventário e PDFs; restauração do backup; 2.121 páginas do navegador sem erro; 73 recebimentos pelo navegador (valor igual, menor e maior), com o total de cada venda mantido; opção ligada e desligada na janela principal durante gravações.
- Validação: Ruff e Pyright sem erros; pytest completo em quatro grupos antes da troca de versão, 1.666 aprovados e 3 ignorados; pacote conferido por `conferir_pacote` (178 arquivos).
- Não testados: login real da Cloudflare, celular e leitor de código de barras no inventário.

### Acesso pelo navegador, etapa 3: recebimento de parcelas

- Tocar numa parcela em aberto abre `/parcelas/<id>`, com valor, data e forma de pagamento. Usa `Duplicata.marcar_como_paga`, a mesma regra do desktop; valor diferente do da parcela pede confirmação, com a mesma explicação.
- Migração 14 (aditiva, aprovada pelo usuário): `duplicatas_pagas.recebido_por` guarda o e-mail do login, ou "Neste computador" sem login. Fica em branco nos pagamentos antigos e nos do desktop. Aparece na venda, no navegador. A 0.18.0 não abre o banco atualizado.
- Com duas pessoas recebendo, `marcar_como_paga` ganhou `valor_esperado`: se outro recebimento mudou o valor da parcela, recusa dentro da transação, em vez de dividir a diferença. O desktop também o usa e recarrega a lista depois de uma falha.
- `PRAGMA query_only` só é desligado durante o registro. Todo envio exige `Origin` do próprio site, para outra página aberta no navegador não registrar um recebimento.
- Textos de Configurações passam de "Consultas" para "Acesso pelo navegador".
- Faltam: estorno de recebimento (regra a decidir), comprovante pelo navegador, login real da Cloudflare e teste em celular.

### Acesso pelo navegador, etapa 2: opção, abertura com o PLUMA e login

- Configurações ganhou a seção "Acesso pelo navegador": liga as consultas e guarda os dados do login (site, equipe e código do aplicativo na Cloudflare). `Config.obter_acesso_web` devolve `AcessoWeb`; valor inválido no `config.json` deixa o acesso desligado.
- `mainerp/web/servico.py` abre o Waitress numa thread do próprio PLUMA, ao iniciar ou ao ligar a opção. O Flask só é importado se a opção estiver ligada. Ao desligar, todo pedido é recusado na hora, mas a porta 8000 só é liberada ao fechar o PLUMA: o Waitress não tem parada pública a partir de outra thread. Cada thread usa a própria conexão (`obter_database`), só para leitura.
- A porta é aberta em modo exclusivo: no Windows, o Waitress sozinho a dividiria com outro programa sem erro. Porta ocupada mostra aviso, e o restante do sistema segue normal.
- Login: pedidos de fora só passam com o nome do site cadastrado e o token `Cf-Access-Jwt-Assertion` válido (PyJWT: RS256 com as chaves públicas da equipe, emissor, código do aplicativo, validade e e-mail). Sem internet para buscar as chaves, recusa. Este computador entra direto, como já abre o próprio PLUMA. Quem pode entrar é definido na Cloudflare.
- `Cache-Control: no-transform` evita que a Cloudflare troque os e-mails das páginas por um código que depende de JavaScript.
- `mainerp/web` entra em `PACOTES`, e `requirements.txt` recebe Flask, Waitress e PyJWT: o launcher os instala com o `pip` na atualização. Launcher, instalador, assinaturas e banco não mudam.
- Faltam: túnel e aplicativo na Cloudflare, login real (os testes usam chaves próprias), teste em celular e o roteiro de configuração.

### Acesso pelo navegador, etapa 1: consultas (só local)

- Decisões do usuário: acesso opcional pelo celular, de fora da loja, para duas pessoas; primeiro consultas, depois recebimento de parcelas. O servidor fica no PC da loja, com o banco atual. A conexão testada usa CGNAT, o que descarta abrir porta no roteador; a saída escolhida é a Cloudflare (Tunnel e Access). As instruções do projeto registram a exceção à regra de não ter versão web.
- `mainerp/web` (Flask e Waitress) reaproveita as consultas dos modelos: resumo, parcelas em aberto, clientes, condicionais, vendas, produtos e fornecedores. O preço de custo não aparece. Listas mostram até 100 registros e avisam para usar a busca.
- Interface para celular, sem JavaScript: menu fixo embaixo, com os ícones da barra lateral do desktop, e Fornecedores no Resumo; totais em destaque; dias de atraso nas parcelas; na venda e na condicional, o cliente abre o cadastro; o telefone com DDD liga com um toque.
- Ainda não há login. Por isso, o servidor escuta só em `127.0.0.1` e recusa endereço de outro computador, nome de site e cabeçalhos de túnel ou proxy. A conexão usa `PRAGMA query_only`, e o SQLite recusa qualquer gravação.
- Nada chega às lojas: o aplicativo não abre o servidor, o pacote de release não inclui `mainerp/web`, e as dependências estão só em `requirements-dev.txt`. Para ver: `MAINERP_DATA` com um banco fictício e `python -m mainerp.web`, que não abre sem a variável.
- Testes em `test_web.py`; `test_arquitetura.py` confere que o pacote não importa PyQt6, e `test_release_updates.py`, que ele não vai na release.
- Faltam: iniciar com o PLUMA, opção em Configurações, validação do login da Cloudflare e teste em celular.

## 2026-12-19

### Publicação da release 0.18.0

- Tag `v0.18.0` sobre o merge do PR #105 (ed5018d). Workflow Release concluído; os seis artefatos foram baixados sem login, o ZIP e o instalador com os SHA-256 dos manifestos, e o workflow "Conferir release" aprovou hashes, conteúdo e assinaturas.
- Antes da tag, com o pacote local sobre cópia de um backup real (esquema 8): migração para o 13 sem perda de registros, só o EAN dos produtos alterado; telas e janelas abertas sem erro; venda, cancelamento, crediário, recebimento, devolução, condicional, conversão, pedido, ajuste, inventário e PDFs do estoque conferidos por script; backup automático e restauração concluídos, inclusive do backup original.
- Depois de publicar: atualização online da 0.17.0 para a 0.18.0 e instalação nova pelo `.pyz` publicado, em instalações isoladas, com `.ok`, integridade e chaves estrangeiras OK e sem erros nos logs. As cópias foram apagadas.
- Não testados: leitor de código de barras no inventário e backup manual com restauração pela tela.

### Colunas cortadas em Clientes, Fornecedores e Movimentações

- Encontrado na comparação visual das telas antes da tag da 0.18.0. Clientes e Fornecedores usavam 50 px na coluna Código e cortavam o título; passam a usar `LARGURA_COLUNA_CODIGO`, como as telas de produtos. Em Clientes, a Observação cedeu os 20 px.
- Fornecedores: o Nome usa `ajustar_coluna_principal`, com mínimo de 280 px, e a Observação encolhe antes dele. Antes, em 150% (1280 px de largura útil), os nomes longos apareciam cortados.
- Movimentações: em 150%, a soma das larguras mínimas (1010 px) passava da área da tabela e o fim da Origem ficava escondido. Data, Tipo e o mínimo da Origem foram reduzidos conforme a medida dos textos, e a soma passou a 970 px.
- Testes de largura em `test_listagem_tables.py` e `test_estoque_view.py`; capturas refeitas em 100% e 150%. Ruff e Pyright sem erros; pytest completo, 1584 aprovados e 3 ignorados.

### Preparação da release 0.18.0

- Versão 0.18.0 (MINOR): PRs #88, #89, #93 a #103 desde a 0.17.0. Produtos e estoque (EAN automático, grupo, subgrupo e coleção, cadastros auxiliares, movimentações, preço promocional, tela Estoque e inventário), Configurações em página única, atalhos "Pluma", limpeza de `mainerp/` e correções de pedido e condicional.
- Migrações 9 a 13 (esquema 8 para 13). A 0.17.0 não abre o banco atualizado: se a 0.18.0 falhar depois de migrar, o launcher não volta, e a correção precisa sair em versão nova.
- O launcher mudou só em tipagem e tratamento de falhas da janela. Ele e os atalhos com o nome novo chegam às instalações existentes só pelo instalador.
- CHANGELOG: `[Unreleased]` virou `[0.18.0] - 2026-12-19`, sem mudar o texto, e recebeu depois o item das colunas de Clientes e Fornecedores; a extração das notas retorna 22 itens.
- Atualização testada em instalação isolada, pelo launcher da 0.17.0 e com pacote local, sobre cópia de um backup real (esquema 8): integridade e chaves estrangeiras OK, nenhum registro perdido e só o EAN dos produtos alterado. Backup automático e restauração desse backup concluídos na 0.18.0. As cópias foram apagadas.
- Validação: Ruff e Pyright sem erros; pytest completo em quatro grupos, 1540 aprovados e 3 ignorados; tag v0.18.0 válida e superior à `latest`; pacote conferido por `conferir_pacote` (172 arquivos do aplicativo).
- Não testados: leitor de código de barras no inventário, janela "Escolher preço" em 150% e backup manual com restauração pela tela. O download assinado só pode ser conferido depois de publicar.

### Backup recusado com produtos sem promoção

- Encontrado no teste de atualização da 0.17.0 para a `main`, com cópia de um backup real: a migração 12 deixa `preco_promocional_centavos` em branco nos produtos sem promoção, e `DatabaseManager._verify_database` exigia inteiro em toda coluna `_centavos`. O backup automático falhava e nenhum backup era aceito na restauração, nem os antigos, porque a cópia é migrada antes da conferência. Nenhuma versão publicada tem o problema.
- A conferência aceita vazio só nas colunas que o esquema declara opcionais (hoje, só essa). Texto e valor fracionado continuam recusados. Sem migração.
- Teste em `test_restore_validation.py`. O mesmo teste de atualização confirmou a migração do esquema 8 para o 13 sem perda de registros; nos dados existentes, só o EAN dos produtos mudou.

### Tela Estoque, etapa 3: relatórios em PDF

- `print_estoque.py` reúne três documentos no padrão de `padrao_pdf`: movimentações (o que a tela mostra, com os filtros), folha de contagem (por descrição, sem o estoque do sistema; o já contado sai preenchido) e diferenças do inventário. Sem migração.
- `SITUACOES` passou de `InventarioView` para o modelo, e `data_hora_br` (helpers) substitui as duas formatações repetidas das telas.
- Corrigido: em 1280 px, as datas do período em Movimentações apareciam cortadas. Agora têm largura fixa, e a busca por nome pode encolher mais.
- Medido: 1.000 movimentações em 1 s e 5.000 em 9 s; folha com 3.000 produtos em 2 s.
- Testes em `test_relatorios_estoque.py`.

### Roda do mouse em todas as tabelas

- Apontado pelo usuário: a lista de inventários não mudava de linha com a roda do mouse. A regra não estava documentada e dependia de cada tela herdar `TableScrollNavigationMixin`; faltava também em Movimentações e Histórico de entradas do cadastro do produto, em "Em aberto" do cliente, nas listas de cores, tamanhos e grupos e na escolha do preço promocional.
- `configurar_interacao_listagem` passou a ligar a rolagem (`rolar_por_linha`), e o mixin, repetido em 17 telas com os mesmos parâmetros, foi removido. Cada tabela tem o próprio controle, então uma janela pode ter várias. A comparação da restauração de backup fica de fora: não tem seleção nem barra de rolagem.
- Regra em `identidade_visual.md` e nas instruções do projeto; `test_arquitetura.py` recusa tabela nova sem ela.

### Inventário: produtos não contados ficam com estoque 0

- Decisão do usuário, que substitui a da etapa 2 (manter o estoque): ao finalizar, o produto do inventário sem contagem vale como nenhuma peça na loja. As peças em condicional permanecem no estoque, porque estão com clientes e ainda serão vendidas ou devolvidas. Produtos de fora do inventário não mudam.
- `Inventario.finalizar` grava o estoque e o reservado do encerramento nos não contados e deixa `contado` em branco (`ItemInventario.zerado`), para distingui-los de uma contagem igual a zero. Continua exigindo ao menos um produto contado.
- A confirmação mostra quantos produtos e peças serão zerados, com "Não" como resposta padrão.

## 2026-12-18

### Tela Estoque, etapa 2: inventário

- Decisões do usuário: inventário salvo; produtos não contados mantêm o estoque e são listados em um aviso; vendas permitidas durante a contagem, com a diferença calculada pelo estoque do momento em que o produto foi contado.
- Migração 13 (`_migracao_013_inventarios`), aditiva: tabelas `inventarios` e `inventario_itens`, vazias. Cada contagem guarda o estoque, as peças em condicionais ativas e a última movimentação daquele momento.
- Diferença = contado na loja + em condicional - estoque. `Inventario.finalizar` lança a diferença (EC ou SC, origem "Inventário nº N") por `MovimentacaoEstoque.registrar`, numa só transação: qualquer recusa desfaz tudo.
- Proteções: só um inventário aberto por vez; somar uma leitura depois de o estoque mudar pede a recontagem; produto com ajuste manual ou contagem depois de contado não é lançado em dobro, e o usuário reconta antes de finalizar.
- `EstoqueView` passa a ter as abas `MovimentacoesView` (a tela da etapa 1) e `InventarioView`; `InventarioDialog` é a contagem, maximizada como os movimentos. `configurar_modelo` aceita `busca=None`, e a ligação da busca virou `ligar_busca`.
- `acompanhar_selecao` reiniciava um temporizador a cada célula escrita. Com 3.000 produtos, cada leitura do inventário levava cerca de 2 s; agora o temporizador ativo não é reiniciado, o que vale para todas as listagens.
- Falta a etapa 3: relatórios em PDF (movimentações, folha de contagem e diferenças).
- Testes em `test_inventario.py` (regras e migração) e `test_inventario_telas.py`.

### Tela Estoque, etapa 1: movimentações de todos os produtos

- Decisões do usuário: uma tela "Estoque" com duas abas (Movimentações e Inventário) e inventário salvo, que pode ser pausado. Esta etapa entrega só as movimentações.
- `EstoqueView`, no menu Movimento, depois de Devoluções. `MovimentacaoEstoque.listar_periodo` traz as movimentações com os dados do produto; nome, tipo e totais são filtrados na tela. Sem migração.
- As buscas por código (F3) e EAN (F4) limpam os filtros e mostram todo o histórico do produto, como o número em Devoluções.
- "Ajustar estoque…" (Ctrl+N) reutiliza `ProdutoSelectionDialog`, que só lista produtos ativos, e `AjusteEstoqueDialog`.
- Ícone `arrow-right-left`, já existente: um novo exigiria mudar a lista de arquivos do instalador.
- `ajustar_coluna_principal` arredondava para baixo a redução das colunas e podia sobrar 1 px, com barra de rolagem horizontal. Agora arredonda para cima, em todas as listagens que a usam.
- Testes em `test_estoque_view.py`; a tela entrou nos testes comuns das listagens e da navegação.

### Preço promocional, etapa 2: venda e condicional (Produtos e estoque, item 5)

- Decisão do usuário: ao incluir um produto na venda ou na condicional, pede-se só a quantidade e vale o preço do cadastro; com promoção no dia, uma janela mostra os dois preços. Substitui a primeira versão desta etapa (commit `632edc7`), com o botão "Promoção" (F7) ao lado do campo de preço.
- `EntradaRapidaSaidaMixin` esconde o campo de valor, que continua no pedido, e o Enter na quantidade inclui o item. `_ler_valor` separa o valor digitado (pedido) do preço do cadastro (venda e condicional).
- `_incluir_com_preco` atende a entrada rápida e a busca (F3), depois da conferência de estoque, e substitui as três cópias manuais do `Produto`. `escolher_preco_venda` só abre `PrecoVendaDialog` com `Produto.promocao_vigente`; cancelar não inclui o item. `solicitar_preco_venda` saiu.
- Sem preço digitado, o ajuste de valor fica no desconto (F10). Incluir mais unidades de um item antigo com preço diferente (condicional ou venda já gravada) passa todas ao preço atual; alterar a quantidade (Enter) mantém o preço do item.
- Corrigido em `_adicionar_produto` da condicional: ao somar a um item existente com outro preço, o subtotal mudava e `preco` ficava o antigo. Agora vale o último preço, como na venda.
- Só o valor praticado é gravado: relatórios, comprovantes e devoluções não mudam, e não há registro de que o item saiu em promoção. Sem migração nova.
- Testes em `test_preco_promocional.py`. Suíte: 1481 aprovados, 3 ignorados; Ruff e Pyright sem erros.

### Preço promocional, etapa 1: banco, regras e cadastro (Produtos e estoque, item 5)

- Decisões do usuário: um só preço por produto em cada venda (normal e promocional não convivem); a promoção também valerá na condicional; baixar o preço de venda até o promocional, ou abaixo dele, é recusado.
- Migração 12 (`_migracao_012_preco_promocional`), aditiva: `preco_promocional_centavos`, `promocao_inicio` e `promocao_fim` em `produtos`, em branco.
- `Produto.salvar` confere a promoção: maior que zero, menor que o preço de venda, fim não anterior ao início e datas só com preço. Não confere o markup mínimo. `Produto.promocao_vigente` inclui os dias de início e fim.
- Cadastro: custo, markup e venda passam a ocupar uma linha, e a promoção (com o estoque, na edição) a seguinte. A altura da janela não mudou; a largura foi de 500 para 720 px (novo) e de 960 para 1040 px (edição). No cadastro em lote, a promoção continua preenchida, como os demais campos.
- Testes em `test_preco_promocional.py`.

### Desconto do pedido acima do subtotal

- O desconto só era conferido ao ser digitado (F10). Com itens removidos ou alterados depois, passava do subtotal, consumia o frete e o `max(0, ...)` do total escondia a diferença.
- `PedidoUtils.conferir_frete_desconto` (frete e desconto não negativos, desconto até o subtotal) vale em `criar_pedido` e `atualizar_pedido`, inclusive para o desconto preservado, e a tela a usa antes da confirmação. O cálculo do total não mudou. Pedidos já gravados não são alterados; um pendente com desconto acima do subtotal só precisa ser corrigido ao ser editado. Sem migração.
- `_finalizar_pedido` devolve se gravou: em "Salvar" ao cancelar ou fechar, a janela fechava mesmo com o salvamento recusado e o pedido digitado se perdia.
- `_cancelar_condicional` tinha o mesmo defeito: agora só fecha se `_salvar_condicional` gravou. O fechamento pelo X da condicional já conferia.
- Testes em `test_pedido_utils_money.py`, `test_pedido_model.py` e `test_dialogos_movimento.py`.

### Conversão de condicional com preço e desconto combinados

- `_converter_em_venda` incluía os itens pelo `Produto` do cadastro: a venda usava o preço atual, ignorava `desconto_centavos` e descartava sem aviso o item com preço zerado no cadastro, encerrando a condicional do mesmo jeito. O total divergia do mostrado na confirmação.
- A venda passa a receber o preço de cada item e o desconto da condicional; o cadastro do produto não muda. Itens que não entram (falta de estoque ou preço zero na condicional) são listados em um aviso antes de a venda abrir. O usuário ainda pode alterar preços, itens e desconto na venda. Sem migração.
- Testes em `test_venda_atomica.py`: preço do cadastro maior e zerado, desconto, e aviso dos itens que ficaram de fora.

## 2026-12-17

### Limpeza de mainerp/ (auditoria e etapas aprovadas)

- Auditoria registrada em `UNTANGLE.md` (constatações F-001 a F-016, decisões D-001 a D-005). Antes de mexer, três regras foram quebradas de propósito (estoque negativo, arredondamento, prazo de 30 dias) e a suíte pegou as três.
- Removidos 86 métodos "para compatibilidade/legado" sem chamador e o código sem uso confirmado por vulture e busca textual em todo o repositório, inclusive o que ficou órfão depois. Métodos usados só por testes ficaram.
- Pedidos são gravados só por `PedidoUtils`: `Pedido.salvar` (só testes, sem conferir o status) e `DatabaseUtils.executar_com_retry` saíram.
- Uma só `executar_query`, a de `DatabaseUtils`: a cópia em `BaseModel` saiu e os modelos chamam a de `DatabaseUtils`. Os testes que trocavam o banco só em `base_model` passam a trocá-lo também em `database_utils`.
- Dependências: `psutil` (sem import) e `pytz` (só em `data_hora_brasilia`, sem chamador) saíram do `requirements.txt`. Os runtimes novos não os instalam; os de versões anteriores não mudam. Importação de todos os módulos com os dois bloqueados: ok.
- `PRAZO_ENTRE_PARCELAS` é a única fonte dos 30 dias (antes também `'+30 days'` no SQL e `timedelta(days=30)` no pagamento).
- Verificação de backup: `get_database_info` saiu; contava tabelas que `_completar_informacoes_banco` sobrescrevia.
- Moeda: `moeda_centavos` foi para `mainerp/data/money.py` e `formatar_moeda` a usa; a tela passa a mostrar negativos e meio centavo como os PDFs. `padrao_pdf.moeda` e `devolucao_dialog._moeda` saíram.
- `Pedido.obter_itens` deixa o erro subir e a tela de pedidos mostra a mensagem em vez de abrir a edição vazia (salvar apagava os itens). Os outros leitores que devolvem vazio em erro aguardam decisão: muitos chamadores não capturam erro de banco e, no PyQt6, exceção solta num slot fecha o app.
- Componentes Qt de `domain/utils/helpers.py` foram para `ui/formulario.py`; `domain/` não importa mais PyQt6. `_somente_digitos` e o conversor de datas da condicional usam `apenas_digitos` e `converter_data_string`. `formatar_data` saiu: telas e relatórios usam `data_br`, agora em `domain/utils/helpers.py`; valores antigos gravados com hora passam a aparecer como dd/mm/aaaa nas telas, como nos PDFs.
- Comentários que só narravam histórico ("CORREÇÃO", "ATUALIZADO", "NOVO") removidos; os 8 arquivos fora do `ruff format` foram formatados em commit próprio.
- Testes de caracterização novos (moeda, datas, dígitos, itens do pedido, informações de backup). Três testes de interface dependem do foco da janela e falham às vezes com o desktop em uso (passam isolados).
- Para não voltar: Pyright (basic, 3.10, `mainerp` e `tests`) configurado em `pyproject.toml`, no `verificar.bat` e no CI (job Pyright, no Windows por causa do pywin32); `tests/test_arquitetura.py` trava o domínio sem PyQt6 e a `executar_query` única; a tabela "Um jeito para cada coisa" entrou em `.github/copilot-instructions.md`, e o `CLAUDE.md` passou a importar esse arquivo em vez de manter uma cópia. O `requirements-dev.txt` exclui o PyQt6 6.12.1, cujos stubs declaram obrigatório o parâmetro `arguments` de `pyqtSignal` (27 falsos erros no CI); a instalação dos usuários não muda.
- Validação de cada etapa: Ruff, Pyright basic/3.10 em `mainerp` e `tests` (0 erros) e suíte completa; última: 1440 aprovados, 3 ignorados. Sem migração. `mainerp/`: 1568 linhas removidas, 597 incluídas.

## 2026-12-08

### Apresentação do sistema no GitHub

- Pedido do usuário: banco fictício com dados em todas as telas, capturas das telas principais e apresentação do sistema no GitHub.
- `docs/apresentacao/gerar_banco_demo.py`: cria o banco pelos modelos do aplicativo (venda, condicional, pedido, devolução, vale, ajuste e recebimento), em ordem cronológica nos últimos 120 dias, para estoque, saldos e parcelas ficarem coerentes; só as datas que os modelos gravam como "hoje" são ajustadas por SQL. Semente fixa; confere integridade e chaves estrangeiras no fim. Recusa pasta que já tenha `erp.db`.
- O repositório é público: nenhum dado veio do banco real. CPFs e CNPJs têm dígito verificador inválido de propósito (gravados por SQL, já que os modelos os recusam) e os e-mails usam `example.com`.
- `docs/apresentacao/capturar_telas.py`: 14 PNGs da janela real (12 em 1366x768 e 2 do cadastro de produto) em `telas/`; só aceita o banco com a empresa LOJA MODELO.
- README: banner da marca, links rápidos, tela de vendas conforme o tema do GitHub (`<picture>`) e grade com seis telas; galeria completa em `docs/apresentacao/README.md`. A pasta não entra no pacote de instalação.

### Alarme falso do workflow "Conferir release"

- A conferência diária falhou em 06, 07 e 08/12 com "ícones ou fontes ausentes: ['tag.svg']" na 0.17.0. A release está íntegra: `conferir_zip` exigia a lista `ICONES` da `main`, e o `tag.svg` entrou nela no PR #93, depois da publicação.
- `conferir_release` passou a usar a lista do `criar_release.py` que vai no instalador da própria release (`icones_e_fontes_do_instalador`, leitura por `ast`, sem executar o código do pacote). Ao gerar pacotes (pull requests e workflow de release), `conferir_zip` continua exigindo a lista do projeto.
- Testes: ícone novo na `main` não reprova a release publicada, ícone da lista da própria release é exigido e instalador sem lista válida é recusado. Validação: Ruff, Pyright (3.10) e 57 testes de `test_conferir_release.py` e `test_conferir_pacote.py`; a `latest` v0.17.0 real, antes recusada pelo código da `main`, foi aprovada.

## 2026-12-06

### Movimentações de estoque e ajuste com motivo (Produtos e estoque, item 4)

- Decisões do usuário: Estoque só para leitura com "Ajustar estoque…"; Histórico de entradas fixo à esquerda (280 px) e, à direita, as abas Produto (o cadastro, que abre primeiro) e Movimentações; contagem igual ao estoque sem registro.
- Migração 11 (`_migracao_011_movimentacoes_de_estoque`), aditiva: tabela `movimentacoes_estoque` (produto, data e hora, tipo, quantidade com sinal, saldo e origem), vazia. A origem é texto porque uma venda excluída deixa de existir.
- `MovimentacaoEstoque.registrar` é o único ponto que muda o estoque de um produto já gravado: usa o cursor da transação de quem chama e grava estoque e movimentação juntos. Usado em `Venda.registrar` (SV), cancelar e excluir venda (EV), `Devolucao.registrar` (ED), `PedidoUtils.receber_pedido` (EP) e `ajustar` (EM, SM, EC e SC). A regra do estoque negativo passou para ele.
- `Produto.salvar` não grava mais o estoque ao editar: um cadastro aberto com o número antigo desfaria uma movimentação. `Produto.atualizar_estoque`, sem uso, foi removido.
- Item de banco antigo que aponta para produto inexistente continua sendo ignorado ao receber pedido e ao cancelar ou excluir venda.
- `ajuste_estoque_dialog.py` (novo). A janela de edição passou de 900 para 960 px de largura; na edição, Preço de venda e Estoque ficam lado a lado para compensar a altura das abas. Depois de um ajuste, a tela Produtos recarrega mesmo se o cadastro for cancelado (`dados_alterados`, que também cobre as listas renomeadas).
- Testes: `test_movimentacoes_estoque.py` (novo); os que gravavam estoque pelo cadastro passaram a usar o ajuste. Suíte: 1419 aprovados, 3 ignorados. Cópia isolada do banco real (654 produtos): do esquema 10 para o 11, todas as tabelas anteriores idênticas.

### Cadastros auxiliares em Configurações (Produtos e estoque, item 3)

- Decisões do usuário: renomear para um nome que já existe só avisa, sem juntar os itens; cores, tamanhos, grupos, subgrupos e coleções são únicos em cada lista.
- `OpcaoProduto.renomear`: troca o nome na lista e nos produtos, ativos ou não, na mesma transação. `_conferir_nome` vale para incluir e renomear e passou a ignorar também os acentos, como os filtros já faziam ("VERAO" e "VERÃO" seriam a mesma opção). Corrigir o acento do próprio item continua possível. No banco, as tabelas já têm `UNIQUE` no nome; itens antigos que só diferem no acento são mantidos.
- `OpcoesProdutoDialog`: botão Renomear ao lado de Excluir. O cadastro aberto acompanha as trocas (`renomeadas`); sem isso, salvar o produto depois de renomear pelo "+" devolveria o nome antigo. Se o cadastro for cancelado depois de uma troca, a tela Produtos é recarregada.
- Configurações: botões das cinco listas no cartão Produtos, que abrem a mesma janela do "+". As mudanças valem na hora, fora da barra de salvar. Sem migração.
- Testes novos em `test_cores_tamanhos.py` e `test_config_view.py`. Suíte: 1403 aprovados, 3 ignorados.

### Grupo, subgrupo e coleção (Produtos e estoque, item 2)

- Decisões do usuário: três campos opcionais e independentes entre si (o subgrupo não depende do grupo), em listas como Cor e Tamanho, com filtros na tela Produtos e nos relatórios.
- Migração 10 (`_migracao_010_grupo_subgrupo_e_colecao`), aditiva: colunas `grupo`, `subgrupo` e `colecao` em `produtos` e as listas `grupos`, `subgrupos` e `colecoes`, vazias. Como na cor e no tamanho, o produto guarda o texto.
- `opcao_produto.py`: `Grupo`, `Subgrupo` e `Colecao` reaproveitam `OpcaoProduto` (mesmas regras de inclusão e exclusão); `CLASSIFICACOES` define a ordem nas telas e nos filtros. Novo atributo `PLURAL`, porque o nome da tabela não tem acento ("colecoes").
- Cadastro: Grupo e Subgrupo numa linha, Coleção e Fornecedor na outra; o cadastro em lote repete os valores. Com a linha a mais, a janela de edição passaria de 633 para 693 px e não caberia em 1080p a 150%; Custo e Markup ficaram lado a lado e a altura voltou à anterior. A largura mínima do produto novo foi de 450 para 500 px.
- Tela Produtos: segunda linha na barra de filtros (a primeira já está no limite em 150%). Cada filtro só aparece se algum produto carregado tem o campo preenchido.
- Relatório de produtos: os mesmos filtros no diálogo, e o valor escolhido aparece no quadro Filtros do PDF. Os demais relatórios listam documentos, e não produtos, e não receberam o filtro.
- Testes: `test_classificacao_produtos.py` (8); `test_ean.py` e o teste da migração 4 passaram a fixar o esquema que verificam. Suíte: 1392 aprovados, 3 ignorados. Cópia isolada do banco real (654 produtos): do esquema 9 para o 10, todos os dados anteriores idênticos.

### Atalhos com o nome Pluma

- Pedido do usuário: o instalador criava os atalhos (área de trabalho, menu Iniciar e `sistema\`) como `MainERP.lnk`. `criar_atalhos.ps1` passou a criar `Pluma.lnk`.
- Sem limpeza, quem reinstalasse ficaria com dois atalhos. O script remove o `MainERP.lnk` da mesma pasta somente se os argumentos dele forem o mesmo launcher (comparação sem diferenciar maiúsculas); atalhos com esse nome que abrem outro programa, como o do antigo executável PyInstaller, são mantidos.
- O identificador do Windows (`OTCTecnology.MainERP`) não mudou, para não separar o programa fixado na barra de tarefas nem o agrupamento das janelas. A pasta `%LOCALAPPDATA%\MainERP` e os demais identificadores técnicos continuam com `MainERP`.
- Só vale para quem executar o instalador atualizado: atualizações automáticas não recriam atalhos. `docs/instalacao_e_atualizacao.md` atualizado.
- Teste do atalho real (`test_windows_shortcut_has_identity_icon_and_launcher`) passou a conferir `Pluma.lnk` e a remoção do atalho antigo do mesmo launcher, com a preservação do que abre outro programa (falharia com o script anterior, que recriava o `MainERP.lnk`).

### Avisos do Pylance e do Ruff no launcher e no relatório de produtos

- `instalador/launcher.pyw` tinha 6 erros do Pylance e 6 avisos S110 (`try`/`except`/`pass`) que só aparecem com o arquivo aberto no editor: o `ruff check .` lê apenas arquivos `.py`, então o launcher não passa pelo Ruff do projeto nem do CI.
- Pylance: `_desenhar_progresso` sai se o canvas e os itens ainda não existem; `mostrar` usa a janela por variável local depois de `_criar`; a leitura da saída do `pip` usa `processo.stdout or ()`. Os três casos só estreitam o tipo, sem mudar o fluxo.
- S110: os seis pontos (eco do log no console, caixa de mensagem já registrada no log, fechamento da janela e as três funções de progresso, chamadas muitas vezes durante a atualização) passaram a `contextlib.suppress(Exception)`, com o motivo em comentário. Mesmo comportamento: a falha continua sem interromper a atualização e sem encher o log.
- `print_produto.py`: `LinhaProduto.codigo` é `int` e `Produto.id` é `int | None`; o gerador filtra `produto.id is not None` (produtos lidos do banco sempre têm id), sem mudar o relatório.
- O launcher é fixo nas instalações: a mudança só chega aos clientes pelo instalador. Validação: Ruff no launcher, Pyright `basic` (3.10) sem erros nos dois arquivos e 137 testes do launcher, da atualização e do relatório de produtos aprovados.

### Configurações: página única com índice e busca

- Pedido do usuário: a tela Configurações precisa de outra organização, porque recebe cada vez mais opções. Três protótipos com os cartões reais, nos dois temas: (A) lista lateral com uma página por categoria, (B) abas e (C) página única com índice e busca. Escolhidas a C e a divisão em cinco seções: Empresa (empresa e logo), Produtos e estoque (produtos, estoque e preços; o cartão Produtos veio do PR #93 e entrou na seção ao atualizar a branch), Clientes e vendas (clientes e devoluções), Aparência e Backup.
- `config_view.py`: as duas colunas deram lugar a uma coluna com no máximo 880 px (linhas de ajuda muito longas em telas largas), com títulos `config-section-title` (QSS que já existia). As seções são declaradas em `initUI` por `_adicionar_secao(título, ícone, *cartões)`; um cartão novo entra só nessa chamada. Os métodos `_criar_cartao_*`, o estado salvo e a barra de salvar não mudaram.
- Índice (`QListWidget`): largura medida pelo nome mais longo, igual à do campo de busca, e altura dos itens pela fonte, para caber em 125% e 150%. Clicar rola até o título da seção; a rolagem marca a seção que está no topo (no fim da página, a última). A flag `_sincronizando` evita que um lado corrija o outro.
- Busca: compara as palavras com o texto dos rótulos e botões do cartão e com o nome da seção, sem acentos nem maiúsculas (`chave_alfabetica`, já usada na ordenação). Mostra só os cartões com todas as palavras; seção sem cartões some do índice; sem resultado, mostra "Nenhuma configuração encontrada.". Esconder um cartão não muda os campos, então as alterações nele continuam valendo ao salvar.
- Testes novos em `tests/test_config_view.py`: ordem das seções e largura do índice, rolagem nos dois sentidos, busca (com acento, maiúsculas, duas palavras e nome da seção), cartões da mesma seção separados, sem resultado e limpar, e salvar alteração de cartão escondido. Os testes da tela passaram também com `QT_SCALE_FACTOR` 1,25 e 1,5.

### Cor e tamanho obrigatórios por configuração

- Pedido do usuário: obrigatoriedade de Cor e Tamanho opcional, configurada em Configurações. Padrão: os dois exigidos, como antes (preserva o comportamento de quem já usa).
- `Config.CAMPOS_OBRIGATORIOS_PRODUTO` e `obter_/salvar_campos_obrigatorios_produto` (`products.required_fields`); a leitura e a gravação dos campos obrigatórios de cliente e de produto passaram a usar os mesmos auxiliares (`_obter_campos_obrigatorios`, `_salvar_campos_obrigatorios`). Valor inválido no arquivo volta ao padrão de cada cadastro.
- `Produto.campos_obrigatorios` e `Produto.conferir_obrigatorios` (`DadoInvalido` com o campo). A conferência é feita pelo cadastro, não em `salvar`: a venda grava o produto e não deve ser barrada por um produto antigo sem cor ou tamanho.
- Cadastro: rótulos "Cor*:" e "Tamanho*:" só quando exigidos; o aviso volta o foco ao campo. As verificações fixas de cor e tamanho saíram do diálogo.
- Configurações: novo quadro Produtos, acima de Estoque, que também vai receber os cadastros auxiliares. Ícone novo `tag.svg` (Lucide, mesma licença dos demais), incluído em `ICONES` de `instalador/criar_release.py` com autorização do usuário.
- Testes: `test_produto_obrigatorios.py` (12) e `test_campos_obrigatorios_de_produtos` em `test_config_view.py`; a mensagem esperada em `test_cores_tamanhos.py` foi atualizada. Suíte: 1373 aprovados, 3 ignorados.

### EAN automático e único (Produtos e estoque, item 1)

- Decisões do usuário: EAN-13 interno `2` + código com 11 dígitos + dígito verificador; EAN digitado só com 13 dígitos e DV válido; apagar restaura o automático; único; produtos existentes recebem o automático na atualização.
- `mainerp/domain/utils/ean.py` (novo): `digito_verificador`, `ean_interno`, `normalizar_ean`, `ean13_valido` e `validar_ean`. EAN digitado que começa com 2 é recusado, exceto o automático do próprio produto: sem essa reserva, um EAN digitado poderia coincidir com o automático de um produto cadastrado depois.
- `Produto.salvar`: `_conferir_ea` só confere o EAN quando ele muda (venda, inativar e reativar gravam o produto e não são barrados por EAN antigo fora do padrão) e recusa EAN de outro produto com `DadoInvalido("ea")`. A inclusão e o EAN automático, que depende do código gerado, ficam na mesma transação; `IntegrityError` do índice vira a mesma recusa.
- Migração 9 (`_migracao_009_ean_dos_produtos`): EAN interno para produtos sem EAN, com EAN repetido ou na faixa do 2 (que não seja o próprio automático); os demais são mantidos sem espaços, mesmo fora do padrão. Índice único parcial `idx_produtos_ea_unico` (ignora nulo e vazio). Banco passa ao esquema 9.
- Cadastro: aviso "Em branco: gerado ao salvar", foco no EAN quando ele é recusado e o cadastro em lote deixa de copiar o EAN do produto anterior.
- Removido o aviso "EAN em mais de um produto" da entrada rápida: o índice único torna o caso impossível. O teste da migração 8 passou a parar no esquema 8 (`DatabaseEsquema8`).
- Testes: `test_ean.py` (19) com regras, modelo, migração e cadastro. Suíte: 1360 aprovados, 3 ignorados. Pyright basic: o único erro, em `print_produto.py`, já existe na `main` (corrigido no PR #88).
- Cópia do banco real (esquema 4): migrada pela `main` (esquema 8) e por esta versão (esquema 9), todas as tabelas idênticas exceto `produtos.ea`; os 654 produtos receberam o EAN automático (`2000000000015` a `2000000006543`), todos válidos e únicos; integridade e chaves estrangeiras OK.

### ROADMAP reorganizado

- Pedido do usuário: limpar o ROADMAP e reorganizar as tarefas. As Fases A, B, C1 a C3 e D estavam concluídas e ocupavam a maior parte do arquivo; os 102 itens marcados (com os subitens) saíram da lista e viraram um resumo por fase em "Concluído", com as decisões mantidas no DEVLOG (nova regra de trabalho).
- Os 24 itens pendentes foram mantidos com o mesmo texto e as mesmas prioridades, na ordem de execução (I → C4 → E restante → H restante → G, com a F transversal), conferidos um a um contra a versão anterior. A ordem sugerida antiga ainda começava pela Fase B, já concluída.
- Dois itens da Fase F foram atualizados com medições de 2026-12-06: 125 `except Exception` em `mainerp/` (o texto dizia 131) e a lista de arquivos acima de 750 linhas (`print_venda.py`, com 343 linhas após a C3, saiu; entraram `config_view`, `database`, `cliente_view`, `pedido_view` e `restore_backup_dialog`).
- As observações da Fase I passaram para dentro da própria fase; as decisões gerais (Qt Widgets, SQLite e ReportLab) ficaram em "Decisões de planejamento".
- Novo bloco "Produtos e estoque" na Fase H, com as decisões do usuário: EAN-13 automático e único (`2` + código + dígito verificador, gerado também para os produtos existentes), grupo, subgrupo e coleção independentes e opcionais, cadastros auxiliares com renomear, movimentações de estoque (EP, SV, EV, ED, EM/SM, EC/SC) com ajuste por quantidade e motivo, preço promocional com datas opcionais e até 5 fotos em `dados/fotos`. O item de auditoria deixou de incluir o estoque (fica com as movimentações); tela de inventário, etiquetas e outros usos das fotos ficaram para depois. Ordem entre os itens e posição frente às fases I, C4 e E ainda por decidir.

### Publicação da release 0.17.0

- PR #90 integrado (`d907323`); tag anotada `v0.17.0` criada sobre esse commit. O workflow Release passou em todos os passos e publicou a 0.17.0 como `latest`.
- Conferência: `conferir_release` local e o workflow "Conferir release" executado manualmente aprovaram a `latest` v0.17.0.
- Atualização online: instalação isolada da 0.16.0 (`git archive v0.16.0`, Python 3.15, `MAINERP_DATA` de teste) com cópia do banco real de 2026-12-01 (esquema 4; o backup de 2026-12-06 usado na comparação não estava mais disponível). O launcher baixou, verificou e instalou a 0.17.0; aberta pelo launcher, criou `.ok`, `pre_migracao_v4_para_v8` e o backup automático; banco no esquema 8 com integridade e chaves estrangeiras OK, mesmo número de linhas, nenhum erro no log; `sistema\icon.ico` trocado pelo ícone novo.
- Instalação nova pelo instalador publicado: `MainERP-Instalador-0.17.0.pyz` baixado da release (SHA-256 igual ao `instalador.sha256`), executado em pasta isolada sobre o banco já migrado. Instalou o launcher novo (idêntico ao da tag) e a 0.17.0; aberta por ele, criou `.ok`, sem erros no log, e o banco ficou idêntico. As pastas dos testes, com as cópias dos dados, foram apagadas.

### Preparação da release 0.17.0

- Versão 0.17.0 (MINOR): PRs #79 a #87 desde a 0.16.0 — telas de abertura e janela de atualização novas, venda e conversão de condicional numa única transação, padronização visual, de botões e de colunas, diálogos de venda, condicional e pedido com entrada por EAN, "Alterar qtde" e modo Retirar, setas nas tabelas, ícone novo. Sem migração: o banco continua no esquema 8, e a 0.16.0 continua abrindo o banco (o rollback do launcher segue possível).
- O launcher mudou (janela de espera com gradiente, PR #79); instalações existentes só recebem o launcher novo executando o instalador, como diz o CHANGELOG. O ícone novo chega pela atualização: ao abrir, o aplicativo troca só o `sistema\icon.ico` da própria instalação.
- CHANGELOG: o `[Unreleased]` tinha categorias repetidas (dois "Alterado", dois "Corrigido" e "Adicionado" depois de "Corrigido"); os 19 itens foram reagrupados, sem mudar o texto, em Adicionado (4), Alterado (12) e Corrigido (3), e a seção virou `[0.17.0] - 2026-12-06`. A extração das notas no formato do workflow retornou 19 itens.
- Comparação de dados com o backup real de 2026-12-06 (esquema 8; 170 clientes, 351 vendas, 642 produtos, 493 parcelas): uma cópia aberta pelo código da 0.16.0 e outra pelo da `main`, com leitura pelos modelos de clientes, fornecedores, produtos, vendas, condicionais, parcelas, pedidos e devoluções e regravação de todos os cadastros sem mudanças. As duas versões deram resultados idênticos (abertura, leituras e banco regravado), sem recusas, com integridade e chaves estrangeiras OK; ao regravar, só `empresa` e `fornecedores` mudam, nas duas versões (normalização de CNPJ e telefone da 0.16.0). As cópias foram apagadas.
- Validação: Ruff; `criar_release.py --verificar-tag v0.17.0` válida; `verificar_release`: v0.17.0 superior à `latest` v0.16.0; pytest completo, 1344 aprovados e 1 ignorado; pacote local conferido por `conferir_pacote` (164 arquivos do aplicativo).

### Kit de identidade e novo ícone

- Pedido do usuário: criar os materiais visuais da marca numa pasta do projeto e escolher um novo ícone. Seis propostas de ícone (folha comparativa em 192 px e na barra de tarefas clara e escura em 48 a 16 px); escolhida a A, pluma clara no ladrilho azul-escuro da tela de abertura. O `icon.ico` anterior tinha só 48 px.
- Pasta `marca/` (escolha do usuário) com `gerar_marca.py`, que gera 44 arquivos: `icone/` (SVG, PNG de 16 a 1024 e `icon.ico` com 9 tamanhos, cada um renderizado no próprio tamanho e gravado pelo Pillow com `append_images`), `simbolo/`, `logotipo/` (horizontal e vertical, claro, escuro e mono), `banners/` (GitHub, README, instalador e redes) e `papelaria/` (assinatura em PNG e HTML, cabeçalho e rodapé A4, cartão digital). Guia em `marca/README.md`.
- O gerador lê as cores de `ABERTURA`/`CLARO` e reaproveita `SIMBOLO_SVG` de `splash_pluma.py`, para não haver cópia do desenho. Texto dos logotipos e banners em Source Sans 3 (OFL, já no projeto) convertido em contorno (`QPainterPath.addText`); a Segoe UI não foi usada porque a licença não permite redistribuir os contornos.
- Papelaria com campos entre colchetes; o único contato preenchido é o e-mail de suporte que o aplicativo já mostra. A `QGuiApplication` precisa ficar referenciada até o fim (apagá-la derrubava o processo ao carregar a fonte).
- `icon.ico` da raiz substituído pelo novo. O instalador copia o ícone para `sistema\icon.ico` só na instalação: a janela e a barra de tarefas mudam com a atualização (o aplicativo lê o ícone da release). Para os atalhos, a pedido do usuário ("forçar o sistema a aplicar novos ícones quando trocados"), `mainerp/core/icone_instalado.py`: ao abrir (depois da checagem de instância única), `sincronizar_icone_instalado` compara o `icon.ico` da release com `sistema\icon.ico` e, se diferente, grava um temporário e faz `os.replace`, depois chama `SHChangeNotify(SHCNE_ASSOCCHANGED)` para o Explorer recarregar os ícones. Só age na estrutura instalada (`sistema\releases\<versão>` com `launcher.pyw`); falhas vão para o log e não impedem a abertura. Ficou no aplicativo, e não no launcher, porque o launcher só é copiado pelo instalador e não chegaria às instalações existentes; nenhum código do instalador ou do launcher mudou. Num rollback, o ícone volta ao da versão em uso. Testes em `tests/test_icone_instalado.py`.
- `marca/` não entra no pacote (`criar_release.py` lista os arquivos da raiz explicitamente).

### Anel de foco da opção marcada no tema escuro

- Relato do usuário: na forma de pagamento, as opções marcadas ficavam com borda branca. Era o anel de foco de `indicator:checked:focus`, que usava `text_primary` (escolhido porque no tema claro o azul de foco é igual ao preenchimento); no escuro, `text_primary` é quase branco.
- `_anel_marcado` (`styles.py`): usa `focus` quando difere do acento (escuro, `#87BDF5` sobre `#2B6CB0`) e `text_primary` só quando são iguais (claro). Vale para opções e caixas de marcação.
- Teste: `test_opcao_marcada_com_foco_nao_tem_anel_branco` (falha com o QSS anterior no tema escuro).

### Setas do campo de busca movem a tabela

- Pedido do usuário: além da rolagem do mouse, as setas devem navegar nas tabelas (produtos, clientes). Sonda numa cópia isolada do banco: com o foco na tabela as setas já funcionavam, mas os diálogos de seleção abrem com o foco na busca, e as listagens ficam nela depois do Ctrl+F ou do clique; ali ↑/↓ não faziam nada.
- `ligar_setas_a_tabela` (`listagem_modelo.py`): filtro de eventos no campo que repassa ↑, ↓, PageUp e PageDown sem modificadores para a tabela (`QApplication.sendEvent` de uma cópia do evento), mantendo o foco no campo; ←/→, Home e End seguem no texto. Ligado em `configurar_modelo` (todas as listagens) e nos três diálogos de seleção.
- Teste: `test_setas_na_busca_movem_a_selecao_da_tabela` (`tests/test_dialogos_selecao.py`).

## 2026-12-05

### Diálogos de venda, condicional e pedido

- Protótipos (janela real, dois temas, 1280 e 1366) aprovados pelo usuário com os ajustes dele: janelas maximizadas, lupa logo após o código e nome/documento em seguida, Retirar que tira a Qtde e mantém o modo, código inválido avisa e não seleciona. Feito em etapas na branch `feat/dialogos-movimento`, um commit por etapa.
- `refactor`: `BotaoCampo` saiu de `produto_dialog.py` para `formulario.py`; `_atualizar_icone_botao` virou `aplicar_icone_botao` e `_ligar_acao_padrao` virou `ligar_acao_padrao` (`listagem_modelo.py`), reaproveitados pelos diálogos.
- Etapas 1 e 2: `movimento_comum.py` monta a linha do cliente/fornecedor (`criar_linha_pessoa`, `buscar_por_codigo` com aviso de inválido, inexistente ou inativo), a barra dos itens e o rodapé (objeto `resumo_financeiro`). `maximizar` substitui `DialogSizeMixin` e o centramento no `showEvent`. `definir_cliente` público no diálogo de venda (usado na conversão da condicional) no lugar de atribuir atributos de fora.
- Etapa 3: `venda_dialog_entry.py` e `condicional_dialog_entry.py` eram cópias quase idênticas; o fluxo foi para `entrada_rapida.py` (`EntradaRapidaMixin`, com os pontos de ajuste `_valor_sugerido`, `_aviso_produto`, `_incluir_item_rapido`, `_confirmar_aumento`, e `EntradaRapidaSaidaMixin` para venda e condicional) e o pedido passou a usá-lo. `Produto.buscar_por_ea` (somente leitura, sem mudança no banco); texto com 8 dígitos ou mais é EAN, abaixo disso é o código. EAN repetido em produtos ativos pede o código. A consulta de produtos (`_CONSULTA`, `_de_linha`, `_consultar`) passou a ser compartilhada por `buscar_todos`, `buscar_por_id` e `buscar_por_ea`.
- Mudança de comportamento: produto inativo não entra mais pela entrada rápida (antes entrava pelo código). Os avisos "sem preço" e "sem estoque" só colorem a informação, como antes não impediam a digitação do preço nem, com estoque negativo permitido, a inclusão.
- A pedido do usuário, ao lado da entrada rápida fica só a descrição (nome, cor e tamanho), sem preço, custo, disponível ou estoque. Os diálogos abrem no código do cliente (venda e condicional) e a escolha pela lupa leva ao campo seguinte, como o Enter.
- Etapa 4: `_alterar_quantidade` no mixin, ligado ao botão, ao Enter e ao duplo clique; o aumento passa por `confirmar_estoque` com `_reserva_ignorada` (condicional de origem na venda, a própria na edição da condicional). Retirar em `condicional_dialog_entry.py`: botões `segmento` num `QButtonGroup`, propriedade `modo="retirar"` na barra e no segmento (QSS novo em `styles.py`), preço oculto, Enter na quantidade tira as peças.
- Testes: `tests/test_dialogos_movimento.py` (maximizado, código do cliente/fornecedor com avisos, Tab do código à devolução, foco inicial) e `tests/test_entrada_rapida.py` (código e EAN com banco temporário, avisos, inclusão em venda e pedido, alterar quantidade com estoque, Enter na tabela, Retirar); `test_resumo_financeiro.py` passou a procurar o rodapé pelo nome, e `test_dialogos_tela_windows.py` confere a área interna dos diálogos maximizados (a moldura do Windows tem bordas invisíveis fora da área útil).

### Cadastro de cliente: sem caixa de situação e abas em ficha

- Pedido do usuário: remover a caixa "Cliente ativo" e melhorar as abas Parcelas/Vales. A situação segue o padrão já adotado no fornecedor: `ClienteDialog.get_data` não altera `ativo` (preservado ao salvar) e `accept` deixou de tratar o campo `ativo` (o mapa de campos usa `.get`, para não falhar com um campo sem controle no formulário). A Observação passou de altura máxima 80 para mínima 80 e ocupa o quadro.
- Abas: a barra de abas e as páginas herdavam o fundo da janela (`QWidget` genérico) e formavam uma faixa escura dentro do quadro "Em aberto"; o painel tinha margem de 4 px. Protótipos com a janela real (sublinhado, ficha e segmentado) nos dois temas; o usuário escolheu ficha. `_estilo_tabs`: aba ativa em `surface`, borda superior de 2 px em `focus`, borda inferior na cor do conteúdo e `top: -1px` no painel; inativas em `surface_alt` com borda completa; `QTabBar` e as páginas (`QTabWidget > QStackedWidget`) transparentes; sem margem no painel e sem fundo no hover. Vale para as abas da janela Sobre (único outro `QTabWidget`).
- Testes: `test_dialogo_do_cliente_preserva_a_situacao` substitui `test_dialogo_do_cliente_remarca_ativo` (ativo e inativo, com condicional pendente); `test_enter_fora_dos_campos_nao_salva` foi removido, porque usava a caixa, e o formulário não tem mais controle fora da sequência do Enter (como no fornecedor); `test_aba_ativa_em_ficha_se_liga_ao_conteudo` (dois temas) em `tests/test_estados_visuais.py`.

### Navegação por teclado nas listagens e diálogos principais

- Auditoria com teclas reais (`QTest`) numa cópia isolada do banco, nas 9 telas e 9 diálogos principais: foco inicial, ordem do Tab, atalhos duplicados e Esc. Sem atalhos duplicados; Esc fecha todos os diálogos; Enter nos diálogos de seleção já selecionava.
- Problemas: (1) ao abrir uma listagem pela barra lateral o foco ficava no botão da navegação, e os atalhos da tela (contexto `WidgetWithChildrenShortcut`) não disparavam; (2) o Tab ficava preso nas grades (`tabKeyNavigation` ligado por padrão) e nos `QTextEdit` de Observação (inseria tabulação); (3) Enter e duplo clique não faziam nada nas listagens; (4) os diálogos de seleção usavam só F1 para cadastrar, diferente do Ctrl+N das listagens.
- Decisões do usuário (as recomendações): foco na grade ao abrir a tela; Tab sai da grade e da Observação; Enter e duplo clique acionam a ação principal; Ctrl+N também nos diálogos de seleção. Atalhos Ctrl+1 a Ctrl+9 para trocar de tela não foram adotados.
- `configurar_modelo` põe a grade como `focusProxy` da tela e ganhou `acao_padrao`: `_ligar_acao_padrao` liga `doubleClicked` e atalhos Return/Enter em contexto `WidgetShortcut` (não interferem nos campos de filtro) ao `click()` do botão, só com linha selecionada e botão habilitado; assim valem as mesmas validações do botão. Editar em Clientes, Fornecedores, Produtos, Pedidos e Condicionais; Receber em Recebimentos. `_selecionar_aba` (`main_window.py`) foca a tela quando ela tem `focusProxy`.
- `configurar_interacao_listagem` (`tabela.py`) e as grades dos diálogos de venda, condicional, pedido e seleção passam a `setTabKeyNavigation(False)`; os `QTextEdit` de Observação de clientes, fornecedores e do diálogo de observação, a `setTabChangesFocus(True)` (a devolução já usava).
- Diálogos de seleção: `keyPressEvent` aceita `QKeySequence.StandardKey.New` além de F1; rótulo "Ctrl+N ou F1 - Novo …".
- Não alterados: o diálogo de pedido abre com o foco na grade de itens vazia, e no de condicional o campo de devolução prevista é o último do Tab.
- Testes: `tests/test_navegacao_teclado.py` (grades e Observação nos 9 diálogos; Tab real na Observação), `test_enter_e_duplo_clique_acionam_a_acao_padrao`, Enter em Clientes em `test_clientes_habilitam_acoes_e_alternam_ativacao`, Ctrl+N em `test_ctrl_n_e_f1_cadastram_e_outras_teclas_seguem_para_o_dialogo` e foco na grade e Tab nas 8 listagens reais em `test_modelo_listagens`.

### Contraste dos estados visíveis

- Medição dos pares de cada estado nos dois temas e capturas com o tema aplicado (Tab real, desativados, seleção, abas). Texto em todos os estados já tinha 4,5:1 ou mais; foco de campos e da navegação, de 5:1 a 9:1.
- Problemas: (1) nenhum botão mostrava foco do teclado (sem regra `:focus` e a borda do QSS suprime o contorno do Fusion); caixas e opções com foco fraco (1,98:1 contra a borda normal); (2) campos e listas desativados com a borda e o texto dos ativos (o fundo comum, `surface_alt`, é igual a `surface_disabled` nos dois temas); (3) no escuro, caixa marcada e sublinhado da aba em `accent` com 2,71:1; (4) linha selecionada com 1,31:1 (claro) e 1,69:1 (escuro) contra a linha comum. Hover sutil (1,15:1) aceito.
- Decisões do usuário (as recomendações): anel de 2 px em `focus` nos botões (`text_primary` no primário), com `padding: 3px 11px` para manter o tamanho; caixas e opções com borda de 2 px e miolo de 14 px (o indicador continua com 18 px); `:disabled` em `QLineEdit`, `QTextEdit`, `QSpinBox`, `QDoubleSpinBox` e `QComboBox`; borda da caixa marcada e sublinhado da aba em `focus` (no claro é a mesma cor de `accent`); linha selecionada com borda de 1 px em `focus` em cima e embaixo.
- A navegação lateral vem antes dos botões no QSS e a regra genérica `QPushButton:focus` sobrescrevia o preenchimento e a borda esquerda dela; `nav-button:focus` repõe esses valores e `nav-button:checked:focus` mantém o indicador.
- O seletor `QCheckBox:focus::indicator:checked` fazia o Qt aplicar a borda ao widget inteiro; o certo é `QCheckBox::indicator:checked:focus`.
- Como o QSS do Qt não distingue foco de teclado e de mouse, o anel aparecia no último botão clicado. Por decisão do usuário, `_preparar_acao` (`listagem_modelo.py`) põe os botões da barra de ações em `TabFocus`: o clique não tira o foco da grade e o Tab ainda chega neles. Diálogos inalterados (o botão padrão abre com o anel, como no Windows).
- Testes: `test_contraste_dos_estados_que_nao_sao_texto` (3:1), `tests/test_estados_visuais.py` (anel e tamanho dos botões, tamanho do indicador da caixa, borda e fundo do campo desativado, borda da linha selecionada; 12 dos 14 falham com o QSS anterior) e `test_clique_na_barra_nao_tira_o_foco_da_grade`. `test_controles_retos_e_interacoes_com_fusion` mede a borda do botão sem foco (ele abre focado) e confere o anel.

### Classes semânticas da restauração e das ações destrutivas

- Levantamento: Excluir, Cancelar pedido e Inativar nas listagens e Excluir nas opções de produto já eram `danger`. Fora do padrão: "Restaurar…" de Configurações em `warning` (amarelo), embora só abra a janela, enquanto "Restaurar este backup", que substitui os dados, é `danger`; era o único botão `warning` desde o F10 neutro; "Remover" o logotipo em `danger`, sendo reversível na hora.
- Decisão do usuário (as quatro sugestões): "Restaurar…" e "Remover" logotipo passam a `secondary` (ícone em `text_primary`); "Restaurar este backup" segue `danger`; removidos a regra `QPushButton[class="warning"]` do QSS, `CoresPaleta.warning`/`warning_border` e a entrada `warning` do mapa de cor dos ícones em `listagem_modelo.py`; os tokens `warning_*` continuam nas faixas e avisos. Regra 5 de `docs/identidade_visual.md` reescrita.
- O rótulo "Modificações não salvas" (venda, condicional, pedido) tinha a classe `warning`, mas só o seletor de botão existia, então nunca teve cor; `test_toda_classe_visual_usada_tem_estilo` passava pelo texto do seletor de botão. Por decisão do usuário, ganhou `QLabel[class="warning"]` com `warning_text`.
- `test_config_view` passa a exigir `secondary` nos dois botões.

### Padronização das colunas das tabelas

- Levantamento de 15 tabelas da interface e 11 PDFs. Código, Descrição, Cor e Tamanho já eram as primeiras colunas, nessa ordem, em todas as tabelas de produtos. Divergiam: quantidade (Qtd, Qtde, Quant.), preço (Preço, Valor de Compra, Preço unitário, Preço Custo/Venda, Custo/Venda, Custo R$), total da linha (Subtotal ou Total), ID × Nº, Status × Situação, a ordem Cliente/Data, maiúsculas e "Email".
- Decisões do usuário (as quatro recomendações): itens com Referência (onde existe), Qtde, Preço unit./Custo unit., Total; "Código" nos cadastros e "Nº" nos movimentos; "Situação" em tudo; movimentos começam por Nº, Data, Cliente. Padrão registrado em `docs/identidade_visual.md`.
- Telas: Vendas, Condicionais e Pedidos trocaram Cliente/Fornecedor com Data (a coluna elástica passou para o índice 2; `venda_view` lê o cliente da coluna 2 ao abrir a devolução). Recebimentos: Nº, Vencimento, Cliente, Venda, Parcela, Valor, Situação, Pagamento. Devoluções: Cliente antes de Venda. Diálogos de venda, condicional e pedido: Qtde passou para a coluna 5 e o preço para a 6, com os valores à direita (estavam centralizados ou à esquerda). Filtros "Status:" → "Situação:". A busca F3 de Produtos e Selecionar Produto passou a "Código", como em Clientes e Fornecedores. A ordenação do relatório de produtos usa "Código" e "Descrição" (as chaves internas não mudaram).
- PDFs: "Preço unit." em venda e condicional; pedido com "Referência", "Custo unit." e "Total"; produtos com "Preço de custo" e "Preço de venda" (cabem em uma linha); condicionais com "Total"; devoluções com Cliente antes de Venda; recebimentos começando por Vencimento e Cliente.
- Conferência: cabeçalhos das listagens capturados em 1280 × 672 (área de 150%), todos cabem; PDFs de produtos e pedido gerados com cópia do banco em `MAINERP_DATA` isolado (original conferido por SHA-256). Testes de colunas atualizados; suíte 1276 aprovados, 3 ignorados. Uma rodada com testes falhando terminou em violação de acesso no coletor de lixo (janelas dos testes que falharam não foram fechadas); some com os testes passando.

### Remoção das cores indicativas das tabelas

- Levantamento das células coloridas por código (`setForeground`, `setBackground`, negrito): Pedidos (status pendente/recebido/cancelado e desconto em vermelho), Recebimentos (status pago/aberto e vencimento atrasado em vermelho e negrito), Condicionais (linha inteira laranja na devolvida, verde na convertida e previsão atrasada em vermelho e negrito) e os inativos de Clientes, Fornecedores e Produtos.
- Em Condicionais e no atraso, a cor era o único sinal. Decisão do usuário: manter o vermelho só nos cadastros inativos; Condicionais ganha a coluna Status (entre Prev. Devolução e Itens, 90 px), com "Vencida" para a ativa atrasada; em Recebimentos, a duplicata aberta e vencida mostra "Vencido" no status. Os filtros por status não mudaram (usam o dado do banco), nem o botão Receber.
- `texto_status_condicional` (`condicional_view_filters.py`) substitui `_aplicar_estilo_linha`; `_vencida` (`recebimento_view_filters.py`) concentra a comparação do vencimento.
- Removidas de `styles.py` as regras `QTableWidgetItem[class=...]` (inativo, pendente, concluido, novo) e `QTableWidget::item[class="inativo"]:hover`: o QSS não alcança itens de tabela e nenhum código definia essas classes, então nunca tiveram efeito.
- Mantido o negrito da quantidade a devolver no diálogo de devolução: marca o que o usuário digitou, não um estado.
- Teste novo `test_tabelas_sem_cores.py` (texto do status, ausência de cor, fundo e negrito em Condicionais, Recebimentos e Pedidos); `test_outras_listagens` com a coluna nova.

### Padronização dos botões dos diálogos

- Levantamento: cinco diálogos com OK/Cancelar sem classes (seleções de cliente, fornecedor e produto, forma de pagamento, frete e desconto do pedido), ordem invertida em relatórios, buscas, Restaurar backup, Observação e Configurações, "OK" em uns e verbo em outros, classe `success` sem uso e F10 em `warning`.
- Decisão do usuário (as quatro recomendações): confirmar `primary` em todos, "Confirmar | Cancelar" como no Windows, verbo da ação no confirmar e F10 neutro.
- `configurar_botoes_formulario` ganhou `texto` (verbo do confirmar) e passa a escrever "Cancelar" no botão de cancelar, sem depender da tradução do Qt; aplicado aos cinco diálogos sem classes e usado no lugar dos `setText` soltos de Produto e Devolução. Cliente e Fornecedor: "Salvar"; Recebimento: "Receber"; seleções: "Selecionar"; pagamento: "Confirmar"; frete e desconto: "Aplicar".
- Ordem invertida para "confirmar | Cancelar" nos filtros dos três relatórios, na busca específica (Cancelar ganhou `secondary`), em Observação, em Restaurar backup (o restaurar continua `danger`) e na barra de Configurações ("Salvar alterações | Descartar"); onde a ordem de criação diferia, `setTabOrder` mantém o Tab da esquerda para a direita.
- F10 de Venda, Condicional e Pedido: `warning` → `secondary`.
- Removidos a classe `success` do QSS, `CoresPaleta.success`/`success_border`, o token `button_success_bg` (e o par no teste de contraste) e a entrada `success` do mapa de cor dos ícones em `listagem_modelo.py`; nenhum botão usava.
- Teste novo `test_botoes_dialogos.py` (17): classe, texto e posição do confirmar em 14 diálogos e F10 neutro. Suíte: 1268 aprovados, 3 ignorados; Ruff e Pyright (basic) limpos. Capturas dos rodapés conferidas nos dois temas.

### Validação visual das telas e correções de padronização

- Captura de todas as telas e diálogos alcançáveis nos dois temas, em Windows a 100%, com cópia do banco real em `MAINERP_DATA` isolado (o original conferido por SHA-256 antes e depois). Itens fora do padrão corrigidos e sugestões aprovadas pelo usuário aplicadas.
- Lista suspensa: o Fusion desenhava a seta com relevo. Novos `seta-lista-claro.svg` e `seta-lista-escuro.svg` (chevron do Lucide, traço 3, cor `text_secondary` de cada tema), escolhidos por `ConstrutorEstilos._seta_lista()` (`ICONES_SETA_LISTA` em `styles.py`) e incluídos em `ICONES` de `criar_release.py`.
- Opção única redonda: `QRadioButton::indicator` com `border-radius: 8px`, única exceção ao raio zero; marcado, `qradialgradient` com ponto `button_semantic_text` sobre `accent_primary` (e `text_disabled` sobre `surface_disabled` quando desabilitado). A regra de marcado vem depois da regra comum, que a sobrepunha. `test_tema_aplica_paleta_raio_e_estado_desabilitado` passa a exigir essa exceção e só ela.
- `formatar_moeda` com separador de milhar (R$ 2.821,90). Nenhum código converte esse texto de volta em número (a ordenação usa o valor do `UserRole`).
- Colunas de valor alinhadas à direita em Vendas, Pedidos, Produtos e Selecionar Produto.
- Resumo financeiro de Venda, Condicional e Pedido: os rótulos e valores já estavam alinhados entre si; o `addStretch` passou para antes dos blocos, levando o resumo para a direita, sob as colunas de valor.
- Configurações com margem de 12 px, como as listagens (estava 20 px e deslocava o título). Título `backup-titulo` (Restaurar backup e Backup) em `text_primary` no lugar de `accent_text`.
- Fornecedor: observação com altura mínima de 80 px no lugar da máxima de 100 px (ocupa o espaço livre). A pedido do usuário, a caixa de situação (antes "Status do fornecedor: Ativo") saiu do formulário: `get_data` não altera mais `ativo`, que é preservado ao salvar, e a inativação fica só no botão Inativar/Reativar da listagem, com as mesmas validações de pendências. `test_dialogo_do_fornecedor_remarca_ativo` virou `test_dialogo_do_fornecedor_preserva_a_situacao` (ativo e inativo); o teste de Enter fora dos campos passou a usar só o cadastro de clientes.
- Filtros dos relatórios de venda, condicional e produto: removidos o título centralizado e o separador internos (o título da janela já identifica).
- "PLUMA" → "Pluma" nos textos visíveis de `sobre_atualizacoes_dialog.py`, `restore_backup_dialog.py`, `config_view.py`, `main_window.py` (título da janela) e no aviso de launcher desatualizado em `app.py`. Mantidos `APP_NAME` (chave de instância única), comentários, launcher, instalador e PDFs.
- Rodapé: "© OTC Technology - Pluma", sem a versão, que já aparece na barra lateral.
- Visualizador de PDF: os botões só com ícone (classe `icone`: página, zoom e busca) mediam 22 × 22 px, menores que os campos e botões da barra (30 px) e abaixo do alvo de 24 px da WCAG 2.2; passam a quadrados com a altura dos botões com texto (`altura_controle_minima` + 8 de preenchimento), com teste. O `QPdfView` pinta o fundo com o papel `Dark` da paleta, que o tema não define (saía `#1E1E1E` nos dois temas). O visualizador define `Dark` com o token `border` só na própria vista, sem mudar a paleta global, que o Fusion usa em relevos.
- Testes novos: separador de milhar (`test_money.py`), cor da seta por tema (`test_barra_acoes.py`) e fundo do visualizador (`test_visualizador_pdf.py`); asserts de texto atualizados para "Pluma". Suíte: 1245 aprovados, 3 ignorados; Ruff e Pyright (basic, 3.10) limpos nos arquivos alterados. Recaptura conferida nos dois temas.
- Recaptura das 52 telas e diálogos nos dois temas com o Windows em 125% (área útil 1536 × 816 lógicos): todos os diálogos cabem na tela, sem cortes de texto nem desalinhamentos novos; ícones SVG, setas das listas e opções redondas nítidos. Nada específico da escala a corrigir.
- Recaptura com o Windows em 150% (área útil 1280 × 672 lógicos): todos os diálogos cabem, mas quatro telas ficaram apertadas e foram corrigidas; a conferência final foi com `QT_SCALE_FACTOR=1.5` (mesma área lógica) e em 100%, onde nada mudou:
  - Produtos e Selecionar Produto: as colunas fixas somavam 880 px e a Descrição ficava com cerca de 130 (nomes cortados). Novo `ajustar_coluna_principal` em `tabela.py`: a coluna principal ocupa o espaço livre com mínimo (240 px na Descrição); antes de chegar a ele, Cor e Fornecedor encolhem proporcionalmente até 120 px (`LARGURA_MINIMA_DESCRICAO`, `LARGURA_MINIMA_ENCOLHIVEL`); se ainda faltar, aparece a rolagem horizontal. Com espaço, as larguras originais voltam. Clientes, que tinha a mesma lógica sem colunas encolhíveis (`_ajustar_coluna_nome` + `eventFilter`), passou a usar o ajuste comum, sem mudança de comportamento.
  - Filtros de Produtos: a linha pedia no mínimo 1028 px numa barra de 1016 e a busca cobria a caixa "Mostrar inativos"; o mínimo da busca caiu de 170 para 140 px (o texto pede 133).
  - Configurações: `setText` deixa o cursor no fim, e o Logradouro estreito mostrava só o final do endereço; ao carregar, nome, e-mail e campos de endereço voltam o cursor ao início.
  - Resumo financeiro de Venda, Condicional e Pedido: rótulo ao lado do valor, numa linha (o quadro foi de 105 para 70 px); a tabela de itens passou de cerca de 4 para 5 a 6 linhas visíveis em 150%.
  - Testes: `test_coluna_principal_encolhe_as_flexiveis_antes_de_rolar`, `test_campos_longos_mostram_o_comeco_do_texto`, `test_resumo_financeiro.py` (três diálogos); `test_outras_listagens` e `test_coluna_cor_comporta_vinte_caracteres` passam a abrir as telas com largura folgada, onde Cor mantém 180 px. Suíte: 1251 aprovados, 3 ignorados.
  - `test_dialogos_tela_windows` falha se rodado com o Windows em 125% ou 150%: ele aplica `QT_SCALE_FACTOR` por cima da escala do sistema. Rodar com o Windows em 100%.

### Identificadores dinâmicos no SQL

- Levantamento de todo SQL montado com nome de tabela, campo ou ordenação em texto: os valores já eram parametrizados em todo o código. Os nomes vêm de constantes do código (modelos, colunas da empresa, migrações, filtros fixos da devolução); os nomes de tabela lidos de um arquivo de backup já iam entre aspas, com as aspas internas escapadas (`db_utils.py`, `restore_backup_dialog.py`).
- O único ponto que aceitava qualquer texto como tabela, campo e `ORDER BY` eram cinco funções genéricas de `DatabaseUtils` (`buscar_por_tabela`, `buscar_todos`, `buscar_com_filtros`, `buscar_paginado`, `excluir_por_id`), sem uso no aplicativo e nos testes. Por decisão do usuário, foram removidas em vez de ganhar validação; `registrar_excecao` deixou de ser importado no módulo.
- Sem mudança de comportamento; suíte 1237 aprovados, 3 ignorados.

### Atomicidade da venda e da conversão de condicional

- Análise dos fluxos (item da Fase B): `Database.transacao()` já aninha com SAVEPOINT e todos os modelos usam a mesma conexão por thread, então devolução, cancelamento e exclusão de venda, venda com vale, pedidos (criar, editar, receber), recebimento de parcelas e salvar condicional já eram atômicos. Não eram: a finalização da venda, que a tela gravava em etapas separadas (venda, cada item, cada produto via `Produto.salvar`, parcelas), e a conversão de condicional, marcada como convertida pela tela de condicionais depois da venda, em outra transação.
- Novo `Venda.registrar(itens, *, data_primeiro_vencimento, condicional_origem_id)`: abre uma transação e grava a venda (com o vale), os itens, a baixa de estoque (por `Produto.salvar`, mantendo a regra de estoque negativo), as parcelas do crediário e a conversão da condicional; qualquer falha reverte tudo e devolve `id = None` ao objeto. Produto inexistente passa a recusar a venda (antes era ignorado na baixa).
- `Condicional.encerrar_por_id` (novo, usado por `_marcar_como_encerrada`) encerra a condicional dentro da transação da venda. A tela de venda chama só `registrar`; a tela de condicionais deixou de chamar `marcar_como_convertida`.
- Removidos, com autorização do usuário, `Venda.criar_venda_completa` (sem uso no aplicativo, mesmo padrão não atômico) e, por ficarem sem uso, `VendaUtils.atualizar_estoque_produtos` e `VendaEstoqueManager.atualizar_estoque_venda`, com seus testes. `salvar_itens_venda` passa a anotar `Sequence[Mapping[str, Any]]` (só lê os itens).
- Testes: `test_venda_atomica.py` (9) registra tudo junto e força falha nos itens, no estoque, nas parcelas e na condicional, conferindo que vendas, itens, estoque, parcelas, vale e condicional ficam como antes; também pela tela. `test_pagamento_dialog.py` passa a apontar os módulos `venda` e `condicional` para o banco do teste. Suíte: 1237 aprovados, 3 ignorados.
- Cópia do banco real: a conversão da condicional 35 (6 itens, crediário em 3 parcelas) gravada pela sequência antiga da tela e por `registrar` deixou as 18 tabelas idênticas; com falha forçada nas parcelas, nada foi gravado (condicional ativa, estoque e vendas intactos).

### Telas de abertura: splash e janela de atualização com gradiente

- Opção D aprovada entre quatro protótipos: gradiente diagonal `#0A121B` → `#122A44` → `#1F4E79`, símbolo em gradiente azul ao lado do nome "Pluma" (caixa mista, a pedido), barra de 2 px com trilho sólido e parte concluída em gradiente, etapa e percentual abaixo. Aprovados também: exceção à regra "sem gradientes" só para essas duas telas, as duas iguais nos dois temas e a retirada do lema e do rodapé "© OTC Tecnology" da splash, que passa a mostrar só a versão.
- `theme_tokens.py`: novo `CoresAbertura`/`ABERTURA`. `splash_pluma.py`: `PlumaSplash` deixa de receber `cores` (só `rodape` e `fonte_familia`); `gradiente_fundo` e `_svg_abertura` novos; `pixmap_simbolo` e `pixmap_simbolo_navegacao` (Sobre e barra lateral) sem mudança. `app.py` passa `rodape=f"v{APP_VERSION}"`.
- `launcher.pyw`: só a janela mudou (constantes `COR_ABERTURA_*` e a classe `Aviso`); download, verificação, instalação e rollback intactos. O gradiente é calculado pixel a pixel em `PhotoImage.put` (`linhas_fundo`, `cor_no_gradiente`), com a mesma geometria do `QLinearGradient`; a barra é a imagem em gradiente coberta pelo trilho na parte não concluída; símbolo em PNG 34 × 36 gerado do SVG com as cores novas. A janela abre em cerca de 0,3 s.
- O percentual já era real nas duas telas (etapas concluídas na splash; bytes, arquivos e pacotes no launcher); agora a janela do launcher também o mostra.
- Instalações existentes só recebem a nova janela do launcher ao executar o instalador de novo (o launcher não se atualiza); a splash muda com a atualização normal.
- Testes: `test_splash.py` confere o gradiente e a barra nos dois temas e nas escalas 1, 1,25 e 1,5; `test_launcher_progresso.py` confere a sincronia `COR_ABERTURA_*` × `ABERTURA`, o gradiente, a interpolação e o percentual e o trilho na janela real; `test_theme_tokens.py` confere contraste ≥ 4,5:1 dos textos na metade escura do gradiente.
- Capturas da splash e da janela real do launcher conferidas no Windows a 100%.

### Inconsistências de `docs/identidade_visual.md`

- Direção visual: a Fase 4.3 aparece como origem dos tokens, e a validação, como Fase D do ROADMAP.
- "Navegação e densidade" e "Tela-modelo de listagem" passam a subseções da seção 1, mantendo a numeração das seções seguintes; o "Caminho incremental" é renumerado de 1 a 6 (pulava a etapa 4).
- Frase sobre ações desabilitadas reordenada: o exemplo "Editar só para pedido pendente" volta para junto da regra a que se refere.
- Regra 6 e tabela de botões sólidos descrevem o uso real: confirmar e salvar usam `primary`; a classe `success` existe no QSS, mas nenhum botão a usa; `button_danger_bg` não é mais usado nos botões. O uso de `success` fica para a padronização de botões da Fase D.
- Validação: a conferência visual é só em 100%; 125% e 150% ficam cobertos pelo teste de interface Windows do CI (área útil).
- Etapa de ícones: o gerador inclui só os SVGs listados em `ICONES` (`instalador/criar_release.py`); removida a referência antiga à Fase 4.2 dos PDFs.
- Só documentação; nenhum código alterado.

### Publicação da release 0.16.0

- PR #77 integrado (`c51f8d9`); tag anotada `v0.16.0` criada sobre esse commit. O workflow Release passou em todos os passos (tag na `main`, versão, `latest`, Ruff, pytest, pacotes, conferência do conteúdo, assinatura no environment `release`) e publicou a 0.16.0 como `latest`.
- Conferência: `conferir_release` local e o workflow "Conferir release" executado manualmente aprovaram a `latest` v0.16.0 (maior versão, tag na `main`, seis artefatos, SHA-256, conteúdo e assinaturas Ed25519).
- Atualização online: instalação isolada da 0.15.1 (`git archive v0.15.1`, Python 3.15, `MAINERP_DATA` de teste) com cópia do banco real no esquema 4. Ao fim do instalador, o launcher baixou, verificou e instalou a 0.16.0. Aberta pelo launcher, criou `.ok`, `pre_migracao_v4_para_v8` e o backup automático; banco no esquema 8 com integridade e chaves estrangeiras OK, mesmo número de linhas, 117 cores e 11 tamanhos, nenhum erro no log. A pasta do teste, com as cópias dos dados, foi apagada.

### Preparação da release 0.16.0

- Versão 0.16.0 (MINOR): PRs #56 a #76 desde a 0.15.1 — relatório de devoluções, vendas com devoluções, estoque negativo opcional, markup e markup mínimo, validação de CPF/CNPJ, e-mail e telefone, inativação com pendências, listas de cores e tamanhos, padrão das listas de produtos e correções. Migração 8 (cores e tamanhos): o banco passa ao esquema 8. O launcher não escolhe a 0.15.x para um banco no esquema 8 (`suporta_esquema` conta as migrações da versão), então não há volta depois da migração; a nota foi incluída em "Alterado" do CHANGELOG, como na 0.13.0 e na 0.15.0.
- CHANGELOG: `[Unreleased]` virou `[0.16.0] - 2026-12-05`; a extração das notas no formato do workflow retornou 24 itens.
- Migração em cópia do banco real (esquema 4): com o código da 0.16.0 chegou ao esquema 8 com integridade e chaves estrangeiras OK, backup `pre_migracao_v4_para_v8`, mesmo número de linhas e listas com 117 cores e 11 tamanhos. Comparada com a mesma cópia migrada pelo código da 0.15.1 (esquema 7), as 17 tabelas comuns ficaram idênticas: a migração 8 só acrescenta `cores` e `tamanhos`. As cópias foram apagadas.
- Validação: Ruff; `criar_release.py --verificar-tag v0.16.0` válida; `verificar_release`: v0.16.0 superior à `latest` v0.15.1; pytest completo com `MAINERP_DATA` isolado, 1231 aprovados e 1 ignorado; pacote local conferido por `conferir_pacote` (159 arquivos do aplicativo).

### Cores e tamanhos em listas no cadastro de produtos

- Pedido do usuário: remover a caixa "Produto Ativo" do cadastro de produtos e transformar Cor e Tamanho em listas suspensas, com um botão "+" à direita que abre uma janela pequena com a lista, o botão "Nova cor"/"Novo tamanho" e o botão Excluir no topo. Decisões do usuário: listas guardadas no banco; ordem alfabética também para os tamanhos (o `chave_tamanho` das listagens não é usado aqui); nome pedido numa caixa de texto; exclusão recusada quando a cor ou o tamanho está em uso em produto **ativo**.
- Migração 8 (`_migracao_008_cores_e_tamanhos`, aditiva): tabelas `cores` e `tamanhos` (`id`, `nome` único), preenchidas com os valores distintos de `produtos.cor`/`produtos.tamanho` normalizados por `normalizar_opcao` (maiúsculas e espaços simples), sem repetir o que só difere em maiúsculas. Os produtos continuam guardando o texto (sem chave estrangeira) e não são alterados.
- Modelo `mainerp/data/models/opcao_produto.py`: `OpcaoProduto` com `Cor` e `Tamanho`. `listar` ordena com `chave_alfabetica` (ignora acentos); `adicionar` normaliza e recusa vazio ou repetido (sem diferenciar maiúsculas); `excluir_nome` confere, na mesma transação, os produtos ativos que usam o nome (comparação normalizada) e recusa com `DadoInvalido` informando quantos.
- Janela `mainerp/ui/dialogs/opcoes_produto_dialog.py` (`OpcoesProdutoDialog`): Excluir (pede confirmação) no topo, tabela de uma coluna ("Cor"/"Tamanho", com `configurar_interacao_listagem` e `fixar_altura_linhas`, para ter a aparência das listagens; a primeira versão usava `QListWidget`, trocada a pedido do usuário), "Nova cor"/"Novo tamanho" e Fechar. A caixa de texto (`QInputDialog`) usa `aplicar_maiuscula_widget`; como a conversão bloqueia os sinais do campo, o nome é lido do `QLineEdit`, e não de `textValue()`. `adicionada` guarda o último item incluído.
- `ProdutoDialog`: `ListaFornecedores` virou `ListaSuspensa`, reaproveitada pelo fornecedor, pela cor e pelo tamanho (`cor_combo`, `tamanho_combo`, botões `btn_cores` e `btn_tamanhos`, fora da navegação com Enter). O "+" é um `BotaoCampo`: classe QSS `icone_campo` (sem as larguras e alturas mínimas dos botões), política vertical expansível para ter a altura da linha da lista e largura igual à altura pedida pela lista, ficando quadrado; a primeira versão, com 35 px fixos, ficava mais alta que a lista (30 px no tema). Ao fechar a janela, a lista é recarregada e seleciona o item incluído ou mantém a escolha, se ainda existir. O valor gravado no produto aparece mesmo fora da lista (cadastrado antes das listas, ou excluído enquanto o produto estava inativo), para não se perder ao salvar. Sem a caixa "Produto Ativo", o cadastro não altera mais `produto.ativo`: produto novo nasce ativo e a situação muda só pelo botão Inativar/Reativar da listagem.
- Texto gravado preservado: o banco de testes completo do usuário tem cores e tamanhos com espaços sobrando (" AZUL PACIFICO", "AMARELO " e "AMARELO"). A lista os mostra normalizados, e `_opcao_escolhida` devolve o texto gravado quando a escolha é o próprio valor do produto: abrir e salvar sem mudar a cor ou o tamanho não altera o banco (antes da correção, "AMARELO " virava "AMARELO"). `_indice_opcao` compara com `normalizar_opcao`, sem diferenciar maiúsculas nem espaços.
- Teste com o banco completo do usuário (`Downloads\erp.db`, esquema 4, 654 produtos, 173 clientes, 5 fornecedores; roteiro de comparação de versões): cópia aberta pela `main` anterior (3c18445, migra até 7) e cópia aberta por esta versão (migra até 8, backup `pre_migracao_v4_para_v8`); depois, todos os produtos, clientes e fornecedores regravados pelas próprias telas, sem mudar nada. Resultado: `integrity_check` ok e nenhuma chave estrangeira quebrada; as duas versões deixam todas as tabelas existentes idênticas, antes e depois de regravar (a única diferença entre elas são `cores`, `tamanhos` e seus contadores em `sqlite_sequence`); as mesmas 7 recusas nas duas (produtos antigos sem cor ou sem tamanho, já obrigatórios); os fornecedores têm CNPJ/telefone regravados sem pontuação nas duas versões, regra anterior a esta alteração. Listas criadas: 117 cores e 11 tamanhos (entre eles CHUMBO, MARROM e ROXO AMORA, que estão no tamanho de produtos antigos), cobrindo todos os valores dos produtos. Rollback: a versão anterior abre o banco no esquema 8, lê e regrava tudo sem alterar nada. Exclusão em massa numa cópia: 116 cores e os 11 tamanhos recusados (em uso em produto ativo) e só LARANJA excluída (usada apenas por um produto inativo), sem alterar produtos. O arquivo original não foi alterado (sha256 conferido).
- Testes: `tests/test_cores_tamanhos.py` (ordem, inclusão, recusa com produto ativo, exclusão com produto inativo, janela, caixa em maiúsculas, confirmação, cadastro de produto) e a migração 8 em `tests/test_database_migrations.py` (os testes da migração 7 passaram a abrir com `DatabaseEsquema7`). Ajustados `test_markup.py`, `test_barra_acoes.py` e `test_produto_fornecedor.py`.

### Fornecedor do produto em lista suspensa

- Pedido do usuário: o fornecedor sai do grupo próprio (rótulo + botão Selecionar, que abria `FornecedorSelectionDialog`) e entra em "Informações do Produto", abaixo de EAN e Referência, como lista suspensa. Depois de uma primeira versão editável com filtro por trecho do nome, o usuário pediu: clique abre a lista; Enter da navegação só põe o foco no campo; digitar (com a lista fechada ou aberta) só vai ao fornecedor pelo nome, sem editar o texto; Backspace deixa em branco. Ficou a `QComboBox` sem edição (busca por teclado do Qt, pelo começo do nome, sem diferenciar maiúsculas).
- `ListaFornecedores` (`produto_dialog.py`): Backspace/Delete selecionam a opção vazia, também com a lista aberta (filtro de eventos na `view()`). Opções: vazia, ativos (`Fornecedor.buscar_todos`) e, se inativo, o fornecedor atual do produto (`buscar_por_id`), para não perdê-lo ao salvar. Fornecedores não podem ser excluídos e a chave estrangeira está ativa, então não há produto apontando para fornecedor inexistente.
- O campo entra na navegação com Enter entre a referência e o preço de custo; o destino final passou a ser o botão Salvar (`configurar_botoes_formulario` devolve o botão). O cadastro em lote reaproveita o fornecedor do último produto (`_mostrar_fornecedor`). Removidos `_selecionar_fornecedor`, o método público `selecionar_fornecedor` (sem uso fora do diálogo) e `fornecedor_nome` do diálogo; `FornecedorSelectionDialog` continua em Pedidos.
- Testes: `tests/test_produto_fornecedor.py` (posição no grupo, opções, clique abre, Enter só seleciona, digitação, Backspace e Delete com a lista fechada e aberta, gravação, opção vazia, fornecedor inativo). Os testes de navegação passaram a ativar a janela (`qWaitForWindowActive`): na suíte completa, um deles falhou uma vez com o foco em outro campo; isolado e com a janela ativa, passa.

### Navegação com Enter nos cadastros de clientes e fornecedores

- Pedido do usuário: o Enter percorre os campos de clientes e fornecedores como em produtos. Antes, o Enter em qualquer campo acionava o botão padrão e salvava o cadastro (conferido removendo o filtro).
- `NavegacaoEnter` (`mainerp/ui/formulario.py`): filtro de eventos instalado nos campos e no diálogo. Enter num campo da lista leva ao seguinte (selecionando o texto), pulando desabilitados e ocultos; do último, ao destino final. Fora da lista, o Enter só aciona botões, sem salvar pelo botão padrão. `configurar_botoes_formulario` passou a devolver o botão de confirmar.
- Clientes e fornecedores: nome, CPF/CNPJ, endereço, telefone, e-mail e observação, terminando no Salvar. A observação entra na sequência porque `aplicar_maiuscula_widget` já remove as quebras de linha dos `QTextEdit` (o Enter virava espaço).
- Refatoração: `ProdutoDialog` trocou `_navegar_para_proximo`, `_criar_key_press_event_spinbox` (que substituía o `keyPressEvent` dos spin boxes) e o `keyPressEvent` do diálogo pelo mesmo componente, com o destino final no botão do fornecedor (depois, no Salvar; ver a entrada do fornecedor em lista suspensa). Diferença: o markup começa desabilitado e o Enter no custo deixava o foco parado; agora vai para o preço de venda.
- Testes: `tests/test_navegacao_enter.py` (sequência até o Salvar nos dois cadastros, Enter fora dos campos não salva, observação, campo desabilitado pulado, sequência de produtos). Ruff, Pyright basic (3.10) e 1201 testes aprovados, 3 ignorados.

### PyQt6 fixado em `<6.13`

- Decisão do usuário (2026-12-05): `requirements.txt` passa de `PyQt6>=6.6,<7` para `PyQt6>=6.6,<6.13`. O `PyQt6-Pdf` está fixo em 6.140, testado só com o PyQt6 6.12; cada atualização cria o runtime da versão e instala as dependências pelo `pip`, que escolheria o PyQt6 mais novo disponível, numa combinação não testada com os binários do QtPdf. A abertura no leitor externo cobre só a falha de importação.
- Subir o PyQt6 passa a exigir atualizar o `PyQt6-Pdf` correspondente e testar o visualizador.

### Markup no cadastro do produto e markup mínimo

Decisão do usuário para a regra de preço de venda zero: markup mínimo opcional em Configurações (preço mínimo = custo + markup mínimo) e campo Markup no cadastro, editável, com venda e markup recalculando um ao outro.

- Markup sobre o custo, a mesma fórmula da antiga coluna "Markup %" (removida no PR #70): `(venda − custo) / custo × 100`. Não é gravado no banco; é derivado de custo e venda, sem migração.
- `produto_utils`: `calcular_markup` (`None` sem custo), `centavos_por_markup` (arredondamento comercial ao centavo), `preco_por_markup` e `formatar_percentual`. O preço mínimo usa o mesmo arredondamento do campo, então informar exatamente o markup mínimo sempre passa.
- `Config.obter_/salvar_markup_minimo` (`pricing.minimum_markup`, número de 0 a 9999,99 ou `null`; ausente ou inválido = sem mínimo, com aviso no log). 0% é uma escolha válida: venda não abaixo do custo.
- `Produto._preco_abaixo_do_minimo` em `salvar`: só confere produto novo ou quando custo ou venda mudam em relação ao gravado. Necessário porque a baixa de estoque da venda (`venda_dialog_operations`), inativar e reativar também chamam `Produto.salvar`; conferir sempre impediria vender um produto antigo abaixo do mínimo. Nos dados reais (backup, somente leitura), 82 dos 646 produtos ativos estariam abaixo de 80%, por exemplo; nenhum tem custo zero.
- `ProdutoDialog`: campo "Markup (% sobre o custo)" entre custo e venda (de −100 a 99999,99, na navegação por Enter). Markup alterado → venda calculada; custo ou venda alterados → markup recalculado, mantendo a venda (o preço não muda sozinho quando o custo muda). Sem custo, o markup fica desabilitado. Com markup mínimo, mostra "Preço mínimo: R$ X (markup mínimo de Y%)". Erros de regra do `salvar` (`ValueError`) passam a aparecer como aviso "Dados do produto", não como erro crítico.
- Configurações: quadro Preços (ícone `wallet`) com "Exigir markup mínimo de [  ] % sobre o custo", na barra de salvar e na lista de falhas como as demais preferências.
- Preço zero: com o mínimo ativo, produto com custo não pode ter venda zero; produto sem custo pode, e venda e condicional continuam recusando item com preço zero (comportamento anterior).
- Testes: `tests/test_markup.py` (novo, 12) e `test_markup_minimo` em `tests/test_config_view.py`. Conferido também por captura das telas, com dados isolados.
- Validação: Ruff; Pyright (3.10 e 3.12, nível `basic`) sem erros nos arquivos alterados; suíte completa, 1192 aprovados e 3 ignorados, sem queda.

### Inativação de clientes e fornecedores com pendências e contatos da empresa

Decisões do usuário (itens 3.4 e 3.5): aplicar à empresa a conferência de contatos; impedir inativar cliente com parcelas pendentes, condicionais em aberto ou vale-troca disponível, e fornecedor com produtos ativos cadastrados ou pedidos pendentes.

- `DadoInvalido(ValueError)` passou de `cliente.py` para `mainerp/core/exceptions.py`, para servir também a fornecedor e empresa.
- Cliente: `motivos_para_nao_inativar` conta duplicatas `aberto` (o mesmo critério do grupo "Em aberto" do cadastro; parcelas de venda cancelada viram `cancelado` e as pagas saem da tabela), condicionais `ativa` e vales com saldo (`ValeTroca.vales_em_aberto`). Falha na consulta também impede, como na inativação de produto. `conferir_inativacao` lança `DadoInvalido("ativo", ...)` com a lista; `inativar` e `conferir` (quando "Cliente ativo" é desmarcado num cliente gravado como ativo) a usam. Cliente já inativo pode ser editado e reativado.
- Fornecedor: mesma estrutura, com produtos `ativo = 1` do fornecedor e pedidos `pendente` (os status reais são pendente, recebido e cancelado).
- Telas: `ClienteView` e `FornecedorView` conferem antes de pedir a confirmação e mostram o aviso com as pendências; os diálogos de cadastro avisam e remarcam a caixa "ativo".
- Empresa: `Empresa.conferir_contatos` valida CNPJ, telefone e e-mail com `DadoInvalido` por campo; `salvar` grava CNPJ e telefone só com dígitos. Em Configurações, o aviso "Dados da empresa" foca o campo recusado; `_valor_para_persistir` e `_telefone_armazenado` saíram (o modelo normaliza).
- Dados reais (backup, esquema 4, somente leitura): 104 dos 172 clientes ativos têm parcelas em aberto e 12 têm condicional ativa; os 5 fornecedores têm produtos ativos; nenhum pedido pendente. Hoje, inativar esses cadastros exige antes resolver as pendências.
- Testes: `tests/test_inativacao_cadastros.py` (novo, 9) e o teste da empresa em `tests/test_config_view.py` (agora também telefone e e-mail).
- Validação: Ruff; Pyright (3.10 e 3.12, nível `basic`) sem erros nos arquivos alterados; suíte completa, 1179 aprovados e 3 ignorados, sem queda.

### Formato de e-mail e telefone

Decisão do usuário: conferir o formato de e-mail e telefone quando informados (sugestão aceita: nome@dominio.com; DDD e número com 10 ou 11 dígitos), em clientes e fornecedores.

- `mainerp/domain/utils/contatos.py` (novo): `validar_email` (devolve sem espaços nas pontas; não muda maiúsculas, que o formulário aplica), `validar_telefone` (devolve só os dígitos; aceita pontuação, espaços e +55; recusa letras, DDD começando com 0 e celular de 11 dígitos sem o 9) e `formatar_telefone`, que substitui `ConfigView._formatar_telefone`.
- `Cliente.conferir` confere telefone e e-mail depois dos obrigatórios (`DadoInvalido` com o campo, para o diálogo focá-lo); `Cliente.salvar` e `Fornecedor.salvar` gravam o telefone só com dígitos. Mesma regra dos documentos: cadastro antigo fora do formato fica como está e só é corrigido ao ser editado; inativar e reativar não conferem.
- Telefone formatado nas listas e seleções de clientes e fornecedores, nos campos dos cadastros (ao sair do campo) e no cabeçalho dos PDFs.
- Dados reais (backup, somente leitura): 5 telefones de clientes, 2 de fornecedores e o da empresa com 10 ou 11 dígitos; os 2 e-mails (fornecedor e empresa) válidos. Nenhuma edição fica bloqueada.
- Testes: `tests/test_contatos.py` (novo, 27).

### Travamento intermitente de `tests/test_config_view.py`

- A execução caía às vezes com "access violation" no início do fixture `ambiente` (`QApplication.instance()`/`aplicar_tema`), sempre depois de testes que deixavam uma `ConfigView` aberta. As telas só eram liberadas pelo coletor de lixo (o `gc.collect()` do conftest ajudava, mas não destruía as janelas na hora certa), e a destruição podia ocorrer no meio de uma chamada do Qt no teste seguinte. Um teste que deixava o foco no campo do CNPJ tornava a queda constante.
- O fixture agora guarda as janelas de nível superior que já existiam e, ao fim de cada teste, fecha e destrói (`deleteLater` + `sendPostedEvents(None, DeferredDelete)`) as que o teste abriu, antes do `gc.collect()`. Os dois testes que fechavam a própria tela deixaram de precisar disso.
- Conferido: o arquivo isolado passou 10 de 10 vezes, inclusive o teste que antes derrubava a execução toda vez; a suíte completa passou duas vezes seguidas, 1170 aprovados e 3 ignorados, sem queda. Ruff e Pyright (3.10 e 3.12, nível `basic`) sem erros.

### Campos obrigatórios do cliente

Decisão do usuário (resto do item 3.3): só o nome é obrigatório por padrão; CPF/CNPJ, e-mail e telefone ficam opcionais e podem ser exigidos em Configurações. Exigidos, valem ao cadastrar e ao editar; um cadastro antigo sem o dado só precisa completá-lo quando editado.

- `Config.CAMPOS_OBRIGATORIOS_CLIENTE` e `obter_/salvar_campos_obrigatorios_cliente` (`customers.required_fields`, lista; padrão vazio; valor inválido vira "nenhum" com aviso no log, sem alterar o arquivo).
- `Cliente.conferir()` exige o nome sempre e os campos de `Cliente.campos_obrigatorios()`, e depois confere o CPF/CNPJ; `salvar` a usa. Os erros são `DadoInvalido(ValueError)` com o atributo `campo`, que o `ClienteDialog` usa para focar o campo; o diálogo também marca no rótulo os campos "(obrigatório)". Inativar e reativar gravam só a situação e não exigem nada.
- `Fornecedor.salvar` exige o nome também no modelo (a tela já exigia).
- Configurações: quadro Clientes (ícone `users`) com três caixas, na barra de salvar e na lista de falhas como as outras preferências.
- Testes: `tests/test_campos_obrigatorios.py` (novo, 12) e `test_campos_obrigatorios_de_clientes` em `tests/test_config_view.py`. `test_cliente_erro_de_integridade_que_nao_e_documento` passou a contornar `conferir` para chegar ao NOT NULL do banco.
- Validação: Ruff; Pyright (3.10 e 3.12, nível `basic`) sem erros nos arquivos alterados; suíte completa, 1143 aprovados e 3 ignorados.

### Validação de CPF e CNPJ

Decisões do usuário (item 3.3 da análise do nível 3): gravar sem pontuação; validar e recusar inválidos e repetidos; campo opcional; cadastros antigos inválidos ficam como estão, mas a edição só salva com documento válido; mesma regra para o CNPJ de fornecedores e da empresa; duplicidades antigas bloqueiam a edição até serem resolvidas.

- `mainerp/domain/utils/documentos.py` (novo): `normalizar_documento` (tira tudo que não é letra ou número, letras em maiúsculas), `cpf_valido`, `cnpj_valido`, `validar_cpf_cnpj(texto, *, aceita_cpf=True)` (devolve o documento normalizado, "" se vazio, ou `ValueError` com a mensagem para o usuário) e `formatar_documento` (formata 11 dígitos como CPF e 14 caracteres como CNPJ; outro conteúdo volta como está).
- CNPJ alfanumérico (IN RFB 2.229/2024, emitido desde julho de 2026): 12 posições com letras ou números e 2 dígitos verificadores numéricos; cada caractere vale o código ASCII menos 48, com os mesmos pesos do módulo 11. Conferido com o exemplo oficial `12.ABC.345/01DE-35`. Uma validação só numérica recusaria CNPJs legítimos.
- `Cliente.conferir_cpf_cnpj` e `Fornecedor.conferir_cnpj` validam e procuram repetição comparando o documento normalizado com o de todos os outros registros, porque o índice UNIQUE compara o texto bruto e cadastros antigos podem ter pontuação. Sem migração: nada é convertido; o documento perde a pontuação quando o cadastro é salvo de novo. `salvar` chama a conferência; o `IntegrityError` restante só vira "documento repetido" quando cita a coluna, e os demais têm mensagem própria.
- `inativar`/`reativar` de cliente e fornecedor passam a gravar só a coluna `ativo` (antes regravavam tudo por `salvar`), para não exigir a correção de um documento antigo inválido; as telas usam esses métodos.
- `ClienteDialog.accept` confere antes de fechar, e o diálogo continua aberto com o aviso (antes, o erro aparecia depois de fechar e o que foi digitado se perdia). O `FornecedorDialog` já salvava dentro do `accept`.
- Empresa: `Empresa.salvar` valida o CNPJ (só CNPJ). Em Configurações, `normalizar_documento`/`formatar_documento` substituem `_somente_digitos`/`_formatar_cnpj`, que descartavam as letras do CNPJ alfanumérico; o CNPJ inválido mostra "CNPJ inválido" e não salva os dados da empresa.
- Exibição formatada: listas e confirmações de clientes e fornecedores, diálogos de seleção, campos dos cadastros (ao sair do campo), cabeçalho dos PDFs e CPF/CNPJ dos comprovantes de devolução e de recebimento. A busca por CPF/CNPJ (F4) não muda.
- Dados reais (backup, somente leitura): 0 clientes com CPF/CNPJ; 2 fornecedores e a empresa com CNPJ, todos válidos; nenhum repetido. Nenhuma edição fica bloqueada.
- Testes: `tests/test_documentos.py` (novo, 21 testes) e `test_cnpj_invalido_impede_salvar_a_empresa` em `tests/test_config_view.py`. Esse teste fecha a tela no fim: sem isso, o foco deixado no campo do CNPJ fazia o arquivo cair com "access violation" no teste seguinte.
- Validação: Ruff; Pyright (3.10 e 3.12, nível `basic`) sem erros nos arquivos alterados; suíte completa, 1130 aprovados e 3 ignorados.

### Configurações sem efeito e inativação de produto sem verificação

Itens 3.1 e 3.2 da análise do nível 3 do ROADMAP, aprovados pelo usuário.

- **Configurações sem efeito:** não existe tela de "configurações avançadas"; o que havia eram valores padrão em `Config.default_config` que nada no PLUMA lia (`sales`, `inventory`, `security`, `company`, `appearance.font_family`/`font_size`/`accent_color`, `reports.auto_generate_sales_report`/`report_format`). Eles eram gravados no `config.json` na primeira preferência salva sem arquivo. Ficam só `database.name` (lido também pelo launcher), `appearance.theme` e `reports.default_report_path`. Um `config.json` antigo com as chaves removidas continua válido: `_salvar_preferencia` preserva o conteúdo e as chaves são ignoradas.
- Removidos, sem uso no código nem nos testes (conferido por busca): `Config.set`, `save_config`, `reset_to_defaults`, `get_database_path`, `get_report_path`, `get_company_info`, `set_company_info` e as funções de módulo `get_config`, `set_config` e `save_config`. `load_config` passa a devolver `deepcopy` dos padrões, sem compartilhar os dicionários internos.
- **Inativação de produto:** `_contar_pedidos_ativos` e `_contar_condicionais_ativas` devolviam 0 em `sqlite3.Error`, o que liberava a inativação sem verificar. Passam a devolver `None`, e `pode_ser_inativado` inclui "Não foi possível verificar os pedidos/as condicionais que contêm o produto" entre os motivos; `inativar` e a tela Produtos recusam como nos demais motivos.
- Testes novos: `test_inativacao_e_recusada_quando_a_verificacao_falha` (`tests/test_produto_model.py`) e `test_configuracao_nova_grava_so_opcoes_usadas_e_antiga_e_preservada` (`tests/test_themes_ui.py`).
- Validação: Ruff; Pyright (3.10 e 3.12, nível `basic`) sem erros nos arquivos alterados; suíte completa, 1108 aprovados e 3 ignorados.

### Nomes possivelmente indefinidos no `app.py` e no visualizador de PDF

- O Pyright no nível `standard` acusava `reportPossiblyUnbound` em dois lugares com import dentro de `try`.
- `app.py` (`definir_identidade_windows`): o `except` usava `ctypes.ArgumentError`, mas o `import ctypes` ficava dentro do `try`. O import, que é da biblioteca padrão, passa para antes do `try`; os erros tratados continuam os mesmos.
- `visualizador_pdf.py`: `QPdfDocument`, `QPdfSearchModel` e `QPdfView` ficavam indefinidos quando o import do QtPdf falhava, caso em que o visualizador nunca é aberto (`abrir_pdf` usa o leitor externo). No `except ImportError`, `if TYPE_CHECKING: raise` faz o Pyright considerar os nomes sempre definidos; na execução, `TYPE_CHECKING` é falso e nada muda. Sem `# type: ignore`; a linha seguinte aparece no editor apenas como dica de código inacessível.
- Conferido em execução que, sem o QtPdf, o módulo importa com `QTPDF_DISPONIVEL = False`.
- Validação: Ruff; Pyright (3.10 e 3.12, nível `standard`) sem erros nos dois arquivos; suíte completa, 1108 aprovados e 1 ignorado. Seguem no nível `standard` só as assinaturas de `buscar_por_id`/`excluir` dos modelos em relação a `BaseModel`.

### Tipagem do `keyPressEvent` nos diálogos de seleção

- O Pyright no nível `standard` (mais rígido que o `basic` do projeto) acusava `reportIncompatibleMethodOverride` em `ClienteSelectionDialog`, `FornecedorSelectionDialog` e `ProdutoSelectionDialog`: os stubs do PyQt6 declaram `keyPressEvent(self, a0: QKeyEvent | None)`, e os diálogos aceitavam só `QKeyEvent`.
- Os três passam a `event: QKeyEvent | None` e só tratam o F1 quando há evento, no padrão de `helpers.py` e `pagamento_dialog.py`. Comportamento igual: F1 abre o cadastro; as demais teclas seguem para o `QDialog`.
- Teste novo em `tests/test_dialogos_selecao.py` para os três diálogos: F1 chama o cadastro e Esc chega ao `reject` do diálogo.
- Ainda acusados no nível `standard`, sem alteração: imports dentro de `try` em `visualizador_pdf.py` e `app.py` (`reportPossiblyUnbound`) e as assinaturas de `buscar_por_id`/`excluir` dos modelos em relação a `BaseModel`, que exigem análise própria.
- Validação: Ruff; Pyright (3.10 e 3.12, nível `standard`) sem erros nos arquivos alterados; suíte completa, 1108 aprovados e 1 ignorado.

### Lucro e markup removidos, aviso do backup manual e logo da empresa

Decisões do usuário a partir da análise do nível 2 do ROADMAP.

- **Lucro e markup:** os percentuais não ficavam no banco; eram calculados só na tela Produtos, a partir do custo e da venda. O usuário decidiu remover as duas colunas.
  - `ProdutoView` passou de 11 para 9 colunas, e Fornecedor agora é a coluna 8.
  - Saíram `ProdutoUtils.calcular_lucro_percentual` e `calcular_markup_percentual`, e também `aplicar_cores_lucro`, que estava sem uso.
  - `formatar_item_produto` devolve só os dados, sem os percentuais. Os dois chamadores foram ajustados (`produto_view` e `produto_selection_dialog`).
- **Backup manual:** quando a cópia gravada não passava na verificação e o `os.remove` falhava, a mensagem dizia "foi descartada" mesmo com o arquivo ainda no destino. Agora ela diz que a cópia não pôde ser apagada, mostra o caminho e pede para apagá-la e não usá-la para restaurar.
- **Logo da empresa (sugestões "a" e "b", com redução):**
  - `preparar_logo` lê o arquivo ao salvar e recusa, com o aviso "Logo inválido", um arquivo apagado ou que deixou de ser imagem depois de escolhido. Antes, o `open` falhava dentro de `_salvar_empresa` com uma mensagem genérica.
  - Imagens com o lado maior acima de `LOGO_MAXIMO` (600 px) são reduzidas, mantendo a proporção: viram PNG se tiverem transparência e JPEG com qualidade 90 se não tiverem. As menores são gravadas como estão.
  - Nos PDFs, o logo ocupa até 24 mm, cerca de 280 px a 300 dpi.
  - A validação no modelo da empresa (sugestão "c") não foi feita.
- Validação:
  - Ruff;
  - Pyright (3.10 e 3.12) nos arquivos alterados, sem erros novos. O de `ProdutoSelectionDialog.keyPressEvent` (`reportIncompatibleMethodOverride`) já existia e não aparece no nível basic;
  - testes novos em `test_manual_backup.py` (cópia que não pode ser apagada) e `test_config_view.py` (redução com e sem transparência, logo pequeno mantido, arquivo apagado ou trocado);
  - `test_outras_listagens.py` atualizado com as colunas;
  - suíte completa com `MAINERP_DATA` isolado: 1103 aprovados e 3 ignorados.

### Desmarcar "Permitir estoque negativo" com produtos negativos

- Mudança pedida pelo usuário: a opção pode ser desmarcada mesmo com produtos de estoque negativo, sem aviso. Depois disso, vendas e condicionais não deixam mais o estoque negativo, e o que já está negativo permanece.
- `ConfigView.salvar_configuracoes` não confere mais os produtos negativos. `Produto.contar_com_estoque_negativo`, que só servia a essa conferência, foi removido.
- `Produto.salvar`, com a opção desmarcada, recusa:
  - produto novo com estoque negativo;
  - estoque que fique abaixo do valor gravado no banco quando o resultado é negativo (`_estoque_gravado` e `_estoque_negativo_recusado`).

  Assim, editar outros dados de um produto já negativo continua funcionando, e o estoque pode ser mantido ou aumentado. O campo do cadastro já tinha como mínimo o próprio estoque negativo.
- Vendas e condicionais não mudam: com a opção desmarcada, o disponível de um produto negativo é zero e a venda ou reserva é recusada.
- Validação:
  - Ruff;
  - Pyright (3.10 e 3.12) nos arquivos alterados, só com o erro antigo de `buscar_por_id`;
  - testes atualizados em `test_config_view.py` e `test_estoque_negativo.py`, incluindo o produto que continua negativo;
  - suíte completa com `MAINERP_DATA` isolado: 1097 aprovados e 3 ignorados. Numa execução anterior, um teste falhou e não se repetiu, nem isolado (`--lf`) nem na execução seguinte.

### Datas dos testes na virada do dia

- Diagnóstico: a suíte foi executada com o relógio do Python adiantado em 30, 365 e 1100 dias (plugin temporário, fora do repositório, que troca `date.today()` e `datetime.now()`; com 0 dias, a suíte passou inteira). Nenhum teste depende de uma data fixa que vá ficar no passado. As falhas observadas vieram do próprio diagnóstico: o backup automático compara a hora do Python com a data real dos arquivos, e o recebimento de pedido grava `date('now', 'localtime')` pelo SQLite.
- Risco encontrado: datas calculadas na coleta, antes da execução dos testes. `test_comprovante_venda.py` guardava `HOJE` no topo do módulo, e o caso "futura" de `test_recebimento_recusa_data_ou_forma_invalida` (`test_duplicata.py`) calculava amanhã nos parâmetros. Se a suíte atravessasse a meia-noite, esses testes falhariam.
- Correção: `date.today()` em cada uso no comprovante de venda; no recebimento, o parâmetro passou a ser o marcador `AMANHA`, convertido dentro do teste.
- Validação: com o dia mudando entre a coleta e a execução (simulado pelo mesmo plugin), o código anterior falha em 3 testes e o novo passa; na suíte inteira com essa simulação, só restaram as 3 falhas do próprio diagnóstico. Ruff; Pyright (3.10 e 3.12) nos arquivos alterados sem erros; suíte completa, 1098 aprovados e 1 ignorado.

### Auxiliares compartilhados nos testes

- Fixture `app` única em `tests/conftest.py`, com escopo de sessão: devolve a `QApplication` existente ou cria uma. Substitui 26 cópias nos módulos de teste (23 removidas), incluindo as de escopo de módulo de `test_listagem_tables` e `test_outras_listagens`. `test_barra_acoes`, `test_dialogos_selecao` e `test_visualizador_pdf` sobrescrevem a fixture pedindo a do `conftest` (`def app(app: QApplication)`) para aplicar o tema claro, como antes.
- `tests/auxiliares.py`: `textos_pdf` (texto por página), `texto_pdf` (páginas emendadas) e `texto_celula` (célula de `QTableWidget` que precisa existir). Substituem 11 cópias de `_texto`/`_textos` de PDF, o `_ler` de `test_padrao_pdf`, 2 leituras avulsas de PDF (`test_comprovante_pedido`, `test_vale_troca`, que continua lendo só a primeira página) e 4 cópias de `_texto(tabela, linha, coluna)`.
- Fora do escopo: os `QApplication.instance() or QApplication([])` dentro do código dos subprocessos (`test_restore_validation`, `test_themes_ui`, `test_manual_backup` etc.) e as fixtures com preparação própria (`test_config_view`).
- Validação: Ruff; Pyright (3.10 e 3.12) nos arquivos alterados sem erros; Pylance resolve `from auxiliares import`; suíte completa, 1098 aprovados e 1 ignorado, o mesmo total de antes.

### Formatação dos testes pelo Ruff

- `ruff format` em `tests/test_automatic_backup.py`, `tests/test_instalador_pacote.py`, `tests/test_restore_pending.py` e `tests/test_theme_tokens.py`, os únicos arquivos de `tests/` fora do padrão. Só formatação: a AST dos quatro arquivos é idêntica antes e depois.
- Fora de `tests/` continuam 9 arquivos fora do padrão (`ruff format --check .`), não alterados aqui.
- Validação: Ruff; `ruff format --check tests` sem pendências; os quatro arquivos com 77 aprovados e 1 ignorado; finais de linha preservados.

### Pasta de dados isolada em toda execução do pytest

- Problema: `mainerp/core/paths.py` resolve `DATA_DIR` na importação e, sem `MAINERP_DATA`, usa `%LOCALAPPDATA%\MainERP\dados`. O `python -m pytest` e o `verificar.bat` não definiam a variável, então a proteção dependia de cada teste substituir caminhos (em 2026-12-02 um teste abriu o banco real e aplicou uma migração). Com o `conftest.py` anterior e sem a variável, o teste novo confirmou que `DATA_DIR` era a pasta real.
- `tests/conftest.py` cria, ao ser carregado (antes dos módulos de teste), uma pasta temporária `pluma-testes-*`, aponta `MAINERP_DATA` para ela, mesmo que a variável já exista, e a apaga em `pytest_unconfigure`. Nenhum teste recarrega `paths`; os que testam a resolução da pasta continuam usando `monkeypatch`.
- `tests/test_isolamento_dados.py`: `DATA_DIR` deve ser a pasta temporária da execução e não pode ser nem estar dentro da pasta de dados do usuário.
- `docs/desenvolvimento.md` atualizado: `MAINERP_DATA` continua necessário para abrir o `main.py`, não para o pytest. O modelo de PR (`.github/pull_request_template.md`) deixou de pedir `MAINERP_DATA` no item do pytest (PR separado).
- Antes da mudança, na suíte completa com `MAINERP_DATA` isolado, nenhum teste gravou na pasta de dados (1096 aprovados e 1 ignorado em três execuções seguidas).
- Validação: Ruff; Pyright (3.10 e 3.12) nos arquivos alterados sem erros; o teste novo falha com o `conftest.py` anterior (aponta para a pasta real) e passa com o novo, com a variável ausente ou definida com outra pasta, que não chega a ser criada; suíte completa **sem** `MAINERP_DATA`, 1098 aprovados e 1 ignorado, com a pasta real (`%LOCALAPPDATA%\MainERP\dados`) sem nenhum arquivo alterado e nenhuma pasta `pluma-testes-*` restante.

### Opção "Permitir estoque negativo"

- Decisões do usuário:
  - a opção fica em Configurações e vale para vendas e condicionais;
  - marcada, passar do estoque disponível avisa e pede confirmação;
  - desmarcada (padrão), o bloqueio continua como antes;
  - o campo Estoque do cadastro aceita negativos só com a opção marcada;
  - desmarcar é impedido enquanto houver produtos com estoque negativo.
- `Config.obter_permitir_estoque_negativo`/`salvar_permitir_estoque_negativo` (`stock.allow_negative`): um valor que não seja booleano é tratado como desmarcado e registrado no log.
- `Produto`:
  - `estoque_negativo_permitido()` lê a configuração;
  - `contar_com_estoque_negativo()` conta os produtos com estoque negativo;
  - `salvar()` recusa estoque negativo com a opção desmarcada;
  - `calcular_estoque_livre()` devolve físico − reservas, que pode ser negativo; `calcular_estoque_disponivel()` continua sem passar de zero para baixo.
- Com a opção marcada, a conferência final da venda (`verificar_disponibilidade_produtos`) e a validação de reservas da condicional (`_validar_estoque_disponivel`) deixam a quantidade passar do estoque. A confirmação acontece ao incluir cada item.
- Telas (`quantidade_dialog`):
  - `confirmar_estoque` soma a quantidade ao que já foi selecionado do mesmo produto. Com a opção desmarcada, repete os avisos anteriores ("Quantidade solicitada maior..." e "Quantidade total ... excede...") e recusa. Com ela marcada, mostra o disponível, as unidades reservadas em condicionais e o saldo depois da inclusão, e pergunta, com "Não" como padrão;
  - `maximo_quantidade` libera o campo de quantidade até `MAXIMO_QUANTIDADE` (99999);
  - `_adicionar_produto` da venda e da condicional passou a ser o ponto único dessa conferência;
  - na digitação rápida, as checagens antigas só valem com a opção desmarcada.
- Cadastro do produto: o mínimo do campo Estoque é −999999 com a opção marcada; desmarcada, o mínimo é zero ou o próprio estoque, se já for negativo. Assim, o campo mostra o valor real em vez de zerá-lo ao salvar.
- Configurações:
  - novo quadro "Estoque" com a caixa "Permitir estoque negativo", que acende a barra de salvar;
  - ao desmarcar com produtos negativos, avisa quantos são e não salva nada;
  - a mensagem de falha junta três itens com vírgula e "e".
- Validação:
  - Ruff;
  - Pyright (3.10 e 3.12) nos arquivos alterados, sem erros novos. O erro de `Produto.buscar_por_id` (`reportIncompatibleMethodOverride`) já existia e não aparece no nível basic;
  - testes novos em `tests/test_estoque_negativo.py` e `tests/test_config_view.py`: configuração, modelo, venda e condicional no banco, confirmação nas telas, cadastro e bloqueio ao desmarcar;
  - suíte completa com `MAINERP_DATA` isolado: 1094 aprovados e 3 ignorados.
- Observado, sem relação com a alteração: `tests/test_config_view.py` rodado sozinho, sem `QT_QPA_PLATFORM=offscreen`, às vezes cai com *access violation* na fixture `ambiente`. Isso também acontece com o código da `main`. Na suíte completa, aconteceu uma vez em três execuções.

### Limpeza do ROADMAP e pendências simples

- `FornecedorDialog` chamava `setWindowIcon(QIcon("icon.ico"))`: com a pasta de dados como diretório atual, o arquivo não existe e o diálogo ficava sem ícone (`QIcon` nulo substitui o da aplicação). A linha saiu; o diálogo herda o ícone definido em `app.py`, como os demais. Teste novo em `tests/test_fornecedor_dialog.py`, que falha com a linha antiga.
- Removidos sem uso (confirmado por busca no código e nos testes): `Condicional.criar_tabelas`, que criava as tabelas de condicionais com colunas `REAL` fora do esquema versionado, e `DatabaseManager.backup_database`, que copiava o arquivo SQLite com `shutil.copy2`, sem snapshot consistente (os backups usam a API de backup do SQLite).
- ROADMAP revisado com o usuário: marcados os dois itens acima, o ícone dos diálogos e "Registros exibidos" (resolvido em 2026-12-02 pelo `TotalRegistros`, que conta pelo modelo); o desconto rateado por item foi dispensado (o rateio é calculado na devolução e a venda com devolução não é editável); o item de tokens nos relatórios foi substituído pelo padrão próprio da C2; a verificação do `.pyz` antes do bootstrap virou documentação da conferência manual, porque não há chave confiável antes da instalação; `except Exception` atualizado para 131; parcelas vencidas e alertas das listagens unidos num item; "Ordem sugerida" reescrita a partir do que já foi feito.
- Validação: Ruff; Pyright (3.10 e 3.12) nos arquivos alterados sem erros; suíte completa com `MAINERP_DATA` isolado, 1079 aprovados e 3 ignorados.

### Padrão das listagens de produtos

- Decisão do usuário: toda listagem de produtos tem, no mínimo, as colunas Código, Descrição, Cor e Tamanho, nessa ordem fixa e com os nomes por extenso também nos PDFs.
- Telas: Produtos, seleção de produto e itens de Venda, Condicional e Pedido trocaram "ID" e "Nome" por "Código" e "Descrição"; a escolha dos itens da devolução ganhou a coluna Código (`produto_id`) e "Produto" virou "Descrição". A primeira coluna das seis tabelas usa `LARGURA_COLUNA_CODIGO` (70 px, novo em `ui/tabela.py`), no lugar de 50 px, para caber o título por extenso.
- PDFs: comprovantes de venda e de condicional passaram de Tam./Cor para Cor/Tamanho; pedido e relatório de produtos trocaram "Cód.", "Nome" e "Tam." pelos nomes completos; larguras ajustadas. O comprovante de devolução segue o mesmo padrão no PR #59.
- Fora do escopo, sem alteração: o seletor "Ordenar por" do diálogo do relatório de produtos e o botão de busca "ID (F3)" da tela Produtos, que não são listagens.
- Validação: Ruff; Pyright (3.10 e 3.12) nos arquivos alterados; `test_outras_listagens.py` e `test_devolucao_registro.py` atualizados (títulos, largura e índices das colunas); PDFs de venda, pedido, condicional e relatório de produtos do banco fictício conferidos visualmente; tela Produtos conferida em imagem (título "Código" com 39 px numa coluna de 70 px).

### Revisão de `docs/relatorios.md`

- Problemas 1 (moeda) e 2 (logo distorcido) marcados como corrigidos na C2 e na C3: os 11 documentos usam `moeda_centavos` e o logo proporcional do cabeçalho de `padrao_pdf`.
- "Características atuais" passou a "Características anteriores à C2 e à C3", com aviso de que nenhum documento usa mais esse formato; o inventário cita o `ModeloPdf` (`BaseDocTemplate`) no lugar de `SimpleDocTemplate`.
- Atualizados os nomes dos arquivos gerados (com o número da venda, da condicional e do pagamento) e o zoom do visualizador: abertura em página inteira para retrato e pela largura para paisagem, Ctrl + roda nos atalhos e a particularidade do Qt 6.12 corrigida no PR #50.

### Código, cor e tamanho no comprovante de devolução

- Pedido do usuário: o comprovante de devolução não informava cor e tamanho dos itens. Com a padronização das listagens de produtos (colunas mínimas e ordem fixa Código, Descrição, Cor, Tamanho, com nomes por extenso), o comprovante segue essa ordem.
- `Devolucao.dados_comprovante` passa a trazer, em cada item, `produto_id, nome, cor, tamanho, quantidade, valor`; cor e tamanho são lidos do cadastro do produto, como no comprovante de venda (`itens_devolucao` não guarda esses dados). `ItemDevolvido` ganhou `codigo`, `cor` e `tamanho`, e a tabela "Itens devolvidos" passou a Código, Descrição, Cor, Tamanho, Qtde e Valor.
- Validação: Ruff; Pyright (3.10 e 3.12) nos arquivos alterados sem erros; `test_comprovante_devolucao.py` e `test_devolucao_registro.py` conferem as colunas no PDF e os campos lidos do banco; os 3 comprovantes do banco fictício conferidos visualmente.

### Relatório de vendas com devoluções (problema 9 de `docs/relatorios.md`)

- Decisão do usuário: coluna "Devolvido" com o total já devolvido de cada venda, em qualquer data, e, nos totais, "Devoluções" e "Total líquido", mantendo o total original de cada venda e o "Valor total".
- `Devolucao.total_devolvido_por_venda()` (soma de `valor_total_centavos` por venda, uma consulta por relatório); `LinhaVenda.devolvido_centavos` (padrão 0, compatível com quem monta a linha sem ele) e `DadosRelatorioVendas.devolvido_centavos`/`liquido_centavos`. O ticket médio continua sobre o total bruto. O total líquido é o destaque dos totais.
- `test_money_reports` usa um banco no esquema 3, sem a tabela `devolucoes`: a consulta nova é substituída ali, como `listar_da_venda`.
- Comportamento mantido, sem alteração: sem filtro de situação, o relatório inclui as vendas canceladas no total, como antes.
- Validação: Ruff; Pyright (3.10 e 3.12) nos arquivos alterados sem erros; testes novos e atualizados em `test_relatorio_vendas.py` e `test_relatorio_devolucoes.py`; suíte completa com `MAINERP_DATA` isolado, 1078 aprovados e 3 ignorados. Na cópia do backup real da validação do vale-troca, o devolvido do relatório conferiu com o banco: R$ 452,00 nas vendas de 01 a 05/12 (total R$ 2.223,60, líquido R$ 1.771,60) e R$ 591,90 em todo o período, incluindo a devolução de uma venda de novembro.

### Página em branco no fim dos PDFs (`padrao_pdf`)

- Problema encontrado no teste do relatório de vendas: quando a última seção terminava no pé da página, o `Spacer` que `_secao` põe depois de cada seção não cabia e abria uma página só com cabeçalho e rodapé. Afetava qualquer relatório ou comprovante do padrão, conforme a quantidade de linhas.
- `ModeloPdf.gerar` remove os `Spacer` do fim antes de montar o documento. Teste novo em `test_padrao_pdf.py` gera a mesma estrutura com 20 a 69 linhas e exige a seção final na última página; falha sem a correção.

### Relatório de devoluções (etapa 5 do módulo de devoluções)

- Decisões do usuário: botão Relatório na tela Devoluções, com os filtros da tela e sem atalho (Ctrl+P continua sendo o comprovante); uma linha por devolução (Nº, data, venda, cliente, devolvido, abatido, ressarcido e forma) e totais com o ressarcido por forma; vales-troca só como forma de ressarcimento (o saldo continua no cadastro do cliente); no relatório de vendas, coluna "Devolvido" e total líquido, em PR separado (problema 9 de `docs/relatorios.md`).
- `Devolucao.listar_para_relatorio`: mesma ordem e período de `listar`, com abatido, ressarcido, forma gravada e o valor emitido em vale-troca (movimento `emissao` do vale da devolução). O filtro de período virou `_filtro_periodo`, usado pelas duas consultas.
- `mainerp/reports/print_relat_devolucao.py`, no formato da C3: `buscar_dados_relatorio_devolucoes` (cliente sem acentos e maiúsculas, como a tela; o número buscado com F3 ignora período e cliente) e `desenhar_relatorio_devolucoes` no padrão de `padrao_pdf`, em retrato. Num ressarcimento misto, a parte do vale entra em "Ressarcido em Vale-troca" e o restante na forma gravada; a soma das formas é o total ressarcido. A coluna Ressarcimento mostra "Vale-troca + Pix" como a tela, e "-" quando não houve ressarcimento.
- `DevolucaoView`: botão Relatório, que recusa período inválido com aviso e guarda o número da busca F3 até que os filtros mudem.
- Validação: Ruff; Pyright (3.10 e 3.12) nos arquivos alterados sem erros; testes novos em `tests/test_relatorio_devolucoes.py` (consulta no banco com vale misto e fora do período, separação por forma, filtros, F3, PDF com várias páginas e vazio, botão da tela); suíte completa com `MAINERP_DATA` isolado, 1076 aprovados e 3 ignorados. Na cópia do backup real usada na validação do vale-troca (4 devoluções: só abatimento, vale + Pix e duas em vale), os totais do relatório conferiram com o banco (R$ 591,90 devolvidos, R$ 104,00 abatidos, R$ 487,90 ressarcidos, R$ 435,80 em vale = vales emitidos).

### Publicação da release 0.15.1

- PR #54 integrado (`86fdebc`); tag anotada `v0.15.1` criada sobre esse commit. O workflow Release passou com todos os passos, incluindo os novos "Verify tag commit is on main" e "Check package contents", no environment `release`, e publicou a 0.15.1 como `latest`.
- Conferência: `conferir_release` aprovou a `latest` v0.15.1 (maior versão, tag na `main`, seis artefatos, SHA-256, conteúdo dos pacotes e assinaturas Ed25519 com a chave do launcher).
- Atualização online: instalação isolada da 0.15.0 (`git archive v0.15.0`, Python 3.15, `MAINERP_DATA` de teste) com cópia de um banco real no esquema 4. Ao fim do instalador, o launcher baixou, verificou e instalou a 0.15.1. Aberta pelo launcher, criou `.ok`, `pre_migracao_v4_para_v7` e o backup automático; banco no esquema 7 com integridade e chaves estrangeiras OK, mesmo número de linhas nas 12 tabelas existentes, tabelas novas vazias e nenhum erro no log. A pasta do teste, com as cópias dos dados, foi apagada.
- Com a autorização do usuário, o secret `MAINERP_ED25519_PRIVATE_KEY` do nível do repositório foi removido; a chave fica só no environment `release`. Workflows de commits antigos e de outras branches ficam sem a chave. ROADMAP: marcados a recusa de versão igual ou inferior, a proteção de tags e publicações externas (Distribuição e compatibilidade) e o item da Fase E de releases só de tags sobre commits da `main`.
- Documentação do fluxo atualizada: `CLAUDE.md`/`.github/copilot-instructions.md` passam a citar a `main` protegida por PR com merge commit, os passos novos do workflow (tag na `main`, conferência dos pacotes), o secret só no environment e o ruleset na recuperação de falhas; `docs/publicar_release.md` passa a usar o modelo de PR em vez de `gh pr create --fill` e descreve, no passo 8, o workflow "Conferir release", o teste de atualização online a partir da versão anterior e o registro da publicação em PR próprio.

### Preparação da release 0.15.1

- PATCH: só a correção do zoom com Ctrl + roda no visualizador (PR #50, conferida pelo usuário com mouse e touchpad reais). Sem migração: o banco continua no esquema 7.
- CHANGELOG: `[Unreleased]` virou `[0.15.1] - 2026-12-05`; a extração das notas no formato do workflow retornou 1 item.
- Primeira release que exercita, no GitHub, o environment `release`, a recusa de tag fora da `main` e a conferência do conteúdo dos pacotes. Depois de publicada e conferida, o secret `MAINERP_ED25519_PRIVATE_KEY` do nível do repositório pode ser removido.
- Validação: Ruff; `criar_release.py --verificar-tag v0.15.1` válida; `verificar_release` confirmou que v0.15.1 é superior à `latest` v0.15.0; pytest completo com `MAINERP_DATA` isolado, 1070 aprovados e 1 ignorado; pacote local gerado e conferido por `conferir_pacote` (154 arquivos do aplicativo).

## 2026-12-04

### Zoom do visualizador com Ctrl + roda

- Problema (Qt 6.12): o Ctrl + roda do `QPdfView` só muda `zoomFactor` em passos de 0,2, sem trocar o modo; em `FitToWidth`/`FitInView` o fator é ignorado, então nada acontecia até um botão passar para `Custom`. O seletor de zoom também não era avisado.
- `VisualizadorPdf` instala um filtro de eventos no viewport e trata o Ctrl + roda com `passo_zoom` (os mesmos zooms fixos dos botões e de Ctrl++/Ctrl+-), consumindo o evento. Deltas de touchpad são somados até um "dente" (120). A roda sem Ctrl continua rolando o documento.
- `_zoom_atual()`: nos modos de ajuste, calcula o zoom efetivo como o QPdfView (largura útil do viewport sem `documentMargins`, dividida pela largura da primeira página em pontos × `logicalDpiY/72`; em `FitInView`, o menor entre largura e altura). Antes, os botões partiam de `zoomFactor` = 1,0 nesses modos. Conferido: o fator calculado, em `Custom`, ocupa a mesma área do modo de ajuste (retrato e paisagem com duas páginas).
- Testes em `test_visualizador_pdf.py`: Ctrl + roda a partir de "Página inteira" (falham no código anterior), roda sem Ctrl, acúmulo do touchpad e o zoom efetivo nos dois modos de ajuste.
- Conferido pelo usuário no aplicativo, com mouse e touchpad reais, em 2026-12-05.

### Conferência do conteúdo dos pacotes e actions fixadas por SHA (ROADMAP, Fase E)

- Itens da Fase E adiantados com autorização do usuário; os demais (launcher, instalador, VM) ficam para depois da Fase I.
- `publicacao/conferir_pacote.py`: confere o ZIP, o `.pyz` e o `version.json` gerados em `dist/`. No ZIP: arquivos obrigatórios da raiz, nomes sem caminho absoluto, `..` ou barra invertida, nada de bancos, chaves, `tests/`, `__pycache__`, `publicacao/`, `signing/`, `.env` ou logs, sem repetidos, `release.json` com versão e contagem corretas, `APP_VERSION`, seção do CHANGELOG com itens, todos os `.py` compiláveis, toda importação `mainerp` (inclusive relativa, resolvida pelo `ast`) presente no pacote, e os ícones citados no código, `ICONES` e `FONTES` presentes. No `.pyz`: `__main__.py` e arquivos de instalação, o mesmo conjunto de arquivos do aplicativo do ZIP com bytes idênticos, e, antes de publicar, `__main__.py` e instalador iguais aos do checkout.
- Executado no workflow de release (depois de gerar, antes de assinar) e no check **pytest** de cada PR, que agora gera os dois pacotes. `conferir_release.py` passou a reaproveitar `conferir_manifesto`, `conferir_zip` e `conferir_pyz`, então a conferência diária da release publicada também confere o conteúdo.
- Testes: fixture de sessão `pacotes_release` (`tests/conftest.py`) gera os pacotes reais uma vez; `test_conferir_release.py` passou a usá-la em vez de pacotes sintéticos; `test_conferir_pacote.py` cobre os pacotes aprovados e cada recusa (pacote ausente de `PACOTES`, ícone, fonte, banco, testes, cache, chave, `../`, sintaxe, CHANGELOG, versão, contagem, instalador divergente, launcher diferente do projeto, manifesto).
- Actions fixadas por SHA nos quatro workflows: `actions/checkout@d23441a… # v6.1.0` e `actions/setup-python@ece7cb0… # v6.3.0`, conferidos pela API do GitHub. A v7 já existe, mas a atualização de versão maior fica separada. Como atualizar está em `docs/desenvolvimento.md`; Dependabot para essas actions não foi configurado.
- Validação local: Ruff; Pyright (3.10 e 3.12) nos arquivos alterados sem erros; pytest completo com `MAINERP_DATA` isolado, 1066 aprovados e 1 ignorado. Conferência real de um pacote 0.15.0 gerado localmente (154 arquivos do aplicativo) e, por `conferir_release`, da v0.15.0 publicada, ambas aprovadas. O passo novo do `release.yml` só é exercitado na próxima tag.

### Proteção de tags e publicações externas (ROADMAP, Distribuição e compatibilidade)

- Análise: o GitHub executa o `release.yml` do commit da tag. Dos 11 workflows do histórico, os 9 anteriores a 20/11 não consultam a `latest` nem conferem a tag com `APP_VERSION`, e o primeiro (`2267189`) publica sem assinar; uma tag nova sobre um desses commits publicaria código antigo como `latest`. Releases criadas pela página do GitHub ou por `gh release` não passam por nenhuma verificação. O secret de assinatura estava no nível do repositório, disponível para qualquer workflow. Para os clientes não há perda de dados nem volta de versão (o launcher só instala versão superior e assinada); o efeito de uma `latest` errada é bloquear as atualizações.
- Decisões do usuário: camadas 1 a 4 aprovadas, sem aprovação manual por release; releases imutáveis ficam para depois.
- Ruleset "Tags de release" (id 28784361): tags `refs/tags/v*` sem exclusão, atualização ou force push, sem exceções. A recuperação de falha antes da publicação (recriar a mesma tag) passa a exigir desativar o ruleset temporariamente; documentado em `docs/publicar_release.md`.
- Environment `release` liberado só para tags `v*`; `release.yml` declara `environment: release`. Enquanto o environment não tiver o secret, o job usa o do repositório; os workflows antigos só perdem a chave quando o secret do repositório for removido.
- `release.yml`: `fetch-depth: 0` e passo que recusa tag cujo commit não esteja na `main` (`git merge-base --is-ancestor`). Só é exercitado na próxima tag.
- Workflow "Conferir release" (diário às 10h17 UTC, eventos de release e manual) com `publicacao/conferir_release.py`: `latest` igual à maior release estável (aceita as tags históricas `v0.08`/`v0.10`), tag na `main` (API `compare`), exatamente os seis artefatos, `version.json`, `instalador.sha256`, versão do `release.json` no ZIP e assinaturas Ed25519 com a chave pública lida do launcher. Usa o checkout da `main`, não o da tag. Publicações do próprio workflow (com `GITHUB_TOKEN`) não disparam o evento de release; a execução diária as cobre.
- `verificar_release._consultar_api` ganhou o parâmetro `recurso` (padrão `releases`), reaproveitado pela conferência para o endpoint `compare`.
- Validação: Ruff; Pyright (3.10 e 3.12) nos arquivos alterados; 131 testes de release aprovados e 2 ignorados, incluindo 19 novos (`test_conferir_release.py`). Conferência real contra o GitHub aprovou a v0.15.0; a primeira execução real recusou `v0.09` (zero à esquerda), corrigido. O teste com tag descartável foi bloqueado pelo modo automático; o usuário testou o ruleset com `git push origin :refs/tags/v0.08`, recusado pelo GitHub (GH013, "Cannot delete this tag"), e a tag permaneceu intacta.
- A chave privada não estava em `%LOCALAPPDATA%\MainERP\signing\ed25519-private.pem` (busca por nome no perfil do usuário sem resultado). Secrets não podem ser lidos pela API, mas são entregues aos workflows.

### Recuperação da chave de assinatura e secret no environment

- Decisão do usuário: recuperar a chave atual em vez de rotacioná-la (a rotação exigiria rodar o instalador em cada cliente para trocar o launcher).
- Par RSA-4096 temporário gerado no PC, fora do repositório. Workflow de uso único numa branch temporária (`chore/recuperar-chave-assinatura`, sem PR) leu o secret do repositório, criptografou com `openssl pkeyutl` (OAEP/SHA-256) e publicou só o texto cifrado (512 bytes) como artefato de 1 dia; o log não contém a chave. O mesmo comando e a decifração foram testados antes com uma chave descartável.
- Decifrada localmente: a chave confere com `CHAVE_PUBLICA_ED25519_B64` do launcher e foi gravada no local documentado (acesso só do usuário, sistema e administradores). Secret `MAINERP_ED25519_PRIVATE_KEY` criado no environment `release` a partir do arquivo, sem exibição.
- Limpeza: artefato, execução do workflow, branch remota e local, worktree, par RSA e arquivo cifrado apagados.
- Pendente: o usuário guardar a chave no gerenciador de senhas e em mídia offline; remover o secret do nível do repositório depois da próxima release publicada pelo environment. Só então os workflows antigos e outras branches ficam sem a chave e o item do ROADMAP pode ser marcado.

## 2026-12-03

### Publicação da release 0.15.0

- PR #48 integrado (`df86105`); tag anotada `v0.15.0` criada sobre esse commit. O workflow Release passou em 2m13s, já com `actions/checkout@v6` e `actions/setup-python@v6`, e publicou a 0.15.0 como `latest` (sem rascunho nem pré-release) com os seis artefatos.
- Conferência: download anônimo dos seis artefatos (HTTP 200); SHA-256 do ZIP igual ao `version.json` e do `.pyz` igual ao `instalador.sha256`; assinaturas Ed25519 do ZIP e do `.pyz` válidas com a chave pública do launcher.
- Atualização online: instalação isolada da 0.14.0 (`git archive v0.14.0`, Python 3.15, `MAINERP_DATA` de teste, URL padrão do manifesto) com cópia de um banco real no esquema 4. Ao fim do instalador, o launcher baixou a 0.15.0 do GitHub, verificou e instalou (runtime com PyQt6 6.12.1 e `PyQt6-Pdf` 6.140.1). Aberta pelo launcher, criou `.ok` e `pre_migracao_v4_para_v7`, migrou para o esquema 7 com integridade e chaves estrangeiras OK, mesmo número de linhas em todas as tabelas e nenhum erro no log. A pasta do teste, com as cópias dos dados, foi apagada.

### Preparação da release 0.15.0

- Versão definida como 0.15.0 (MINOR: devoluções, vale-troca, visualizador de PDF e relatórios novos, compatíveis com a API em desenvolvimento). Migrações 5 a 7: o banco passa ao esquema 7, que a 0.14 não abre; a nota foi incluída em "Alterado" do CHANGELOG, como na 0.13.0.
- CHANGELOG: `[Unreleased]` virou `[0.15.0] - 2026-12-03`. Corrigida a contradição da barra de ações, que citava um botão Pesquisar removido (só restou a dica "Pesquisar (Ctrl+F)" no campo de busca). A extração das notas no formato do workflow retornou 66 itens.
- `release.yml` passou a usar `actions/checkout@v6` e `actions/setup-python@v6`, como `quality.yml` e `windows-ui.yml`, pendência registrada em 2026-12-02. Só é exercitado pelo envio da tag (confirmado na publicação acima).
- `docs/publicar_release.md`: o passo 4 mandava `git push origin main`, que a proteção da `main` recusa; agora descreve a branch `release/` com pull request e a tag sobre a `main` atualizada.
- Validação: `criar_release.py --verificar-tag v0.15.0` válida e tag inexistente. `verificar.bat` com `MAINERP_DATA` isolado: Ruff OK; pytest 1013 aprovados, 1 ignorado e 1 falha conhecida (`test_inicializacao_mostra_novidades_uma_vez`, subprocesso 0xC0000005), que passou 5 de 5 vezes isolada. Pacote local gerado e conferido: 155 arquivos, fontes e licença, visualizador, ícones usados, `PyQt6-Pdf` nos requisitos, sem bancos, chaves, testes ou cache. A atualização 0.14.0 → 0.15.0 com banco real está na entrada abaixo; depois dela a `main` só recebeu documentação.

### Teste de atualização da 0.14.0 para a `main` (futura 0.15.0)

- Instalação isolada da 0.14.0 (`git archive v0.14.0` + `instalar.py --destino ... --sem-atalhos`, `MAINERP_DATA` de teste, atualização online desativada) com cópia de um banco real (esquema 4, 173 clientes, 362 vendas). Pacote local 0.15.0 gerado da `main` (`APP_VERSION` alterada só na cópia) e aplicado pelo launcher instalado (`--somente-atualizar`): 20 s, runtime novo com `PyQt6-Pdf` 6.140.1, fontes e ícones novos, 0.14.0 mantida. A 0.15.0 abriu pelo launcher (`.ok` criado) e migrou o banco de 4 para 7, com `pre_migracao_v4_para_v7` idêntico ao banco anterior.
- Mesmo roteiro de alterações nas duas versões, pelas funções que as telas usam (cliente novo e editado, produto novo, venda à vista com desconto, crediário 3x com entrada, recebimento de parcela nova e antiga, cancelamento). "Original + alterações na 0.14 + migração" e "original + migração + alterações na 0.15" ficaram idênticos, exceto `created_at` dos recebimentos.
- Migração 4 → 7: nenhuma linha perdida, integridade e chaves estrangeiras OK. A migração 7 deixou 0 de 301 vendas no crediário com diferença entre total e entrada + recebido + parcelas (antes 29): 28 últimas parcelas ajustadas em 1 a 4 centavos e um recebimento acima do total reduzido (venda 47, de 159,92 para 70,00), conforme a decisão de 2026-12-02.
- Restauração (preparar + aplicar + abrir, na ordem da inicialização): backup da própria versão na 0.14 e na 0.15 voltou idêntico; backups `.zip` e `.db` da 0.14 restaurados na 0.15 foram aceitos e migrados, iguais à atualização; backups da 0.15 na 0.14 foram recusados sem alterar o banco em uso. O launcher não escolhe a 0.14.0 com o banco no esquema 7, nem com a 0.15.0 marcada como ruim.
- Observações: a 0.14 recusa o backup mais novo com a mensagem "Arquivo de backup corrompido ou inválido", que não indica a causa. O Python 3.12 do PC de desenvolvimento é `3.12.0rc3`; com ele o pip não instala o `cffi` exigido pelo `cryptography` e o instalador falha. O teste usou Python 3.13.
- Não testado: alterações clicando na interface (a interface só foi aberta na migração), devoluções e vale-troca na 0.15, atualização online assinada, instalação em Windows novo e impressão. A pasta do teste, com cópias dos dados, foi apagada.

### Comprovante de recebimento no padrão novo (Fase C3)

- `print_comprovante_recebimento.py` no formato dos demais: `buscar_dados_comprovante_recebimento(pagamento_id, recebido_centavos=None)` (`DadosComprovanteRecebimento`), `desenhar_comprovante_recebimento` e a fachada `PrintComprovanteRecebimento.gerar_comprovante(pagamento_id, recebido_centavos, pasta_destino)`, que continua lançando `ErroERP` (a tela mostra a mensagem). Nome do arquivo mantido (`comprovante_recebimento_<número>_<hora>.pdf`).
- Decisões aprovadas: o número do comprovante é o id do registro em `duplicatas_pagas` (antes era o id da parcela em aberto, apagada no recebimento); os valores mostram a parcela, o recebido e o saldo em aberto da venda após o pagamento; reimpressão fica para outra tarefa.
- `Duplicata._registrar_pagamento` devolve o id do registro e `Duplicata.marcar_como_paga` devolve o id do pagamento desta parcela (antes `True`; a tela e os testes só testavam se era verdadeiro). `Duplicata.dados_pagamento(id)` reúne em centavos os dados do comprovante, com o saldo em aberto da venda; substitui `buscar_dados_cliente_venda`, removida por ficar sem uso.
- O valor recebido vem da tela: quando o excedente quita outras parcelas, ele é registrado nelas e o registro desta parcela fica só com o restante; o comprovante mostra o valor informado, como antes. Sem esse valor, usa o registrado.
- A tela (`recebimento_view_actions`) deixou de montar o dicionário de dados: `_processar_recebimento_com_retorno` devolve o número do pagamento e `_imprimir_comprovante_direto` recebe esse número e o valor em centavos.
- Validação: no banco fictício (cópia), recebimentos normal, com excedente (quitando a parcela seguinte) e parcial geram PDFs com os mesmos dados do comprovante antigo (cliente, venda, parcela, valor recebido, datas e forma) e o saldo igual a `saldo_devedor_venda`. `test_comprovante_recebimento.py` (6 testes, inclusive o fluxo da tela); `test_view_data_models.py` passou a conferir `dados_pagamento`.

### Comprovante de devolução no padrão novo (Fase C3)

- `print_devolucao.py` no formato dos demais: `buscar_dados_comprovante_devolucao` (`DadosComprovanteDevolucao`, a partir de `Devolucao.dados_comprovante`, que já reunia os dados registrados), `desenhar_comprovante_devolucao` e a fachada `PrintDevolucao.gerar_comprovante`. Mantido o contrato próprio da fachada: falhas sobem como `ErroERP` (as telas Devoluções e Vendas mostram a mensagem, como "Devolução não encontrada."), em vez de devolver `None`; mantido também o nome do arquivo (`comprovante_devolucao_<id>_<hora>.pdf`).
- `ModeloPdf.assinatura(rotulo)` em `padrao_pdf.py`: linha centralizada com o rótulo embaixo, mantida junto com o espaço acima.
- Sem decisões pendentes: o comprovante já mostrava os dados como registrados na devolução e a moeda em formato brasileiro. Mudanças visíveis: cabeçalho e quadros do padrão, linha de total nos itens, ressarcimento em grade de totais (com "Abatido nas parcelas" no lugar de "Abatido de parcelas"), aviso do vale e observação em quadros próprios; sem o número da devolução repetido no corpo.
- Validação: nas 3 devoluções do banco fictício (Pix com observação, abatida nas parcelas, vale + Pix), os valores em reais e os textos principais (forma, vale, "Cancelada", aviso, assinatura) dos PDFs antigos e novos são iguais. `test_comprovante_devolucao.py` (4 testes); o teste do ressarcimento em vale e Pix (`test_vale_troca.py`) passou a conferir o texto do PDF em vez de espiar a `Table` do ReportLab.

### Comprovante de condicional no padrão novo (Fase C3)

- `print_condicional.py` no formato dos demais: `buscar_dados_comprovante_condicional` (`DadosComprovanteCondicional`, em centavos, `None` se não existe), `desenhar_comprovante_condicional` e a fachada `PrintCondicional.gerar_comprovante`, com a assinatura usada por `CondicionalView`. O SQL saiu do módulo: usa `Condicional.buscar_por_id` (os itens ganharam `cor` e `tamanho` no dicionário, sem mudar a ordem usada pela tela; o comprovante ordena por nome, como antes) e `Condicional.buscar_nome_cliente`; reaproveita `ROTULOS_SITUACAO` e `SEM_CLIENTE` do relatório. Removidos `buscar_itens_condicional_detalhados`, `_get_nome_cliente`, `_formatar_data`, `_limitar_texto` e as constantes de cor.
- Decisões do usuário (2026-12-03): aplicar o desconto (o total passa a ser o de `Condicional.calcular_total`, do relatório e da confirmação de conversão; antes ignorava `desconto_centavos`) e nome do arquivo com o número (`condicional_<id>_<cliente>.pdf`; antes `CONDICIONAL_<cliente>_<data>.pdf`, que colidia).
- `nome_para_arquivo` foi para `padrao_pdf.py`, usado pelos comprovantes de venda e de condicional (era `_limpar_nome_arquivo` repetido nos dois).
- Mudanças visíveis: coluna Total por item e linha de total, nomes sem corte (antes 45 caracteres), observação em quadro, totais com quantidade de peças, subtotal, desconto e total, valores em formato brasileiro.
- Validação: comparação com o código anterior (Git) nas 42 condicionais do banco fictício: mesmos itens, subtotal e cliente; o total novo é igual ao do relatório de condicionais e ao de `calcular_total` em todas, inclusive nas 12 com desconto. `test_comprovante_condicional.py` (4 testes); `test_money_reports` lê o comprovante pelos dados novos.

### Comprovante de pedido no padrão novo (Fase C3)

- `print_pedido.py` no formato dos demais: `buscar_dados_comprovante_pedido` (`DadosComprovantePedido`, em centavos, `None` se o pedido não existe), `desenhar_comprovante_pedido` e a fachada `PrintPedido.gerar_comprovante`, com a assinatura usada por `PedidoView`. O SQL saiu do módulo: itens por `DatabaseUtils.buscar_itens_pedido` (estava sem uso; ganhou cor, tamanho e referência no fim da linha e a anotação de retorno), fornecedor por `Fornecedor.buscar_por_id`; reaproveita `ROTULOS_SITUACAO` e `SEM_FORNECEDOR` do relatório de pedidos. Removidos `PrintPedido.buscar_itens_pedido` e `_get_nome_fornecedor`.
- Sem decisões pendentes: os itens só mudam com o pedido pendente e o total gravado é sempre produtos − desconto + frete (`criar_pedido`/`atualizar_pedido`); o nome do arquivo já tinha número e hora. Mantidos situação, data de recebimento e observação; o total vem do pedido e o valor dos produtos, dos itens, como antes.
- Mudanças visíveis: nome, cor, tamanho e referência sem corte (quebram linha), linha de total com peças, observação em quadro próprio, totais sem cores e em formato brasileiro, situação acentuada.
- Correção aprovada pelo usuário (commit `fix:` próprio): `PedidoUtils.receber_pedido` gravava `data_recebimento = date('now')`, em UTC, enquanto `criar_pedido` usa `date('now', 'localtime')`; depois das 21h (UTC−3) o recebimento ficava com a data do dia seguinte. Passou a usar a hora local; os pedidos já recebidos não são alterados. Era o único `date('now')` sem `localtime` no código (os `created_at` com `CURRENT_TIMESTAMP` são padrões do esquema e não mudaram). `test_recebimento_grava_a_data_local` só detecta o erro quando roda depois das 21h.
- Validação: banco fictício com 4 pedidos criados pelas funções do aplicativo (pendente com desconto, frete e observação; recebido; cancelado com nome de produto e fornecedor longos; 48 itens, 2 páginas). Comparação com o código anterior (Git) nos 40 pedidos: mesmos itens, valor dos produtos, desconto, frete, total, fornecedor e situação. `test_comprovante_pedido.py` (5 testes); `test_money_reports` lê o comprovante pelos dados novos.

### Comprovante de venda no padrão novo (Fase C3)

- `print_venda.py` no formato dos relatórios: `buscar_dados_comprovante_venda` (`DadosComprovanteVenda`, em centavos, `None` se a venda não existe), `desenhar_comprovante_venda` e a fachada `PrintVenda.gerar_comprovante`, com a assinatura usada por `VendaView`. O SQL saiu do módulo: itens por `VendaRepository.buscar_itens_venda_detalhados`, cliente por `Cliente.buscar_por_id`, e consultas novas nos modelos: `Duplicata.vencimentos_por_parcela`, `ValeTroca.pago_ao_registrar_venda` (só os usos, sem o estorno do cancelamento) e `Devolucao.listar_da_venda` (mesma descrição do ressarcimento de `listar`). Removidos `gerar_relatorio_vendas_periodo` (sem uso), `buscar_itens_venda_detalhados`, `buscar_parcelas_venda`, `_get_nome_cliente` e `_limitar_texto`.
- Decisões do usuário (2026-12-03): o comprovante mostra "apenas os dados no momento da venda, a forma de pagamento que foi feita e as parcelas criadas", sem situação atual nem pagamentos das parcelas; devoluções com "os dados do momento da devolução"; vale-troca nos totais; nome do arquivo com o número da venda (`venda_<id>_<cliente>.pdf`; antes `VENDA_<cliente>_<data>.pdf`, que colidia).
- Parcelas criadas: recebimentos parciais (`_aplicar_diferenca`) e devoluções alteram `valor_parcela_centavos` e podem criar parcelas novas, e as pagas guardam só o valor do momento do pagamento. Os valores são refeitos por `Duplicata.dividir_em_parcelas` (extraída de `criar_parcelas`, que passou a usá-la, com `PRAZO_ENTRE_PARCELAS`) a partir de `valor_financiado` (reserva: total − vale − entrada, para bancos sem o valor). Os vencimentos não mudam e vêm das parcelas guardadas; só os que faltarem são calculados a partir da 1ª. Limitação: se uma versão antiga dividiu as parcelas de outro modo, o comprovante mostra a divisão atual.
- Mantida a situação da venda (Concluída, Parcelada, Cancelada), que o comprovante antigo já mostrava duas vezes: uma venda cancelada continua identificada.
- Outras mudanças visíveis: coluna Total por item e linha de total, valores em formato brasileiro, um só total (antes "TOTAL DA VENDA" e "TOTAL A PAGAR" repetidos), "Pago em <forma>" quando parte foi paga com vale, logo proporcional.
- Correção: `VendaRepository.buscar_itens_venda_detalhados` pedia `p.codigo_barras`, coluna que não existe no esquema; só funcionava no teste, que criava a coluna. No aplicativo só `Venda.get_itens` a chamava, sem uso, por isso a falha não aparecia. A coluna saiu da consulta.
- Validação: banco fictício com 3 vendas acrescentadas pelas funções do aplicativo (crediário com desconto, vale, entrada, recebimento parcial e devolução; Pix com vale e devolução ressarcida em vale e Pix; venda paga só com vale e cancelada). Comparação com o código anterior (Git) nas 81 vendas: mesmos itens, subtotal e total; nas 34 vendas no crediário sem alteração posterior, parcelas refeitas iguais às guardadas (número, valor e vencimento). `test_comprovante_venda.py` (6 testes); `test_money_reports` lê o comprovante pelos dados novos.

### Relatório de produtos no padrão novo (Fase C3)

- `print_produto.py` no formato dos demais: `buscar_dados_relatorio_produtos` (`DadosRelatorioProdutos`/`LinhaProduto`, em centavos), `desenhar_relatorio_produtos` e a fachada `PrintProduto.gerar_relatorio_com_filtros`, com a assinatura usada por `ProdutoView`.
- O SQL saiu do módulo: o fornecedor vem de `Produto.buscar_todos` (que já traz o nome pelo `LEFT JOIN`), no lugar de uma consulta por produto (`_get_fornecedor_por_id`). Removidos `gerar_relatorio_produtos` (só usado pela fachada), `calcular_lucro_percentual`, `calcular_markup_percentual`, `calcular_valor_estoque` e os métodos de título e filtros; `ProdutoUtils` (tela) não muda.
- Decisões do usuário (2026-12-03): tirar lucro e markup dos relatórios (a coluna "Lucro %" saiu; a tela continua com as suas colunas); gerar o PDF com o aviso quando nenhum produto passa nos filtros (antes devolvia `None` e o visualizador mostrava falha); ordenar por nome com `chave_alfabetica`, como a tela. E, sobre a orientação: "o que for necessário, faça em paisagem". Em retrato, as dez colunas exigiam quebrar nome e fornecedor em várias linhas (protótipo descartado); o relatório usa `paisagem=True`.
- Outras mudanças visíveis: quadro de filtros (situação, estoque e ordenação), subtítulo com a situação e o estoque, "Valor em estoque" em formato brasileiro (antes "R$ 1234.56"), linha de total com peças e valor em estoque, Totais com quantidade de produtos, peças e valor em estoque (custo).
- Validação: banco fictício com 18 produtos acrescentados (inativos, sem estoque, custo zero, sem fornecedor, nomes acentuados e longos). Comparação com o código anterior (Git) em 90 combinações de estoque, situação, campo e direção de ordenação: mesma seleção, valores e fornecedor; mesma ordem exceto em 8 ordenações por nome (diferença só nos acentos, conferida); 10 combinações sem produtos, que antes não geravam o PDF. `test_relatorio_produtos.py` (11 testes).

### Relatório de recebimentos no padrão novo (Fase C3)

- `print_relat_recebimento.py` no formato dos demais: `buscar_dados_relatorio_recebimentos` (`DadosRelatorioRecebimentos`/`LinhaRecebimento`, em centavos), `desenhar_relatorio_recebimentos` e a fachada `PrintRelatRecebimento.gerar_relatorio`, que agora devolve `None` em caso de erro (antes levantava `ErroERP`; `mostrar_pdf` explica a falha). O quarto parâmetro passou de `cliente_id` (a tela sempre mandava `None`) para `cliente_busca`, o texto do filtro de cliente.
- O SQL saiu do módulo: a lista vem de `Duplicata.buscar_para_recebimento`, a mesma da tela, que ganhou no fim o valor recebido (`None` nas parcelas em aberto; as posições usadas pela tela não mudaram), e o total de parcelas de `Duplicata.contar_parcelas_por_venda`.
- Os filtros da tela (`_validar_status_filtro`, `_validar_data_filtro` e a busca por nome) foram para `domain/utils/recebimento_utils.py` (`filtrar_recebimentos`), usado pela tela e pelo relatório, que passam a selecionar as mesmas parcelas. `chave_alfabetica` foi para `domain/utils/helpers.py`, com reexportação em `ui/table_items.py`, para o relatório não importar a interface. `descrever_periodo` saiu do relatório de pedidos para `padrao_pdf.py`.
- Decisões do usuário (2026-12-03): tirar a coluna ID, que misturava ids de `duplicatas` e `duplicatas_pagas` (a parcela é identificada por venda e "n/total"); mostrar o valor original da parcela, sem coluna de recebido (o recebido fica só nos totais); aplicar o filtro de cliente da tela; mostrar a forma de pagamento só nas parcelas pagas.
- Outras mudanças visíveis: retrato (antes paisagem); situação Aberta, Vencida ou Paga; linha de total da coluna Valor; Totais com parcelas e valores em aberto, vencidos e pagos, recebido e total geral (em aberto + recebido, a mesma conta de antes). "Vencidas" usa a data local, como a tela; o SQL antigo usava `date('now')`, em UTC. Ordem: data de referência (vencimento nas abertas, pagamento nas pagas), nome do cliente sem acentos e número da parcela; antes o desempate no mesmo dia usava a data da venda nas parcelas em aberto.
- Validação: banco fictício com 36 vendas parceladas acrescentadas (três clientes, um com acento, parcelas vencidas, a vencer e pagas, recebido diferente do original, três formas, pagamento sem data). Comparação com o código anterior (Git) em 64 combinações de período (inclusive aberto) e situação, sem filtro de cliente: mesma seleção, valores, recebido, forma e totais em aberto e recebido; a sequência de datas é igual em todas, e a ordem muda só no desempate em 37. `test_relatorio_recebimentos.py` (17 testes); `test_money_reports.py` e `test_duplicata.py` ajustados.

### Relatório de condicionais no padrão novo (Fase C3)

- `print_relat_condicional.py` no mesmo formato: `buscar_dados_relatorio_condicionais` (`DadosRelatorioCondicionais`/`LinhaCondicional`, em centavos), `desenhar_relatorio_condicionais` e a fachada `PrintRelatCondicional.gerar_relatorio_por_periodo`, com a assinatura usada pela tela.
- O SQL saiu do módulo: a lista vem de `Condicional.buscar_todas` (a consulta da tela: mesmas colunas e contagem de linhas de itens), o total de cada condicional de `Condicional.buscar_por_id(...).calcular_subtotal_centavos()` menos o desconto, sem ficar negativo (a mesma conta da tela, que o relatório repetia com SQL próprio), e o nome do cliente filtrado de `Condicional.buscar_nome_cliente`. Período, situação e cliente continuam filtrados em Python, como antes; o filtro "Ativas" inclui condicionais sem situação gravada.
- Ordem: data decrescente e número (antes, só número decrescente). "Itens" continua contando as linhas de itens, não as peças.
- O banco fictício da C1 tinha a situação "aberta", que o sistema não grava (os valores são "ativa", "devolvida" e "convertida"); corrigido no script de comparação antes de gerar o "antes".
- Validação: comparação com o código anterior (Git) no banco fictício com 42 condicionais no período (dois clientes, três situações, devolução prevista ausente, descontos, uma condicional sem itens e com desconto): 45 combinações de período, situação e cliente com a mesma seleção, itens e totais. Totais do PDF antes e depois iguais (42 condicionais, 102 itens, R$ 12.322,60). `test_relatorio_condicionais.py` (10 testes); `test_money_reports.py` ajustado.

### Relatório de pedidos no padrão novo (Fase C3)

- `print_relat_pedido.py` no formato do relatório de vendas: `buscar_dados_relatorio_pedidos` (`DadosRelatorioPedidos`/`LinhaPedido`, em centavos), `desenhar_relatorio_pedidos` e a fachada `PrintRelatPedido.gerar_relatorio_por_periodo` com a assinatura usada por `PedidoView`.
- O SQL saiu do módulo: `_buscar_pedidos_completos` era uma cópia de `Pedido.buscar_para_listagem` (mesma consulta, filtros e ordem), que passa a ser usada. O nome do fornecedor filtrado vem de `Fornecedor.buscar_por_id`. Datas vazias continuam significando período aberto; o quadro de filtros mostra "A partir de", "Até" ou "Todos" (antes, "Período:  a ").
- Defeito encontrado ao gerar o "antes": com qualquer pedido com observação no período, o relatório falhava (`ValueError` do ReportLab: o estilo das observações usava `Helvetica-Italic`, nome inexistente; o correto é `Helvetica-Oblique`). Existia desde a reestruturação de 2026-11-07 e não era coberto por teste. A migração elimina o estilo; o "antes" visual foi gerado numa cópia do banco fictício sem observações.
- Mudanças visíveis: retrato; fornecedor com o nome completo (antes cortado em 50 caracteres); situação sem cores (antes verde, vermelho e laranja) e desconto sem vermelho, pelo padrão para impressão; coluna "Produtos" (antes "Subtotal") com total na linha final; seção Totais com contagem por situação, produtos, descontos, frete e valor total; observações em seção própria, com o número do pedido. Fornecedor ausente aparece como "Fornecedor não informado" (antes provocaria erro).
- Validação: comparação com o código anterior (Git) no banco fictício com 36 pedidos (dois fornecedores, três situações, frete, desconto, observações): 72 combinações de período (inclusive aberto), fornecedor e situação com a mesma seleção, ordem e valores. Totais do PDF antes e depois iguais (36 pedidos; 10/18/8; produtos R$ 165.357,00; descontos R$ 147,05; frete R$ 300,00; total R$ 165.509,95). `test_relatorio_pedidos.py` (9 testes); `test_money_reports.py` e `test_pedido_model.py` ajustados para a função nova.

### Relatório de vendas no padrão novo (Fase C3)

- Primeiro relatório migrado. `print_relat_venda.py` passou a ter `buscar_dados_relatorio_vendas` (dados em centavos, `DadosRelatorioVendas`/`LinhaVenda`), `desenhar_relatorio_vendas` (só layout, com `ModeloPdf`) e a fachada `PrintRelatVenda.gerar_relatorio_por_periodo`, com a mesma assinatura usada por `VendaView`.
- O SQL saiu do módulo: a busca reaproveita `VendaRepository.buscar_vendas_com_filtros` (período e cliente no SQL, colunas em centavos e nome do cliente), e o nome do cliente filtrado vem de `Cliente.buscar_por_id`. Antes o relatório lia todas as vendas do banco e filtrava em Python. Situação e forma de pagamento continuam filtradas por igualdade com o valor gravado, como antes (o filtro "Concluída" não inclui as vendas parceladas, e, sem filtro, as canceladas entram nos totais).
- Removidos `_buscar_vendas_com_cliente`, `gerar_relatorio` (só usado pela fachada) e `_formatar_data`; `data_br` foi para `padrao_pdf.py`, para os próximos relatórios.
- Mudanças visíveis, dentro do padrão aprovado: retrato, quadro de filtros (período, cliente, situação e pagamento), moeda brasileira, linha de total com descontos e total (antes o "TOTAL:" ficava sob a coluna Parcelas), seção Totais com quantidade, descontos, ticket médio e valor total, rótulos "Crediário" e "Concluída" no lugar dos valores gravados. Ordem: data decrescente e número (a da tela de vendas); antes, só número decrescente.
- Validação: comparação com o código anterior (lido do Git) no banco fictício da C1 com 42 vendas (dois clientes, venda sem cliente, canceladas, parceladas e descontos): as 216 combinações de período, cliente, situação e forma de pagamento selecionaram as mesmas vendas, com os mesmos totais, descontos e nome do cliente. PDFs antes e depois conferidos renderizados (mesma quantidade e total: 42 vendas, R$ 147.531,96). Ruff; Pyright basic (3.12 e 3.10); `test_relatorio_vendas.py` (6 testes) e testes de `data_br`; `test_money_reports.py` ajustado para a função nova.

### Padrão visual dos PDFs e componentes compartilhados (Fase C2)

- Decisões do usuário (2026-12-03): um primeiro protótipo (cabeçalho com filete azul, tabelas com linhas zebradas) foi recusado; o usuário enviou como referência um pedido de compra de outro ERP e pediu menos fundos, impressão econômica e retrato sempre que possível. Aprovados: o segundo protótipo (seções emolduradas com barra de título, grade de rótulo e valor, tabelas com grade completa, cabeçalho em caixas repetido em toda página, rodapé paginado), a fonte Source Sans 3 e a moeda no formato brasileiro em todos os PDFs.
- Fonte: comparadas Noto Sans e Source Sans 3, ambas SIL OFL 1.1, com acentuação completa e algarismos de largura igual. A Source Sans 3 é cerca de 12% mais estreita, o que ajuda os relatórios de paisagem a caberem em retrato. Arquivos oficiais da Adobe (`adobe-fonts/source-sans`, branch `release`), normal e negrito, em `mainerp/reports/fontes/` com a licença; o ReportLab embute só os caracteres usados (comprovante de 1 página: ~37 KB).
- `mainerp/reports/padrao_pdf.py`: `fontes()` (registro único, com Helvetica e log se os arquivos faltarem), `moeda`/`moeda_centavos` e `ModeloPdf` com as seções `campos`, `tabela`, `totais` e `texto` e o método `gerar`. O título da seção fica na primeira linha da própria tabela (com `repeatRows=2`), porque um `KeepTogether` com a tabela inteira jogava a seção para a página seguinte. Textos do usuário são escapados antes de virar `Paragraph`.
- "Página X de Y" usa a receita usual do ReportLab: o canvas guarda o estado de cada página e só desenha cabeçalho e rodapé em `save()`. O método interno `Canvas._startPage` não está nos stubs; é chamado por `getattr` (com `noqa: B009`), sem `type: ignore`.
- `instalador/criar_release.py`: tupla `FONTES`, incluída quando `padrao_pdf.py` existe, com a mesma recusa a links simbólicos e a arquivos ausentes dos ícones; vale também para o instalador `.pyz`, que reaproveita a lista. `.gitattributes`: `*.ttf binary`.
- Nenhum relatório usa o módulo ainda; a migração, um por vez, é a Fase C3. Por isso não há entrada no CHANGELOG.
- Validação: Ruff; Pyright basic (3.12 e 3.10) nos arquivos novos e no `criar_release.py`; 16 testes novos (`test_padrao_pdf.py`: moeda, fonte e reserva Helvetica, paginação e repetição do cabeçalho em 3 páginas, texto com `<` e `&`, retrato e paisagem, tabela vazia, empresa ausente, sem logo, logo inválido e textos longos); os testes de release passam a conferir que as fontes entram no pacote, byte a byte, e que a release é recusada sem elas. Suíte completa em dados isolados: 927 aprovados e 1 ignorado (antes do teste de release novo). PDFs de exemplo gerados com o módulo e conferidos renderizados, também em tons de cinza.

### Testes: queda intermitente no CI ao aplicar o tema

- O pytest do CI (Linux, offscreen) caiu com falha de segmentação em `QApplication.setStyleSheet`, chamado por `aplicar_tema` na preparação de `test_config_view` (2 de 4 execuções seguidas; repetida, passou). Não reproduziu no Windows.
- Causa provável, confirmada em parte: a `ConfigView` criada nos testes continua viva após perder a última referência e só é destruída pelo coletor de ciclos do Python (verificado com `weakref`). Se a coleta ocorre durante o `setStyleSheet`, que percorre todos os widgets e executa código Python, um widget é destruído no meio do percurso.
- `tests/conftest.py` ganhou uma fixture automática que executa `gc.collect()` ao fim de cada teste, levando a coleta para um ponto seguro. A suíte ficou cerca de 35 s mais lenta no Windows (909 aprovados, 3 ignorados). A eficácia só pode ser confirmada pelas execuções do CI.

### Visualizador de PDF integrado (Fase C1)

- Decisões do usuário (2026-12-03): protótipo testado e aprovado; aprovada a dependência `PyQt6-Pdf` (afeta instalador e runtimes).
- `mainerp/ui/dialogs/visualizador_pdf.py`: `VisualizadorPdf` com os contornos do protótipo para o Qt 6.12; zoom inicial pela orientação (retrato: página inteira; paisagem: largura); `imprimir_documento` limita a renderização a 300 dpi (`DPI_IMPRESSAO`).
- `abrir_pdf` tenta o visualizador e, se `QtPdf` não importar, o arquivo não carregar ou houver exceção, abre no leitor externo (`ExportUtils.abrir_arquivo`). `mostrar_pdf` substitui o tratamento repetido em Vendas, Condicionais, Devoluções, Pedidos, Produtos e Recebimentos: abre o documento sem a mensagem com o caminho, explica a falha quando o gerador devolve `None` (antes "Arquivo salvo em: None") e, se nada abrir, informa o caminho.
- Removidas a cópia `ProdutoView._abrir_arquivo` e, em commit próprio, `RecebimentoView.imprimir_comprovante`, sem uso (montaria o comprovante sem CPF e endereço).
- Classe QSS `icone` para botões só com ícone (o `min-width` de 70 px impedia botões compactos). Ícones Lucide 0.468.0 `chevron-left`, `chevron-right`, `zoom-in`, `zoom-out`, `save` e `external-link`, convertidos para o formato de uma linha dos demais (a conversão foi conferida reproduzindo `printer.svg`), incluídos em `ICONES`.
- Pedido do usuário: o visualizador abre maximizado, pode ser minimizado e bloqueia o sistema enquanto estiver aberto (`ApplicationModal`; antes era não modal, uma janela por documento). Testado no Windows: a janela com dona minimizada vira uma faixa no canto inferior esquerdo, fora da barra de tarefas; sem dona, iria para a barra, mas o sistema ficaria visível e travado e o relatório poderia abrir em outro monitor. Por isso, minimizar o visualizador minimiza a janela principal (as janelas com dona somem junto) e, quando ela é restaurada, um filtro de eventos traz o visualizador de volta maximizado e ativo.
- Os botões do visualizador marcam o ícone com a propriedade `icone_listagem`, como as listagens, para `atualizar_icones_listagens` recolori-los na troca de tema com a janela aberta (antes ficavam na cor do tema anterior). O README deixou de citar etiquetas em PDF, que o sistema não gera.
- `requirements.txt`: `PyQt6-Pdf>=6.140,<6.141`. A numeração do pacote (e da `Qt6Pdf.dll`) não acompanha a do Qt; a faixa fica na versão testada, e a abertura externa cobre uma falha de importação.
- `# type: ignore[reportCallIssue]` nas chamadas `QTest.qWait` do teste novo (stubs do QTest, caso já previsto nas instruções).
- Validação: Ruff; Pyright basic (3.12 e 3.10) nos arquivos alterados; 906 testes aprovados e 3 ignorados em dados isolados, incluindo 19 novos (`test_visualizador_pdf.py`: navegação, zoom, busca, salvar cópia, impressão em PDF com intervalo e tamanho, abertura externa sem QtPdf e com arquivo inválido, avisos de `mostrar_pdf`, ícones). Capturas do diálogo real nos dois temas. Instalação isolada nova (`git archive` da branch + `instalar.py --sem-atalhos`, Python 3.15): o runtime recebeu PyQt6 6.12.1 e `PyQt6-Pdf` 6.140.1, a release trouxe os ícones e o módulo, e o visualizador carregou um PDF. Não testado: máquina Windows nova, atualização a partir da 0.14.0 instalada e impressoras reais (C4).
- Numa execução da suíte, `test_inicializacao_mostra_novidades_uma_vez` encerrou o subprocesso com violação de acesso (0xC0000005). Repetido 10 vezes nesta branch, passou todas; na `main`, falhou 1 em 10. Instabilidade anterior, sem relação com o visualizador; segue sem diagnóstico.

### Inventário dos relatórios em PDF (Fase C1)

- Levantados os 10 documentos de `mainerp/reports/` (5 comprovantes A4 retrato e 5 relatórios A4 paisagem): pontos de abertura, atalhos, página, logo, totais, saída e abertura. Registro completo em `docs/relatorios.md`.
- `QtPdf`/`QtPdfWidgets` não vêm no PyQt6 6.12: estão em `PyQt6-Pdf` e `PyQt6-Pdf-Qt6` (~5 MB instalados, sem WebEngine). A compatibilidade de versão fica para o protótipo do `QPdfView`.
- Problemas encontrados, não corrigidos: formato de moeda inconsistente, logo distorcido, desconto ignorado no comprovante da condicional, nome de arquivo repetido para o mesmo cliente no mesmo dia, "Arquivo salvo em: None" em falhas, ausência de reimpressão do comprovante de recebimento e código sem uso.
- Validação: os 10 PDFs foram gerados com dados fictícios em pasta de dados isolada (`MAINERP_DATA` no diretório temporário, esquema 7) e conferidos renderizados. Só documentação alterada; nenhum teste executado.

### Protótipo do visualizador com QPdfView (Fase C1)

- Diálogo independente, fora do repositório, em ambientes virtuais limpos (PyQt6 6.12.0 + `PyQt6-Pdf` 6.140.1, Python 3.15 e 3.10): navegação, zoom, ajuste à largura e à página, busca com destaque, salvar cópia, abrir externamente e impressão funcionaram com os 10 PDFs nos dois temas.
- Contornos do Qt 6.12: `jump` não rola dentro da página atual (rolagem calculada pela altura do conteúdo); `QSpinBox` com o QSS do app fica sem área de texto (usar `QLineEdit` com validador); o `min-width` do QSS impede botões compactos.
- A impressão pelo QtPdf é rasterizada; com o limite de 300 dpi, o arquivo enviado caiu de 13 MB para 1,4 MB em 2 páginas. Validada só com a saída em PDF do Qt.
- Ao fim do protótipo faltavam o uso interativo, uma instalação limpa e a aprovação da nova dependência; resolvidos na integração (acima). Detalhes em `docs/relatorios.md`.

### Cabeçalho da tela de novidades

- Decisão do usuário (2026-12-03): opção A dos protótipos (faixa da marca com o símbolo) com as etiquetas de contagem da opção C.
- `NovidadesDialog._criar_cabecalho`: faixa `novidades-faixa` em `nav_bg` com borda inferior de 3 px em `nav_indicator` (no tema escuro `nav_bg` quase se confunde com o fundo da janela), símbolo de `pixmap_simbolo_navegacao`, título, subtítulo, selo da versão e etiquetas. Janela passou de 650×500 para 650×540 para manter a área das notas.
- `resumir_novidades` conta os itens de primeiro nível de Adicionado, Alterado e Corrigido em todas as versões exibidas (singular e plural); outras categorias não geram etiqueta.

### Janela de restauração de backup redesenhada

- Decisão do usuário (2026-12-03): opção A entre três protótipos (lista ao lado e detalhes; assistente em 3 passos; lista com resumo), com a caixa de confirmação do assistente no lugar da mensagem em maiúsculas.
- `RestoreBackupDialog`: lista à esquerda (`QListWidget`, data amigável, origem e tamanho; abre com o mais recente selecionado) e cartão à direita com o resultado da verificação, a tabela "No backup / Hoje / Diferença" das tabelas de negócio (`TABELAS_COMPARADAS`), o aviso do que se perde e a confirmação, que habilita "Restaurar este backup". A verificação roda ao selecionar; uma seleção feita durante uma verificação fica pendente e resultados de um backup que já não está selecionado são descartados. Saíram o campo de caminho, o filtro, a tabela de tabelas internas e o botão "Verificar backup".
- `VerifyBackupThread` recebe o banco atual (opcional) e acrescenta `current_counts`, lidos com `contar_registros_atuais` em modo somente leitura; falha nessa contagem não impede a restauração.
- Correção: `_completar_informacoes_banco` usava `with sqlite3.connect(...)`, que não fecha a conexão. No Windows a cópia extraída do ZIP ficava presa, a pasta temporária não era apagada e cada verificação de ZIP registrava um erro no log (o backup continuava válido). Agora usa `contextlib.closing`.
- Estilos `faixa` (com estados acento/sucesso/erro) e `faixa-aviso` para as mensagens em destaque.

### Área da logo quadrada em Configurações

- A área de pré-visualização do cartão Logo passou de 160×90 para 120×120 (`LOGO_LADO`). A imagem continua reduzida sem distorção (`KeepAspectRatio`), com 5 px de folga em cada lado. Sem entrada no CHANGELOG: a tela redesenhada ainda não foi publicada.

### Foco da barra lateral com contorno contínuo

- Pedido do usuário: o item da barra lateral com foco (o último clicado, que normalmente é o selecionado) tinha contorno tracejado. `QPushButton[class="nav-button"]:focus` passou a usar borda `solid` de 1 px em `nav_indicator`; a seleção continua marcada pelo fundo `nav_active` e pela faixa de 3 px à esquerda. `docs/identidade_visual.md` atualizado.

### Campo de observação da devolução com duas linhas

- Em "Devolução da venda", Observação passou de `UpperCaseSelectAllLineEdit` para `QTextEdit` com altura fixa de duas linhas (`LINHAS_OBSERVACAO`), calculada pelo espaçamento da fonte, a margem do documento e as margens do campo. O texto quebra na largura do campo.
- Mantidos o comportamento anterior: maiúsculas e quebras de linha trocadas por espaço (`aplicar_maiuscula_widget`, como em `ObservacaoDialog`), limite de 200 caracteres (`LIMITE_OBSERVACAO`, aplicado no `textChanged`) e Tab para o próximo campo. O valor gravado é `toPlainText().strip()`.
- Sem entrada no CHANGELOG: a tela de devoluções ainda não foi publicada.

### Vale-troca: validação em cópia do backup real

- Cópia isolada de um backup real (esquema 4, 362 vendas, 173 clientes) com `MAINERP_DATA` próprio; o arquivo original não foi alterado. Ao abrir, o banco migrou de 4 para 7 com `pre_migracao_v4_para_v7` criado e nenhuma venda no crediário com diferença entre total e entrada + vale + parcelas em aberto + recebido.
- Roteiro pelas mesmas funções da tela de vendas (`Venda.salvar`, `salvar_itens_venda`, baixa de estoque, `Duplicata.criar_parcelas`), num cliente real, em 7 cenários: (1) devolução parcial de uma venda real à vista ressarcida em vale (vale emitido, item de volta ao estoque, comprovante gerado); (2) segundo vale do mesmo cliente; (3) venda com vale + Pix consumindo o vale mais antigo primeiro, com alteração e exclusão recusadas; (4) crediário 3x com vale e entrada em dinheiro, parcelas somando total − vale − entrada; (5) devolução total da venda 3, com a parte paga em vale voltando como vale e o restante em Pix ("Vale-troca + Pix" na listagem); (6) venda paga só com vale e `Venda.cancelar`, com estorno ao vale; (7) devolução de um item da venda 4 abatida das parcelas.
- Ao final: nenhum vale com saldo negativo, `integrity_check` e `foreign_key_check` OK, nenhuma divergência no crediário. 0 falhas.
- Limites: o cenário 6 usa `Venda.cancelar`, que não tem botão na tela (venda paga com vale é desfeita pela devolução); nenhum produto do backup tinha mais de 3 unidades, então o roteiro usou dois produtos. As telas novas foram conferidas pelo usuário no aplicativo.

### Vale-troca: passo 5 (parcelas e vales no cadastro de clientes)

- Ao editar um cliente, o diálogo ganha à esquerda o quadro "Em aberto", no mesmo arranjo do histórico de entradas de produtos, com as abas "Parcelas (N)" (venda, número, vencimento e valor, por vencimento) e "Vales (N)" (vale, emissão, venda de origem e saldo, do mais antigo). Cada aba mostra o total ou um texto quando não há registros; tabelas somente leitura com `configurar_interacao_listagem` e `fixar_altura_linhas`, abas no estilo central de `styles.py`. Cadastro novo continua sem o quadro.
- `ValeTroca.vales_em_aberto` lista os vales com saldo. Falha ao carregar os dados é registrada no log e mostra um aviso no quadro, sem impedir a edição do cliente.
- Visual conferido em capturas offscreen dos temas claro e escuro, a 100%: o quadro ocupa 2/5 da largura (mínimo de 360) para a coluna de vencimento não ser cortada, e a coluna "Parcela" passou a "Nº".
- Testes: lista de vales em aberto, quadro com parcelas e vales, sem pendências, cliente novo e falha ao carregar. Ruff, Pyright e 878 testes aprovados em bancos isolados.
- `test_inicializacao_aplica_restauracao_antes_da_interface` (abre o aplicativo num processo separado) falhou de forma intermitente durante ou logo após execuções da suíte completa nos passos 4 e 5. Isolado, passou em 35 execuções seguidas; a gravação do sinal de abertura ocorre antes do laço de eventos, sem corrida com o temporizador do teste. Sem causa identificada; tratado como instabilidade sob carga, a acompanhar no CI.

### Vale-troca: passo 4 (devolução de venda paga com vale)

- A simulação calcula `valor_vale_obrigatorio_centavos`: o menor valor entre o ressarcimento e o vale usado na venda que ainda não voltou em vales de devoluções anteriores (`ValeTroca.emitido_em_devolucoes_da_venda`). Essa parte volta sempre como vale, antes da parte livre; `valor_livre_centavos` é o restante.
- `registrar`: a forma só é exigida quando há parte livre; sem parte livre, a forma gravada é "Vale-troca". Um único vale por devolução recebe a parte obrigatória ou, se a forma escolhida for "Vale-troca", todo o ressarcimento. `forma_ressarcimento` guarda a forma da parte livre; a listagem mostra "Vale-troca + <forma>" quando há as duas partes, e `dados_comprovante` traz `valor_vale_centavos`.
- Comprovante em PDF com a forma combinada e as linhas "Em vale-troca" e "Em <forma>". O diálogo informa a parte paga com vale no resumo e na confirmação; quando todo o ressarcimento é obrigatoriamente em vale, as formas ficam desabilitadas com "Vale-troca" marcada.
- Com a decisão do passo 3, a devolução é a forma de desfazer uma venda paga com vale: a devolução total devolve ao vale exatamente o que foi pago com ele.
- Testes: venda à vista com vale e Pix, devoluções parciais (o vale volta primeiro e uma única vez), parte livre também em vale, venda paga só com vale, crediário com vale, diálogo e PDF. Ruff, Pyright e 874 testes aprovados em bancos isolados. Numa das execuções completas, `test_inicializacao_aplica_restauracao_antes_da_interface` falhou e passou ao repetir, isolado e na suíte completa, sem relação com a alteração.

### Vale-troca: passo 3 (estorno e bloqueios)

- Decisão (2026-12-03): a tela de Vendas não tem ação de cancelar (só Excluir e Devolver; `Venda.cancelar` existe apenas no modelo). O usuário decidiu não criar o botão: a venda paga com vale é desfeita pela devolução dos itens, e a parte paga com vale volta ao vale (passo 4).
- `ValeTroca.estornar_venda` devolve a cada vale o que ele pagou da venda (usos menos estornos anteriores), com movimentos `estorno`; `Venda.cancelar` o chama na mesma transação, junto com o cancelamento das parcelas e a devolução do estoque.
- Venda paga com vale não pode ser excluída (`_verificar_encerramento`, com mensagem que orienta a registrar a devolução) nem alterada (`_atualizar`). A chave estrangeira de `movimentos_vale.venda_id` continua como proteção adicional.
- Testes: estorno em dois vales, venda sem vale, bloqueio de exclusão e de alteração. Ruff, Pyright e 865 testes aprovados em bancos isolados.

### Vale-troca: passo 2 (uso na venda)

- Novo `mainerp/data/models/vale_troca.py` (`ValeTroca`) reúne emissão, uso, valor usado na venda e saldo do cliente; `Devolucao` passou a delegar a emissão e o saldo dos vales a ele.
- Uso: `ValeTroca.usar` abate o valor dos vales do cliente do mais antigo para o mais novo, um movimento `uso` (negativo) por vale, e recusa valor acima do saldo. `Venda` recebe `valor_vale`; ao inserir, a venda e os movimentos do vale são gravados na mesma transação (decisão F), e uma falha no vale impede a gravação da venda. Itens, estoque e parcelas continuam em gravações separadas, conforme a atomicidade adiada para depois da 0.15.0.
- Validações no modelo: o vale vai de zero ao total, exige cliente e só é aceito ao registrar a venda; a forma "Vale-troca" exige o vale igual ao total.
- Tela de pagamento: com saldo, mostra o quadro Vale-troca (saldo, "Usar do vale", sugerido com o menor valor entre saldo e total, e restante a pagar). Se o vale cobre o total, a forma de pagamento fica desabilitada e a venda é gravada como "Vale-troca". No crediário, o vale entra como parte da entrada: a entrada informada fica limitada ao restante e o financiado é total − vale − entrada. A entrada gravada continua sendo só o valor pago na forma de pagamento.
- Devolução no crediário: o valor pago passa a somar o vale usado na venda, para que a devolução não cobre de novo o que foi pago com vale. Como o restante será ressarcido (dinheiro ou vale) fica para o passo 4.
- Testes: novo `tests/test_vale_troca.py` (ordem de consumo, saldo insuficiente, transação da venda, forma "Vale-troca", validações, devolução no crediário e tela de pagamento). Os testes que abrem a tela de pagamento passaram a fixar saldo zero, para não consultar o banco padrão. Ruff, Pyright e 862 testes aprovados em bancos isolados; no nível `standard` do Pyright, `venda.py` mantém os 2 avisos de sobrescrita de método que já existiam.

### Vale-troca: decisões e passo 1 (emissão)

- Decisões do usuário, somadas às regras de 01/12: venda paga só com vale grava a forma "Vale-troca"; o vale pode ser usado no crediário, como parte da entrada, reduzindo o valor financiado; com vários vales, o mais antigo é consumido primeiro, sem escolha manual; na devolução de venda paga com vale, a parte paga com vale volta como vale e só o restante pode ser ressarcido em dinheiro, Pix ou cartão; venda que usou vale não pode ser alterada nem excluída, só cancelada, com estorno ao vale; o movimento do vale é gravado na mesma transação da venda; no formulário de clientes, um quadro como o de produtos, com abas de parcelas em aberto e de vales em aberto.
- Passos: 1 emissão na devolução; 2 uso na venda; 3 estorno no cancelamento; 4 devolução de venda paga com vale; 5 quadro no cliente. Não há migração nova: as tabelas `vales_troca` e `movimentos_vale` são da migração 5.
- Passo 1: "Vale-troca" passou a ser forma de ressarcimento (`Devolucao.FORMA_VALE`). Com valor a ressarcir, `registrar` cria o vale do cliente da venda e o movimento `emissao` na mesma transação da devolução; sem valor a ressarcir (crediário só com abatimento), nenhum vale é emitido. `dados_comprovante` traz `vale_id`, e o comprovante em PDF mostra o número do vale e as condições de uso. A confirmação do diálogo lembra que o vale é do titular, sem validade e não vira dinheiro.
- Testes: emissão e saldo, vários vales do mesmo cliente, ausência de vale em dinheiro e no crediário sem ressarcimento, reversão de toda a devolução em falha na emissão, PDF e diálogo. Ruff, Pyright (3.10 e 3.12) e 847 testes aprovados em bancos isolados.

### Aviso de produto sem estoque explica as reservas

- `Produto.listar_reservas_em_condicionais` devolve as condicionais ativas que reservam o produto (id, cliente, devolução prevista, quantidade), das mais antigas às mais novas, com o mesmo filtro de `buscar_quantidade_em_condicionais`.
- `mensagem_sem_estoque` (em `quantidade_dialog.py`, junto de `nome_com_variacao`) monta o aviso: sem estoque físico, a frase simples; com estoque todo reservado, lista até 5 condicionais e marca as atrasadas. A condicional em edição ou em conversão é ignorada, como no cálculo do disponível.
- As quatro mensagens repetidas (venda e condicional, busca e digitação do código) passaram a usar `_avisar_sem_estoque`. Na condicional, a ação é "incluído na condicional", não "vendido".
- O aviso de quantidade maior que o disponível ("Estoque insuficiente") não foi alterado.

## 2026-12-02

### Migração 7: saldos divergentes do crediário

- Decisão (2026-12-02): corrigir automaticamente as vendas antigas no crediário em que entrada + recebido + parcelas em aberto difere do total. Diferenças de até 5 centavos vão para a última parcela em aberto. Em venda sem parcelas em aberto com recebido acima do total, o excedente é eliminado: sai do valor recebido acima do original de cada parcela, da última para a primeira, sem ser transferido para outras vendas nem virar crédito.
- `_migracao_007_saldos_do_crediario` só altera dados (sem mudança estrutural). Ignora vendas canceladas, com devolução, com parcelas em estado diferente de `aberto`/`cancelado`, diferenças acima do limite com parcela em aberto, parcela que ficaria sem valor e excedente que não venha de recebimento acima do original. Bancos legados sem as colunas necessárias não são alterados. Cada ajuste vai para o log; o backup pré-migração continua sendo criado.
- Validação em cópia isolada do backup real (esquema 4 → 7): as 29 vendas divergentes foram corrigidas (28 por 1 a 4 centavos na última parcela e a venda 47, cujo recebimento de R$ 159,92 numa parcela de R$ 70,00 passou a R$ 70,00), nenhuma venda no crediário ficou divergente, as contagens das tabelas se mantiveram e `integrity_check` e `foreign_key_check` passaram. O total recebido registrado caiu R$ 89,92, conforme a decisão.
- O teste da migração 6 passou a fixar o esquema 6. Ruff, Pyright (3.10 e 3.12) e 837 testes aprovados em bancos isolados.

### Organização do repositório no GitHub

- Branches já integradas à `main` apagadas no GitHub e no PC (25 remotas), incluindo `ci/quality-checks` e `fix/windows-powershell-test-encoding`, cujo conteúdo já estava na `main`. PR #1 (`ci/windows-ui-dpi`) fechado: o workflow dele já estava na `main`. PR #15 integrado.
- Repositório: só merge commit (squash e rebase desativados) e branch remota apagada automaticamente após o merge. Ruleset "Qualidade da main": merge commit como único método e check "Interface Windows (125% e 150%)" obrigatório, além de Ruff e pytest.
- `.github/copilot-instructions.md` sincronizado com `CLAUDE.md` (faltavam as regras do Pylance, de edição de arquivos e de melhoria do código existente).
- `windows-ui.yml` passou a usar `actions/checkout@v6` e `actions/setup-python@v6`, como `quality.yml`. `release.yml` continua em v4/v5, porque só roda com tag e não pode ser validado por PR; atualizar na preparação de uma release.
- `.gitattributes` com `* text=auto`: o repositório já guardava todos os textos com LF, então nada foi renormalizado; a regra só torna explícito o comportamento.
- Novo modelo de PR (`.github/pull_request_template.md`) e seção "Fluxo no GitHub" em `docs/desenvolvimento.md`.

### Tela Configurações redesenhada

- Decisões do usuário: página única em cartões (Empresa e Logo à esquerda; Backup e restauração, Aparência e Devoluções à direita), sem modo Editar, tema aplicado com reinício, mais informações de backup, cartão próprio para a logo e endereço separado em partes.
- Título "Configurações" com `class="title"`, como nas outras telas; saíram o ícone, o subtítulo, os botões Editar/Cancelar/Salvar, "Salvar tema" e "Salvar prazo" e os estilos `configuracao-title` e `modoEmpresa`.
- Campos sempre editáveis. `_estado_atual()` é comparado com o estado salvo; havendo diferença aparece a barra "Há alterações não salvas" (`config-barra-salvar`), com Descartar e "Salvar alterações", que grava empresa, prazo e tema de uma vez. CNPJ, telefone e CEP são comparados pelos dígitos. Se o prazo ou o tema não forem gravados, a escolha fica na tela e a barra continua visível.
- `confirmar_saida()` pergunta (Salvar, Descartar ou Cancelar) ao trocar de tela pela navegação (`MainWindow._selecionar_aba`) e ao fechar o sistema (`closeEvent`). A pergunta fica em `perguntar_saida`, substituída nos testes.
- Tema em botões de opção. Ao salvar outro tema, o sistema oferece reiniciar: sai com o código 100, que o launcher já usa para reabrir após restaurar backup. A mensagem de `reiniciar_aplicacao` (sem launcher) ficou genérica.
- Backup: último backup (manual ou automático, `ultimo_backup()` em `backup_dialog.py`, agora usada também pela tela Sobre), quantidade de cópias automáticas e último backup manual, atualizados ao exibir a tela. Botões "Fazer backup agora", "Restaurar…" e "Abrir pasta de backups" (`pasta_backups_automaticos()`), com largura pelo texto.
- Logo: prévia clicável, "Escolher imagem…" (recusa arquivos que não abrem como imagem) e "Remover", desativado sem logo; a remoção só vale ao salvar.
- Endereço: migração 6 (aditiva) adiciona `logradouro`, `numero`, `complemento`, `bairro`, `cidade`, `uf` e `cep` à tabela `empresa` (`COLUNAS_ENDERECO_EMPRESA`). `empresa.endereco` continua sendo o que os PDFs leem e passa a ser montado pelas partes (`Empresa.endereco_montado`, ex.: "RUA A, 10, SALA 2 - CENTRO - SANTOS/SP - CEP 11010-000"), então os relatórios não mudaram. O texto antigo não é dividido na migração: a tela o coloca em Logradouro e mostra uma orientação para separar.
- `Empresa.buscar` usava `SELECT *` com argumentos posicionais; passou a listar as colunas que existem na tabela, para não quebrar com colunas novas nem com bancos de esquema anterior (os testes de relatórios usam bancos nos esquemas 3 e 4).
- Prazo de devolução: o número ficava encostado na borda e o campo largo demais. `_ajustar_recuo_campo_numerico` saiu de `produto_dialog.py` para `ajustar_recuo_campo_numerico` em `mainerp/ui/formulario.py` (o padding do QSS não chega ao editor interno do spin box) e é usado nos dois lugares; a largura do campo é medida para três dígitos depois de `ensurePolished()`, porque antes dele a fonte ainda não é a do tema.
- `test_campo_data` falhava na CI (janela que não ficava ativa e, depois, falha de segmentação). Causa: os testes de fechamento em `test_automatic_backup.py` e `test_manual_backup.py` usavam `monkeypatch.setattr(app, "quit", ...)` na instância do QApplication; ao desfazer, o monkeypatch grava na instância o método original, que referencia a própria instância, e esse ciclo fazia o coletor de lixo destruir o QApplication (o teste com threads de backup disparava a coleta). Os testes seguintes usavam um aplicativo destruído. Agora `quit` é substituído na classe `QApplication`.
- Testes: `tests/test_config_view.py` (novo, substitui os testes da tela em `test_themes_ui.py`) e migração 6 em `test_database_migrations.py`. As janelas falsas de `test_automatic_backup.py` e `test_manual_backup.py` ganharam `config_view`.
- No Windows em modo offscreen sem `QT_QPA_FONTDIR`, os botões do backup ficam 64 px menores que o `sizeHint` e o teste de largura falha; com as fontes do Windows ou na plataforma nativa passa.

### Tela Sobre redesenhada

- Decisões do usuário: três abas, texto de apresentação aprovado, sem o nome do desenvolvedor na tela, pasta de dados fora do texto copiado para o suporte, histórico com as 5 últimas versões.
- Cabeçalho com o símbolo (`pixmap_simbolo`, novo em `splash_pluma.py`, que divide o recorte com `pixmap_simbolo_navegacao`), nome, lema e selo da versão com a data do CHANGELOG. Estilos `sobre-*` no QSS central (`styles.py`).
- Abas: Visão geral (apresentação, seis funcionalidades com ícone, suporte com e-mail na cor de acento do tema, legível também no escuro), Novidades (notas da versão atual; "Ver histórico de versões" mostra as 5 últimas publicadas, sem [Unreleased]) e Informações técnicas (versão, esquema do banco, último backup manual ou automático, sistema operacional, Python/Qt/PyQt, pasta de dados com "Abrir pasta de dados").
- "Copiar informações" (também na Visão geral) põe na área de transferência um texto para o e-mail de suporte, sem a pasta de dados, e confirma ao lado do botão. Funções puras testáveis: `notas_da_versao`, `historico_recente`, `coletar_informacoes`, `texto_para_suporte`.
- Texto corrigido em relação ao protótipo: o recebimento de pedido atualiza só o estoque (não o custo), conforme `pedido_utils.py`.
- Testes em `tests/test_about_updates_dialog.py`. Validação: Ruff, Pyright `basic` (3.10) e 813 testes aprovados (3 pulados).
- Incidente: a primeira versão do teste de `coletar_informacoes` rodou no processo do pytest sem `MAINERP_DATA` e abriu o banco real do PC de desenvolvimento (`%LOCALAPPDATA%\MainERP\dados\erp.db`), aplicando a migração 5 (não publicada; só cria tabelas). O sistema gerou `pre_migracao_v4_para_v5_20261202_194813.db`. O teste passou a substituir `_esquema_banco` e `_ultimo_backup`. Com autorização do usuário, o banco v5 foi guardado como `erp_v5_migrado_por_teste_20261202.db` e o `pre_migracao_v4_para_v5_20261202_194813.db` (esquema 4, `integrity_check` ok, mesmas 351 vendas) voltou a ser o `erp.db`.

### Campos de data com máscara

- Novo `CampoData` (`mainerp/ui/formulario.py`), usado nos 14 campos de data: filtros de período de Vendas, Pedidos, Condicionais, Devoluções e Recebimentos, relatórios de Vendas e Condicionais, data prevista da condicional, primeiro vencimento do pagamento e data do recebimento. Placeholder "DD/MM/AAAA" e limite de 10 caracteres ficam no componente.
- Seleção ao entrar: por teclado, `focusInEvent` seleciona tudo. Por clique, o Qt posiciona o cursor no `mousePressEvent` depois do foco e desfaz a seleção (por isso o `SelectAllLineEdit` existente não seleciona ao clicar); o `CampoData` guarda que o foco veio do mouse e seleciona de novo nesse clique. Os cliques seguintes posicionam o cursor normalmente.
- Máscara própria em vez de `setInputMask`: a máscara do Qt deixa o texto como "//" quando vazio, o que quebraria as verificações `if data and not validar_data(data)` dos filtros, e prende o cursor nas posições fixas. `formatar_data_digitada` usa só os dígitos (até 8) e insere as barras (`12112026` → `12/11/2026`); separador digitado (`/`, `-`, `.`, espaço) após dia ou mês de um dígito completa o zero (`1/5/2026` → `01/05/2026`); AAAA-MM-DD colado é convertido. A barra só aparece quando há dígito depois dela (ou foi digitada), para o Backspace funcionar sem travar. O cursor é mantido pelo número de dígitos antes dele.
- Ao sair do campo, ano de dois dígitos vira 20AA. Só reage a edições do usuário (`textEdited`); textos definidos pelo programa não mudam. A validação continua em cada tela.
- Testes em `tests/test_campo_data.py` (formatação, digitação, Backspace, correção no meio, campo cheio, ano curto, seleção por teclado e por clique). O teste do clique falha sem o `mousePressEvent`. `QTest.qWaitForWindowActive` recebeu `# type: ignore[reportCallIssue]` pelo mesmo motivo do `keyClick`.
- `SelectAllLineEdit` (`domain/utils/helpers.py`) recebeu a mesma correção do clique, e `CampoData` passou a herdar dele em vez de repetir o código. Vale também para `UpperCaseSelectAllLineEdit` (campos de Produto, Fornecedor e observação da devolução). Teste do clique para as duas classes.
- Validação: Ruff, Pyright `basic` (3.10) nos arquivos alterados e 782 testes aprovados (3 pulados).

### Data inválida em vermelho em todos os campos de data

- Levantamento: já marcavam a data inválida os filtros de Vendas, Pedidos, Condicionais, Devoluções e Recebimentos (ao filtrar) e a data do recebimento (em tempo real). Não marcavam: primeiro vencimento do pagamento, data prevista da condicional e as datas dos relatórios de Vendas e de Condicionais.
- A validação passou para o `CampoData`: a cada mudança de texto, inclusive o inicial, o campo usa `marcar_campo_invalido` com `DICA_DATA_INVALIDA` quando o texto não vazio não é uma data DD/MM/AAAA válida (incompleta, 31/02, 29/02 fora de ano bissexto, mês 13). Vazio não é erro; obrigatoriedade e intervalo continuam com cada tela. As validações das telas continuam e chegam ao mesmo estado.
- `recebimento_dialog.py`: removidos `_validar_data_input` e o `validar_data_input` "para compatibilidade" (sem uso), que repetiam a validação.
- Testes em `tests/test_campo_data.py`: datas válidas e inválidas, correção removendo o destaque, texto inicial, os campos dos diálogos que não tinham validação e uma verificação de que nenhum arquivo cria campo com placeholder "DD/MM/AAAA" fora do `CampoData`.
- Validação: Ruff, Pyright `basic` (3.10) nos arquivos alterados e 808 testes aprovados (3 pulados).

### Campos numéricos só por digitação

- Pedido: o usuário informa o valor exato digitando, sem girar o número. As setas já estavam ocultas pelo tema (QSS `width: 0`); `setButtonSymbols(NoButtons)` não foi usado porque, com o QSS, reduz o editor interno a um pixel (comentário em `produto_dialog.py`). O que ainda alterava o valor eram a roda do mouse, ↑/↓, PgUp/PgDn e "Step up/down" do menu de contexto.
- `configurar_digitacao_numerica` (`domain/utils/helpers.py`): passo zero (`setSingleStep(0)`), que neutraliza todos esses caminhos de uma vez e funciona também nos campos criados pelo `QInputDialog`, onde não dá para trocar a classe; e um filtro de eventos que seleciona o valor ao entrar, inclusive pelo clique (o editor interno é do Qt, então a reseleção é feita ao soltar o botão do clique que deu o foco). Marcado com a propriedade `digitacaoNumerica` para não instalar o filtro duas vezes.
- `SelectAllSpinBox` e `SelectAllDoubleSpinBox` aplicam a configuração no construtor (preços e estoque do produto, valor recebido, entrada do pagamento, prazo de devolução). Também configurados: número de parcelas do pagamento e, por `digitar_valor_no_dialogo` (`quantidade_dialog.py`), os diálogos de quantidade, preço de venda, valor de compra e desconto de venda e de condicional. Os `setIntStep`/`setDoubleStep` desses diálogos saíram, porque redefiniriam o passo.
- Testes em `tests/test_campo_numerico.py` (setas, roda, `stepBy`, clique, segundo clique, Tab, diálogo com passo definido, configuração repetida); 8 deles falham sem a configuração.
- O editor interno é obtido com `findChild(QLineEdit)`, não com `lineEdit()`: esse método é protegido no `QAbstractSpinBox`, e o PyQt6 6.12.1 do CI recusou a chamada nos campos criados pelo Qt (`QInputDialog`) com "no access to protected functions", o que derrubaria os diálogos de quantidade, preço e desconto. O PyQt6 6.12.0 local aceitou a chamada, por isso o erro só apareceu no CI.
- Validação: Ruff, Pyright `basic` (3.10) nos arquivos alterados e 796 testes aprovados (3 pulados).

### Diálogos de seleção com os filtros das telas

- Selecionar Cliente, Fornecedor e Produto passaram a usar a barra de filtros das telas (`criar_barra_filtros`, com a lupa de `adicionar_icone_busca`, extraída de `configurar_modelo`): busca só pelo nome, buscas específicas (Código F3 e CPF/CNPJ ou CNPJ F4; em Produtos, ID F3, EAN F4, Referência F5, Cor e Tamanho), "Limpar filtros" com `EstadoFiltros` e primeira linha selecionada (`acompanhar_selecao`). Antes, um campo único procurava em nome, documento, telefone, e-mail, cor etc.
- "Mostrar inativos" ficou de fora: os diálogos alimentam vendas, condicionais e pedidos e só oferecem registros ativos; incluí-lo mudaria regra de negócio. F1 continua abrindo o cadastro.
- Lógica compartilhada em `listagem_modelo.py`, usada pelas telas e pelos diálogos: `filtrar_por_nome`, `filtrar_por_codigo`, `filtrar_por_digitos` (ignora pontuação), `filtrar_por_texto`, e as listas de Cor/Tamanho (`criar_lista_filtro`, `preencher_lista_filtro`, `filtrar_pela_lista`, `chave_tamanho`), que saíram de `produto_view.py`. Clientes e Fornecedores passaram a usar os mesmos filtros de código e documento. A EAN dos diálogos compara só dígitos; a busca por EAN da tela Produtos não mudou.
- `fornecedor_selection_dialog.py` está entre os arquivos antigos fora do padrão do Ruff: só os trechos alterados foram formatados. Pyright `basic` (3.10) sem erros nos 9 arquivos alterados ou criados.
- Altura das linhas: o Selecionar Fornecedor não usava `fixar_altura_linhas` (linhas na altura padrão do Qt, mais altas) e o Selecionar Cliente reajustava as linhas para 21 px após cada filtro. Os três passaram a usar `DIMENSOES.altura_linha` (22 px), como as telas.
- Botões "OK"/"Cancelar": já saem em português no programa, porque `app.py` instala a tradução `qtbase_pt_BR` e o tradutor vive durante `app.exec()`. O "Cancel" visto antes vinha de capturas feitas por script sem essa tradução; as capturas passaram a carregá-la, como o programa.
- Testes em `tests/test_dialogos_selecao.py`: barra e buscas de cada diálogo, nome sem acentos, código, documento, EAN, referência, cor e tamanho, avisos, Limpar e seleção do primeiro registro.

### Avisos do Pylance

- Com `diagnosticMode: workspace`, o painel Problemas não mostrava os erros dos testes; a consulta arquivo por arquivo (nível `basic`) encontrou 21 erros em três arquivos de teste e 1 em `print_devolucao.py`. `mainerp/`, `instalador/`, `publicacao/` e os demais testes estavam limpos.
- `print_devolucao.py`: o logo passa por variável local antes do `io.BytesIO`, porque o `getattr(...)` no `if` não estreita `empresa.logo` para fora de `None`. Sem mudança de comportamento; o teste do comprovante passou a gerar o PDF também com logo e confere que a imagem entra no arquivo.
- `planejar_abatimento` recebe `Sequence` em vez de `list`: a função só lê as parcelas, e a lista dos testes (`str` no vencimento) não era aceita como `list[... str | None ...]`, que é invariável.
- `test_barra_acoes.py` ganhou `_texto`, que confere a célula antes de ler o texto (o mesmo de `test_devolucao_registro.py`); a lista do combo é conferida antes do uso.
- `QTest.keyClick` recebeu `# type: ignore[reportCallIssue]`, como já ocorria em `test_pagamento_dialog.py`: os stubs do PyQt6 declaram os métodos do `QTest` sem `@staticmethod`, e o Pylance trata o widget como `self`. Passar o modificador explicitamente não resolve.
- Validação: Ruff e 749 testes aprovados (3 pulados); nenhum diagnóstico de erro ou aviso nos arquivos analisados.
- `CLAUDE.md` (seção 6) passou a descrever esses casos, a verificação dos diagnósticos por arquivo e regras para criar e editar arquivos (UTF-8 sem BOM, finais de linha, formatação só dos arquivos alterados). `.github/copilot-instructions.md` não foi alterado.
- Pyright 1.1.414 instalado e incluído em `requirements-dev.txt` para conferir o projeto inteiro pela linha de comando (nível `basic`, com configuração temporária fora do repositório). Encontrou o que o painel não mostrava: em `condicional_view_filters.py`, `_parse_data` usava `hasattr(val, "strftime")`, que não estreita o tipo, e a comparação de datas aparecia como `date <= float`. Passou a usar `isinstance` com `datetime` e `date` (os únicos tipos com `strftime` que chegam ali; do banco vem texto), e `_parse_data`/`_converter_data` declaram `date | None`. Teste novo cobre `datetime`, `date`, texto e valores inválidos.
- Com `pythonVersion` 3.10 (mínimo do projeto), `test_restore_pending.py` atribuía `sqlite_errorcode`, que só existe desde o 3.11; o teste apenas simula o atributo e recebeu `# type: ignore[reportAttributeAccessIssue]` com comentário (`setattr` com nome fixo é recusado pelo Ruff, B010). O aplicativo já lê o atributo com `getattr`.
- Resultado: Pyright `basic` sem erros em 3.12 e 3.10; Ruff e 750 testes aprovados (3 pulados).

### Produtos: filtros de cor e tamanho

- Listas Cor e Tamanho na barra de filtros de Produtos, montadas com os valores dos produtos carregados (respeitam "Mostrar inativos"). Cor e tamanho são texto livre no cadastro: valores iguais sem acentos e caixa viram uma opção; vazios ficam de fora. Cores em ordem alfabética; tamanhos por `chave_tamanho` (RN, PP, P, M, G, GG, XG… depois números crescentes e o restante em ordem alfabética).
- Combinam com a busca por nome; entram em `EstadoFiltros` e voltam a Todas/Todos em "Limpar filtros". Ao recarregar, a opção escolhida é mantida se ainda existir. As buscas por ID, EAN e Referência continuam independentes.
- Cores apareciam na lista de tamanhos e vice-versa. Leitura e gravação usam cor e tamanho nos campos certos; a causa está nos dados: há produtos cadastrados com os valores trocados. O cadastro pedia Tamanho antes de Cor, ordem inversa à de todas as tabelas (Cor, Tamanho), o que favorece a troca. O cadastro passou a pedir Cor antes de Tamanho (também na navegação por Enter e Tab). Os dados existentes não foram alterados: podem ser localizados pelos próprios filtros e corrigidos no cadastro.
- Listas suspensas: no Fusion a lista aberta ignorava `maxVisibleItems` e crescia até mostrar todos os itens. `combobox-popup: 0` no QSS (todas as listas) limita a altura e mantém a rolagem; Cor e Tamanho mostram 10 linhas. O item passou de 28 px com margem para `altura_linha` (22 px) com 2 px de preenchimento: 10 linhas ocupam 266 px. Em Cor e Tamanho, a lista aberta acompanha o maior item.
- Larguras mínimas na barra de Produtos (busca 170 px, Cor 120 px, Tamanho 70 px, espaçamento 8 px): com 200 px na busca, "Referência (F5)" era cortado e a janela passava de 1366 px. Conferido em 1366 px sem cortes; a largura mínima da janela ficou em 1302 px.

### Filtros: barras simples e buscas por nome, código e número

- Avaliada a troca do painel de filtros por uma janela aberta por botão: descartada, porque esconderia filtros ativos (principal causa de "sumiu um registro") e tornaria mais lento o uso mais comum (digitar o nome).
- As molduras "Filtros" e "Ações" viraram barras sem título (`criar_barra`); `configurar_modelo` localiza a barra de ações pelo `objectName`. Removido o botão Pesquisar (Ctrl+F continua) e o separador que o acompanhava.
- `EstadoFiltros` registra os valores de abertura e habilita "Limpar filtros" só quando algo difere; `atualizar_limpar_filtros` recalcula quando a lista volta ao filtro normal sem mudança de campo. Corrigidos dois desvios do Limpar: Condicionais ia para "Todos" (abre em "Ativas") e os cadastros não desmarcavam "Mostrar inativos".
- O campo de busca procura só pelo nome (Clientes, Fornecedores e Produtos procuravam também em CPF, telefone, e-mail, preço, cor etc.), com `chave_alfabetica` em todas as listagens, inclusive Recebimentos.
- `BuscaEspecificaDialog` foi para `ui/dialogs/busca_especifica_dialog.py` (Produtos o reimporta). `adicionar_busca_especifica` cria botão e atalho: Clientes Código (F3) e CPF/CNPJ (F4); Fornecedores Código (F3) e CNPJ (F4), comparando só dígitos; Vendas, Pedidos, Condicionais e Devoluções Nº (F3). A busca por número confere primeiro em todos os registros; se encontrar, limpa nome, status e período (a lista carregada passa a incluí-lo e as ações por seleção funcionam) e mostra só o registro. A busca por código e documento nos cadastros respeita "Mostrar inativos", como a de Produtos.
- Erro corrigido durante a implementação: em Devoluções, `_preencher_tabela` (slot de `textChanged`) ganhou parâmetro e recebia o texto digitado como linhas; a exceção num slot encerra o processo no PyQt6. Separado em `_preencher_tabela()` e `_exibir_linhas(linhas)`.
- Campos de busca das telas de movimento com largura mínima (220 px; 250 px em Pedidos) para não cortar o texto de ajuda.
- Testes: barras sem moldura, Limpar conforme filtros, Condicionais voltando a "Ativas", buscas por nome, código e CPF em Clientes, nome em Produtos, número em Pedidos (fora do período e de outro status) e em Devoluções (banco isolado).

### Cabeçalho das listagens simplificado

- Títulos "Gestão de …" e "Gerenciamento de …" passaram a ser só o nome da tela, igual ao da barra lateral.
- Removido o texto entre parênteses das telas de movimento (quantidade, período, status, cliente): repetia o rodapé e os filtros e tinha plurais errados ("1 vendas"). Saíram `_atualizar_label_info` de Vendas, Condicionais, Pedidos e Recebimentos e `_descrever_periodo` de Devoluções.
- Removido o subtítulo acima da grade nas oito listagens. A classe `subtitle` continua no total do diálogo de devolução.
- Clientes, Produtos e Fornecedores: o aviso "(Mostrando apenas ativos - F11 para inativos)" virou a caixa "Mostrar inativos (F11)" nos filtros. F11 alterna a caixa, que recarrega a lista.
- Caixa de marcação: o indicador marcado era um quadrado preenchido igual ao da opção única. Ganhou visto branco (`icons/check-indicador.svg`, incluído em `ICONES` de `criar_release.py`); o QSS não recolore imagens, então um teste confere que o traço é igual a `button_semantic_text`. A borda do indicador vazio passou de `border` (cerca de 1,6:1 no fundo branco) para `border_input`, com borda de foco ao passar o mouse ou focar. As opções únicas continuam quadradas, pendentes de decisão.
- ROADMAP: registrada a ideia de alertas que pedem ação no cabeçalho.
- Testes: cabeçalho só com o nome, caixa e F11 alternando inativos, cor do visto; o teste da listagem de Devoluções deixou de verificar o subtítulo e o período removidos.

## 2026-12-01

### Seleção ao abrir e ordem alfabética

- Clientes e Fornecedores abriam com a seleção fora do topo. O banco devolve os registros por nome; o Qt tornava a primeira linha preenchida a atual e a tela reordenava depois (por ID decrescente), levando a seleção junto com o registro. Como havia seleção, `acompanhar_selecao` não a movia. Ao trocar de tela, `MainWindow._selecionar_aba` chama `selecionar_topo(view)`, que seleciona a primeira linha depois da recarga e da ordenação. Outras recargas (após editar, por exemplo) não forçam o topo, preservando a restauração da seleção em Produtos.
- Ordem padrão alfabética pelo nome em Clientes, Fornecedores, Produtos e Selecionar Produto (antes, ID decrescente). Selecionar Cliente e Selecionar Fornecedor não ordenam pela grade e passam a ordenar a lista ao carregar. `chave_alfabetica` (`ui/table_items.py`) ignora acentos e caixa: a comparação do Qt e do SQLite usa o código do caractere e poria "ÁLVARO" depois de "ZECA". A coluna Nome usa `TextoTableWidgetItem`, também ao clicar no cabeçalho.
- Testes: chave alfabética, `selecionar_topo` e Clientes em ordem alfabética com a primeira linha selecionada. Conferido na janela principal com banco isolado e nomes acentuados. Ruff e 736 testes aprovados (3 pulados).

### Barra lateral reorganizada

- Problemas: item ativo pouco distinto (sobretudo no tema escuro, `nav_hover` sobre `nav_bg`), ícone colado ao texto, nomes em maiúsculas, "CONDICIONAL" no singular, nove itens sem agrupamento, título "PLUMA" sem o símbolo e com divisória clara demais, foco como retângulo parecido com seleção e "SOBRE" isolado.
- Cabeçalho com o símbolo Pluma (`pixmap_simbolo_navegacao` em `splash_pluma.py`, mesmo SVG da splash, recortado e com as cores da navegação) e a marca "Pluma". Seções Movimento, Cadastros e Sistema; Configurações, Sobre e a versão no rodapé. A ordem de `nav_buttons` foi mantida, pois cada posição corresponde ao índice da tela no `stacked_widget`.
- Nomes com inicial maiúscula e "Condicionais" no plural. `icone()` ganhou `folga` (espaço transparente à direita), porque o QSS não controla a distância entre ícone e texto do `QPushButton`.
- Tokens novos `nav_active`, `nav_indicator` e `nav_section`. Contrastes: texto ativo 9,1:1 (claro) e 11,7:1 (escuro); faixa 4,6:1 e 5,9:1; seções 6,7:1 e 8,0:1.
- Testes: contraste dos tokens novos; a faixa do item ativo é conferida em `nav_indicator`. O teste de navegação, no Windows, aponta `QT_QPA_FONTDIR` para as fontes do sistema: sem isso o `offscreen` local mede o texto com caixas ("Configurações" = 169 px, contra 84 px na Segoe UI). No CI (Ubuntu) nada muda.

### Largura da coluna Cor

- A coluna Cor das seis tabelas de produtos (listagem de Produtos, seleção de produto e diálogos de Venda, Condicional, Pedido e Devolução) tinha 110 ou 120 px e cortava cores longas. Passou a usar `LARGURA_COLUNA_COR` (180 px) de `ui/tabela.py`, para caber 20 caracteres em maiúsculas.
- Medição na fonte das tabelas (Segoe UI 11 px): cores reais de 20 caracteres ocupam até cerca de 142 px. Com 160 px, a seleção de produto, que usa a margem comum de 6 px por lado, ainda cortava "MARROM CHOCOLATE MED"; com 180 px nenhuma das cinco amostras foi cortada nas cinco tabelas capturadas.
- Teste: a coluna Cor das tabelas tem a largura da constante. A medição do texto não entrou no teste porque a plataforma `offscreen` não carrega a Segoe UI.

### Botões neutros, perigo leve e primeira linha selecionada

- Botões neutros (padrão e `secondary`) tinham fundo quase igual ao da janela e ao do desabilitado e pareciam inativos. Passaram a `info_bg` com borda `info_border` e `selection_bg` sob o mouse; o hover do `secondary` antes não aparecia, porque a regra da classe vinha depois de `:hover` com a mesma especificidade. O desabilitado ficou plano: `surface_disabled` claro mudou de `#E1E7EE` para `#F5F7FA` (o escuro já diferia).
- `danger` deixou de ser sólido: fundo `danger_bg`, borda `danger_border`, texto e ícone `danger_text`, borda `danger_text` sob o mouse.
- `acompanhar_selecao` seleciona a primeira linha quando há linhas e nenhuma seleção (ao abrir, filtrar, recarregar ou após `clearSelection` dos handlers). Antes, `auto_select_first` do mixin só agia na rolagem do mouse.
- Testes: contraste de `text_primary` sobre `info_bg` e `selection_bg` nos dois temas; a borda esperada do botão em `test_controles_retos_e_interacoes_com_fusion` passou a `info_border`; os testes da barra conferem a primeira linha selecionada e os botões desabilitados com a lista vazia. As telas foram conferidas em imagem nos dois temas com banco isolado.

### Barra Ações padronizada

- Problemas encontrados nas 8 listagens: até cinco cores por barra (amarelo de atenção em Imprimir, Reativar e Marcar Devolvida; dois ou três botões azuis), ordem diferente em cada tela, ações destrutivas em vermelho sólido coladas nas demais, nomes desiguais, Pesquisar entre as ações e botões sempre ativos, mesmo sem seleção.
- `configurar_modelo` recebe `acoes`, `destrutivas` e `saidas` (`Acao`: botão, ícone, atalho, dica) e monta a barra: principal em azul, fluxo neutro, separador, destrutiva em vermelho sólido, espaço, Pesquisar, separador e saídas neutras. As classes passaram a ser definidas só aí; um item não informado na barra gera erro. Nomes curtos (Editar, Imprimir, Relatório), com o nome completo e o atalho na dica. O ícone `file-text` (Lucide 0.468.0, ISC) identifica Relatório e foi incluído em `ICONES` de `criar_release.py`.
- Delete aciona a ação destrutiva apenas com a grade em foco e enquanto o botão está em `danger`.
- `acompanhar_selecao` reavalia as ações quando a seleção ou as linhas mudam, agrupando as chamadas em um `QTimer` de 0 ms para rodar após o preenchimento da grade. As regras repetem as dos handlers, que continuam validando: Condicionais exige status `ativa` para Editar, Converter, Marcar Devolvida e Excluir; Pedidos exige `pendente` para Editar e não `recebido`/`cancelado` para Receber e Cancelar; Recebimentos exige duplicata não paga.
- Clientes, Fornecedores e Produtos usam um único botão (`definir_ativacao`): Inativar para registro ativo e Reativar para inativo.
- Devoluções: a ajuda "use Devolver em Vendas" foi para o cabeçalho, porque a barra só aceita botões.
- Corrigido `TotalRegistros`: ao destruir uma listagem, o modelo avisava a limpeza e o rodapé consultava a tabela já em destruição, derrubando o processo. Não ocorria no uso normal (as telas vivem até o fechamento); apareceu nos testes. O rodapé passou a contar pelo próprio modelo.
- Testes em `tests/test_barra_acoes.py`: ordem, cores, dicas e separadores; recusa de item fora do padrão; Delete só na grade e no modo destrutivo; alternância Inativar/Reativar; ativação conforme seleção em Clientes e conforme status em Condicionais e Pedidos, com o formato real das tuplas de `buscar_todas` e `buscar_para_listagem` (a primeira versão tratava as condicionais como objetos e deixava os botões sempre desabilitados). As 8 listagens também foram conferidas com um banco isolado: sem seleção, as ações dependentes ficam desabilitadas; com seleção, habilitadas. Ruff e 732 testes aprovados (3 pulados). As barras foram conferidas em imagem no tema claro; a navegação real no Windows a 100% não foi feita.

### Classes visuais sem estilo

- 11 classes atribuídas por `setProperty("class", ...)` não tinham seletor em `styles.py`, então não mudavam a aparência. Decisão por classe: `subtitle` (títulos das listagens e total da devolução) ganhou cor principal, tamanho médio e peso 500; `valor-total` (resumo de Venda, Pedido e Condicional) ganhou cor principal, tamanho médio e negrito; `error` ganhou borda e fundo de perigo.
- Removidas 44 marcações sem efeito: `clean-group`, `form-group` (o estilo global de `QGroupBox` já atende), `info-label` (o rótulo já usa `definir_estado_visual`), `configuracao-header-logo`, `valor-desconto` e `valor-frete` (não são estados, sem cor semântica). `primary-button`/`secondary-button` do aviso de recebimento passaram a `primary`/`secondary`.
- A data inválida nos filtros de Vendas, Pedidos, Condicionais e Recebimentos e no diálogo de recebimento bloqueava o filtro sem indicação visível. As cinco cópias de `_marcar_campo_erro`/`_limpar_campo_erro` foram trocadas por `marcar_campo_invalido` em `ui/formulario.py`, que também mostra a dica "Data inválida. Use DD/MM/AAAA." e restaura a dica anterior ao limpar.
- Devoluções alinhadas ao modelo das listagens: a data inválida também fica destacada; a grade ganhou o subtítulo "Devoluções"; o texto ao lado do título mostra o período, e não a quantidade, que já aparece no rodapé; Pesquisar fica à esquerda, e a ajuda, junto de Imprimir Comprovante. No diálogo, Alterar quantidade passou a secundário (a única ação primária é Registrar devolução), e o aviso de simulação recusada usa o estado de erro. `definir_estado_visual` aceita `None` para voltar ao estilo normal.
- Pendente de decisão: as opções (`QRadioButton`) e as caixas de marcação (`QCheckBox`) usam o mesmo indicador quadrado preenchido e não se distinguem visualmente.
- Testes: toda classe usada em `mainerp/ui` precisa ter seletor no QSS; campo inválido nos dois temas (cor, dica e restauração); tamanho, peso e cor de `subtitle` e `valor-total`. Ruff e 723 testes aprovados (3 pulados). As telas não foram conferidas visualmente no Windows a 100%.

### Diálogo de devolução reformulado

- A tabela de itens passou a seguir as listagens e as tabelas de itens dos diálogos: somente leitura, `fixar_altura_linhas`, `configurar_interacao_listagem`, navegação por teclado e colunas fixas, incluindo cor e tamanho do produto. Os campos de quantidade dentro das células, mais altos que as linhas, foram removidos.
- A quantidade é informada pela janela padrão `solicitar_quantidade` (Enter, duplo clique ou Alterar quantidade, de zero ao disponível), com os botões Devolver tudo e Limpar; a quantidade escolhida aparece em negrito. O texto Cancelar é definido no botão, sem depender da tradução do Qt.
- Testes cobrem altura das linhas, ausência de campos nas células, abertura da quantidade por Enter e duplo clique e os botões de ação. Ruff e 721 testes aprovados; o diálogo foi conferido em imagem nos temas claro e escuro com uma venda de cópia do backup real.

### Janela de quantidade compartilhada

- Venda, condicional e pedido repetiam o mesmo `QInputDialog` de quantidade (tamanho fixo, botões da janela e recuo do campo). O código passou para `ui/dialogs/quantidade_dialog.py` (`solicitar_quantidade`, `ajustar_recuo_campo_numerico`, `nome_com_variacao` e `JANELA_FIXA`), também usado pelo valor de compra do pedido. Sem mudança de comportamento; cerca de 85 linhas duplicadas removidas.

### Devoluções: etapa 3 (crediário)

- `calcular_abatimento_e_ressarcimento` aplica a regra de saldo real: novo saldo em aberto = itens que ficam − valor pago (entrada e recebimentos, ou o total na venda à vista, menos o já ressarcido), nunca negativo; ressarcimento = menor valor entre devolvido − abatido e pago − itens que ficam. A simulação passou a usar essa regra para todas as vendas, e o plano de abatimento distribui o valor abatido das últimas para as primeiras parcelas.
- `Devolucao.registrar` aceita vendas no crediário: reduz as parcelas, cancela as zeradas mantendo o valor original, registra cada ajuste em `devolucao_parcelas` e exige forma de ressarcimento apenas quando há valor a ressarcir. A atualização de cada parcela confere status e valor; se a parcela mudou, toda a devolução é desfeita.
- O diálogo calcula pela simulação do modelo e mostra o abatimento e o valor a ressarcir; as formas ficam desabilitadas quando não há ressarcimento. O comprovante lista as parcelas ajustadas.
- Validação: em cópia isolada do backup real, as 301 vendas no crediário foram devolvidas em duas etapas; em todas, o saldo em aberto zerou, a soma devolvida igualou o total, o abatimento igualou o saldo em aberto anterior e o ressarcimento igualou o menor valor entre o pago e o total, incluindo as vendas com centavos ou recebimentos antigos divergentes. O teste manual da etapa 2 com cópia do mesmo banco também foi concluído. Ruff e 715 testes aprovados.

### Devoluções: regra de saldo no crediário

- Uma cópia isolada de um backup real (esquema 4) validou a migração 5, a validação de backups e a devolução de venda à vista: contagens, integridade e chaves preservadas, soma das devoluções igual ao total da venda e estoque recomposto. Em todas as vendas, a soma dos itens com o desconto rateado coincide com o total gravado.
- No mesmo banco, parte das vendas no crediário tem parcelas em aberto + valor recebido + entrada diferente do total: a maioria por 1 ou 2 centavos de parcelas antigas arredondadas, e algumas por recebimentos anteriores à redistribuição de diferenças. Com a regra anterior, a devolução total deixaria centavos em aberto e poderia ressarcir mais do que o cliente pagou.
- Decisão: no crediário, o cálculo parte do saldo real. O novo saldo em aberto é o valor líquido dos itens que continuam com o cliente menos o que ele já pagou (entrada e recebimentos, descontado o que já foi ressarcido), nunca negativo; o abatimento é a diferença para o saldo em aberto atual, aplicado das últimas para as primeiras parcelas. O ressarcimento é o menor valor entre o devolvido menos o abatido e o que foi pago além dos itens que ficam, nunca negativo. Em dados consistentes o resultado é igual à regra anterior. Dados antigos não são alterados.

### Devoluções: etapa 2 (vendas à vista)

- `Devolucao.registrar` grava devolução e itens e devolve as quantidades ao estoque em uma transação, recalculando os valores no momento da gravação. Aceita ressarcimento em Dinheiro, Pix ou Cartão; vendas no crediário e com parcelas em aberto são recusadas até a etapa 3. Também foram adicionadas a listagem por período e os dados do comprovante.
- Venda com devolução não pode ser excluída, cancelada nem alterada: a regra está em `_verificar_encerramento` e na atualização do modelo; a chave estrangeira dos itens devolvidos continua como proteção adicional.
- Interface: botão Devolver em Vendas, diálogo com quantidades, valor por item, total, forma de ressarcimento, observação e confirmação; tela Devoluções no menu (após Recebimentos) com filtros e reimpressão; comprovante em PDF com assinatura do cliente.
- Prazo de devolução em Configurações (padrão de 30 dias, entre 1 e 365), gravado em `returns.deadline_days` pela mesma escrita atômica do tema, agora compartilhada em `_salvar_preferencia`. Após o prazo, o diálogo avisa e pede confirmação.
- Testes: registro, devoluções parciais, recusas, reversão em falha, listagem, PDF, bloqueios da venda, prazo e interface. Os testes de navegação passaram a considerar nove telas. Validação: Ruff e 697 testes aprovados em bancos isolados.

### Devoluções: etapa 1 (banco e cálculos)

- Migração 5, aditiva: tabelas `devolucoes`, `itens_devolucao`, `devolucao_parcelas`, `vales_troca` e `movimentos_vale`, com índices e restrições de valores. `devolucao_parcelas` guarda o id e o número da parcela sem chave estrangeira, porque parcelas recebidas são removidas de `duplicatas`. A chave de `itens_devolucao` para `itens_venda` impede apagar itens de venda com devolução.
- `devolucao_utils`: rateio do desconto pelo maior resto (a soma é exata e nenhum item recebe mais desconto que o próprio valor; empates favorecem os últimos itens), valor de devolução parcial pelo acumulado (devoluções sucessivas somam o valor líquido da linha) e plano de abatimento das parcelas em aberto, das últimas para as primeiras. A função antiga `distribuir_desconto_proporcional`, sem uso, podia gerar desconto negativo e não foi reaproveitada.
- `Devolucao` (modelo) lista itens devolvíveis, simula valor, abatimento e ressarcimento sem gravar, e calcula o saldo dos vales pela soma dos movimentos. O registro da devolução fica para as próximas etapas.
- A validação de backups passou a exigir as tabelas do esquema do próprio backup; antes, um backup do esquema 4 seria recusado após a migração 5. As colunas continuam conferidas contra o esquema atual após migrar a cópia.
- Testes da migração 4 e de índices passaram a fixar o esquema 4. A migração muda o esquema para 5: versões anteriores do aplicativo não abrem o banco migrado, e o launcher não volta para elas após a migração.
- Validação: Ruff e 675 testes aprovados em bancos isolados.

### Regras do módulo de devoluções

Definidas as regras; a implementação ainda não começou.

- Toda devolução é vinculada a uma venda do sistema. Pode ser parcial e repetida até a quantidade vendida de cada item. Não há motivo: a devolução é aceita da mesma forma em qualquer caso. Uma devolução não pode ser cancelada, e a venda com devolução não pode ser cancelada nem excluída.
- O valor de cada item é preço × quantidade menos a parte do desconto da venda, rateada proporcionalmente ao valor dos itens. O rateio é calculado na devolução a partir dos itens e do desconto da venda; se houver rateio gravado em `itens_venda.desconto_centavos` que some o desconto da venda, ele é usado.
- O item devolvido sempre volta ao estoque. Se tiver defeito, o usuário ajusta o estoque depois no cadastro do produto.
- No crediário, o valor devolvido abate primeiro as parcelas em aberto, das últimas para as primeiras; parcelas zeradas passam a `cancelado`. Só o que exceder o saldo em aberto é ressarcido.
- Ressarcimento: dinheiro/Pix (o estorno de cartão é feito na maquininha e apenas registrado) ou vale-troca. Não há troca imediata: o cliente recebe o vale e o usa em uma compra futura.
- Vale-troca: nominal ao cliente da venda e de uso exclusivo do titular, uso parcial com saldo remanescente, sem validade e sem conversão posterior em dinheiro. Na venda, o vale abate o total e o restante é pago pela forma de pagamento da venda. Se uma venda paga com vale for cancelada, o valor volta ao saldo do vale.
- O prazo para devolução é configurável em Configurações. Depois do prazo, o sistema avisa e pede confirmação, sem bloquear a devolução.
- Entrega em etapas: regras e banco (migração aditiva 5, cálculos e testes); devolução de venda à vista; abatimento no crediário; vale-troca; relatório. Tudo em transação única.

### Testes do crediário

- Ampliada a cobertura de `Duplicata`: resto de centavos na criação e na divisão da falta, excedente igual à próxima parcela, pagamento exato, arredondamento comercial do valor recebido e recebimentos sucessivos com conservação do total e da numeração.
- Vencimentos verificados a cada 30 dias na virada de mês, de ano e em ano bissexto, inclusive na parcela gerada pelo saldo de pagamento parcial.
- Validações cobertas: formas aceitas, parcela inexistente, valor negativo e, no ajuste, diferença zero, ausência da parcela original e forma inválida com excedente. Sem alteração de código de produção; 631 testes passaram em bancos isolados.

## 2026-11-30

### Intervalo dos vencimentos das parcelas

- Decidido manter o intervalo de 30 dias entre parcelas, em vez do mesmo dia de cada mês: primeira parcela sugerida em 30 dias, demais a cada 30 dias e parcela gerada por pagamento parcial 30 dias após a parcela paga. Sem alteração de código.

### Preparação da release 0.14.0

- Versão definida como 0.14.0 (MINOR, pelo histórico de entradas adicionado). Sem migração: o banco permanece no esquema 4.
- Ruff e pytest passaram no Windows: 610 testes aprovados e 1 ignorado. A extração das notas da versão no formato do workflow retornou 25 itens.
- Em instalação isolada, o instalador publicado da 0.13.1 (hash conferido) criou o banco no esquema 4; o pacote local da 0.14.0 foi aplicado pelo launcher, com runtime próprio e marcação `.ok`, preservando o registro de teste, a integridade e as chaves estrangeiras. Atualização online e assinatura Ed25519 não foram exercitadas, pois dependem da release publicada.
- A release 0.14.0 foi publicada como `latest` pelo GitHub Actions. Os seis artefatos foram baixados anonimamente; manifesto, hashes e assinaturas Ed25519 (conferidas com a chave pública do launcher) conferiram. Em nova instalação isolada pelo instalador da 0.13.1, o launcher baixou a 0.14.0 pelo manifesto padrão e o aplicativo abriu com marcação `.ok`, banco no esquema 4 e integridade preservada.

### Compatibilidade dos testes com o Pylance

- Os testes da listagem de pedidos e do diálogo de restauração verificam a existência das células antes de acessar seus textos, eliminando os avisos `reportOptionalMemberAccess`. Sem alteração de comportamento; 29 testes dos dois arquivos passaram.

## 2026-11-23

### Validação de data e forma dos recebimentos

- `marcar_como_paga` aceita apenas Dinheiro, Pix ou Cartão e datas válidas, não futuras e não anteriores à data da venda. A data é aceita como `date` ou texto em DD/MM/AAAA, DD-MM-AAAA ou AAAA-MM-DD; a interface continua em DD/MM/AAAA e o banco mantém AAAA-MM-DD, formato usado pelos filtros por período.
- A tela usa a mesma validação antes de confirmar. `ajustar_parcelas_restantes` recebe data e forma opcionais, aplicadas às parcelas quitadas pelo excedente. Sem migração; registros antigos não são alterados.
- Validação em bancos isolados: 495 testes passaram; as 2 falhas de ícones do instalador já existiam.

### Pagamentos parciais e excedentes no crediário

- `marcar_como_paga` e `ajustar_parcelas_restantes` usam a mesma rotina em centavos. A falta é dividida entre as parcelas abertas, com o resto nas últimas, ou gera nova parcela quando não há restantes.
- O excedente quita parcelas por ordem de vencimento, cada uma registrada pelo próprio valor e vencimento, e reduz a seguinte; a parcela recebida registra o restante. Assim, a soma registrada é igual ao valor pago.
- O modelo recusa valor zero, valor acima do saldo devedor da venda e parcelas que não estejam em aberto; a tela informa o valor máximo antes de confirmar. Recebimentos antigos não foram corrigidos e não há alteração estrutural.
- Validação em bancos isolados: 483 testes passaram; as 3 falhas restantes (diálogos na área útil e ícones do instalador) já existiam.

### Filtro de pedidos

- Alterações no período e no status voltaram a consultar o banco imediatamente; antes, a tela reaplicava apenas os dados carregados com o período de 30 dias e só atualizava ao trocar de módulo.
- O diálogo de restauração foi recalibrado para caber na área útil a 150%, mantendo as três áreas com altura fixa. O botão de salvar tema ganhou largura mínima operacional contra compressão do layout.

### Cancelamento e exclusão de vendas

- As duas operações verificam o status persistido e impedem alterações com parcelas pagas; vendas canceladas não podem ser excluídas.
- No cancelamento, as parcelas ainda em aberto passam ao status `cancelado` na mesma transação, saindo das contas a receber e preservando o histórico. Sem alteração estrutural do banco.
- Pagamentos registrados em `duplicatas_pagas` ou indicados por status pago ou data de pagamento em `duplicatas` impedem as operações. A entrada não bloqueia; na exclusão, a tela informa que não há estorno automático e que seu registro será removido.
- Estoque, status e exclusão dos relacionamentos são alterados na mesma transação, com revalidação após a confirmação. O salvamento comum não pode cancelar uma venda nem reativar uma cancelada. Sem migração ou alteração retroativa; a atomicidade dos demais fluxos continua pendente.
- Validação em bancos isolados: 144 testes de vendas, pagamentos, recebimentos, reservas e interface passaram.

## 2026-11-22

### Validação e estoque nas vendas

- `VendaUtils.validar_finalizacao()` centraliza cliente, itens, desconto, total e estoque disponível. Quantidades repetidas são somadas e a conversão desconsidera a reserva da própria condicional.
- A tela valida antes e após o pagamento, rejeita alterações no total e informa falhas de consulta. Ao repetir um produto com outro preço, preço e subtotal usam o valor mais recente.
- Validação em bancos isolados: 132 testes de vendas, pagamentos e condicionais passaram. Sem migração; a revalidação e a gravação ainda não são atômicas, conforme pendência no ROADMAP.

## 2026-11-21

### Estoque reservado em condicionais

- Regra adotada: estoque disponível = `produtos.estoque` − itens de condicionais com status `ativa`. O campo `estoque` continua sendo o físico; a condicional não baixa estoque e a devolução só libera a reserva ao mudar o status.
- `Produto.buscar_quantidade_em_condicionais()` e `Produto.calcular_estoque_disponivel()` centralizam o cálculo; o disponível nunca fica negativo.
- `Condicional.salvar()` valida a reserva na mesma transação. Aumentos acima do disponível são recusados; quantidades iguais ou menores às já reservadas são aceitas para não bloquear condicionais antigas. Produto inexistente continua falhando pela chave estrangeira.
- Telas de venda e condicional (seleção, entrada rápida e rótulo) usam o disponível. A conversão informa `condicional_origem_id` à venda, e a edição de condicional ignora a própria reserva.
- Sem alteração no esquema do banco. Pendentes: atomicidade da conversão (venda e status) e revalidação do estoque ao finalizar a venda, já previstas no ROADMAP.

### Validação do modelo de condicionais

- O modelo agora exige produto válido, quantidade inteira positiva, preço não negativo e desconto entre zero e o subtotal antes de gravar, sem persistir alterações inválidas.
- Edição, devolução, conversão e exclusão ficam restritas a condicionais ativas; transições finais são atualizadas condicionalmente na transação.
- Cobertos dados inválidos, preservação da gravação anterior, transições repetidas e proteção contra edição ou exclusão de condicionais encerradas. Sem alteração no esquema do banco.

### Prazo de devolução das condicionais

- Centralizado no modelo o prazo padrão de dois dias, usado pela tela, pelo salvamento e pelos dados apresentados na conversão.
- O modelo aceita data de devolução igual ou posterior à data da condicional; datas malformadas, tipos que não sejam `date` e datas anteriores são recusadas. Edição preserva a data original de saída.
- A edição de registros legados sem prazo usa a data padrão calculada a partir da saída original. Nenhuma migração foi necessária.

### Valor mínimo das vendas

- Definido total mínimo de um centavo após o desconto. A tela limita o desconto e revalida o total ao finalizar; o modelo e o diálogo de pagamento também recusam novos totais inferiores ao mínimo.
- O crediário exige saldo suficiente para parcelas de pelo menos um centavo, inclusive sem entrada. Ao tentar salvar e fechar, falha na validação ou cancelamento do pagamento mantém a venda aberta.
- Vendas antigas com total zero continuam disponíveis para consulta e cancelamento, sem alteração retroativa dos registros nem migração do banco.

### Validação e gravação de pedidos

- Validados produto, quantidade inteira positiva, valor de compra positivo e subtotal correspondente em centavos antes de gravar itens.
- Criação e edição passaram a persistir cabeçalho e itens em uma transação; edições pela tela agora usam a regra de status pendente, protegendo pedidos recebidos.
- Testes cobrem itens inválidos, rollback de criação/edição e bloqueio de alteração após recebimento. Sem alteração no esquema do banco.

## 2026-11-20

### Configurações da empresa

- Removidos o botão `Avançadas` e o `ConfigSelectionDialog`. O diálogo apenas listava valores, misturava dados reais com valores fixos e não permitia alterar configurações; seu resultado não era consumido por nenhuma tela.
- Removida a aba única e reorganizado o conteúdo em grade proporcional, com divisões simples e rolagem da página.
- Campos de empresa usam estados de leitura/edição, CNPJ e telefone são formatados apenas na exibição, o logo ocupa a coluna lateral e Cancelar restaura inclusive o estado do logo.
- Aparência e backup/restauração passaram a ficar lado a lado; ações e ícones reutilizam os tokens e componentes PLUMA. O acesso a configurações avançadas foi mantido como `Avançadas`, pois abre um diálogo funcional.
- O botão Editar das configurações passou a usar a classe secundária, igual às demais listagens.
- Botões de logo, tema e backup passaram a ter largura, ícones e classes semânticas padronizadas na tela de configurações.
- Corrigido o fundo dos botões dentro da área rolável, que herdava transparência; agora permanecem sólidos em repouso e mantêm apenas o hover próprio do QSS.

### Interface de backup e restauração

- Os diálogos foram simplificados: título curto, conteúdo principal sem cartões, status em texto, progresso discreto e ações no rodapé.
- A restauração prioriza a tabela de backups, com filtro e ordenação, caminho elidido e resumo simples da verificação e da versão do banco.
- Barra de restauração reutiliza o componente fino da criação, com percentual ao lado; mensagens de status ficaram menores.
- No diálogo de restauração, a área de backups locais foi reduzida e a área de dados verificados foi ampliada.

- O teste do diálogo de pedido verifica a existência do cabeçalho e das células antes de acessar seus textos, compatibilizando-o com o Pylance.
- A simulação de erro HTTP nos testes de publicação usa cabeçalhos `Message`, compatíveis com a assinatura de `HTTPError`.

### Total dos pedidos

- Unificado o cálculo em centavos de subtotal - desconto + frete, preservando o limite mínimo zero, entre modelo, utilitários, resumo da tela e finalização.
- A atualização pelo utilitário aplica o desconto existente quando omitido e permite substituí-lo explicitamente, inclusive por zero. Sem migração do banco ou recálculo de pedidos antigos.
- Validados cálculos, criação e edição pela tela, persistência e consultas de relatórios: 20 testes passaram em bancos isolados.

### Recebimento e cancelamento de pedidos

- `PedidoUtils.receber_pedido()` e `cancelar_pedido()` só alteram pedidos `pendente` (`UPDATE ... WHERE status = 'pendente'`); nos demais casos lançam `ErroERP`. O recebimento ocorre em uma única transação, com status e estoque revertidos juntos em caso de falha; pedido sem itens é recusado e continua pendente.
- `Pedido.marcar_como_recebido()` e `cancelar()` delegam a esses métodos. A checagem da tela foi mantida como aviso amigável. Sem migração; recebimentos duplicados anteriores não são corrigidos.
- 22 testes de pedidos passaram. Suíte completa: 346 passaram; falhas apenas por ambiente (`cryptography` ausente e PyQt6 ausente em `C:\Python315` nos testes do instalador).

### Compras e histórico de entradas

- Pedidos registram somente quantidade e valor unitário de compra; o recebimento atualiza o estoque, sem modificar custo ou preço de venda do cadastro. Preços de venda antigos dos itens permanecem no banco, mas não são mais exibidos ou usados.
- O cadastro do produto lista data, quantidade e valor unitário das entradas de pedidos recebidos. Atualizações de pedidos recebidos são recusadas pela regra de negócio para preservar o histórico. Sem migração.
- Validação direcionada: 42 testes passaram e Ruff aprovou lint e formatação dos arquivos alterados.

### Proteção da release `latest`

- O workflow atual compara a tag com a `latest` pela API do GitHub antes do empacotamento e novamente antes de publicar. Falhas de consulta e respostas inválidas interrompem a publicação; a ausência de `latest` é confirmada pela lista de releases.
- As execuções do workflow atualizado são serializadas. A proteção não cobre publicações externas nem workflows de commits antigos; a consulta e a publicação não são uma operação atômica.
- Ruff e 120 testes de release e instalador passaram. Em consulta real à API, a tag `v0.13.1` foi recusada por ser igual à `latest`; nenhuma release foi publicada no teste.

### Destino alternativo do instalador

- Restringido o destino alternativo a instalações sem atalhos, com `MAINERP_DATA` absoluto, fora dos dados padrão e separado de `sistema`. O instalador informa e prepara o local de dados efetivamente configurado, sem migrar dados existentes.
- Validados os cenários do instalador, launcher e pacote: 86 testes passaram; Ruff aprovado nos arquivos Python alterados.

### Trava legada de atualização

- Documentado procedimento manual de diagnóstico e recuperação com acesso exclusivo, sem usar a idade da trava como prova de abandono e sem alterar `.update.lockfile` ou dados.

### Adaptadores explícitos de data no SQLite

- Registrados adaptadores para `date` e `datetime`, preservando a serialização ISO existente e evitando depender dos adaptadores padrão obsoletos.
- Adicionado teste que confere o formato persistido, incluindo microssegundos e fuso horário.

## Histórico de entradas em produtos

- O diálogo de edição de produto agora usa duas colunas: histórico de entradas à esquerda, ocupando toda a altura dos demais grupos, e formulário à direita.

### Preparação da release 0.13.1

- Corrigida a exibição de erros antes da criação da aplicação Qt: a instância temporária permanece ativa enquanto o aviso é exibido. A proteção contra launcher incompatível permanece inalterada.
- Ruff e pytest passaram no Windows: 400 testes aprovados e 1 ignorado. Instalação limpa e atualização de 0.13.0 foram testadas em ambientes isolados; o aviso da candidata foi exibido e o bloqueio preservou o banco de teste.
- A release 0.13.1 foi publicada como `latest` pelo GitHub Actions. Os seis artefatos foram baixados anonimamente; manifesto, hashes e assinaturas Ed25519 conferiram. Em instalação isolada, o atalho iniciou a atualização online de 0.13.0 e abriu a 0.13.1 preservando os dados de teste.

### Preparação da release 0.13.0

- Preparada a distribuição da migração 4, incompatível com versões anteriores do aplicativo; o launcher atualizado protege a abertura e a recuperação do banco.
- Ruff e pytest passaram no Windows: 398 testes aprovados e 1 ignorado. Uma instalação limpa abriu no esquema 4; na atualização isolada de 0.12.1, o launcher abriu a candidata e a cópia do backup de 18/11 preservou 5.335 registros e 9.155 valores em centavos, índices e integridade, com backup pré-migração.
- A release 0.13.0 foi publicada como `latest` pelo GitHub Actions. Os seis artefatos foram baixados anonimamente; manifesto, hashes e assinaturas Ed25519 conferiram. A atualização online pelo endereço padrão abriu o sistema em uma instalação isolada, com esquema 4 e backup pré-migração. O manifesto inicialmente retornou 0.12.1 por cache neste ambiente e depois passou a retornar 0.13.0.

- Integrada no código de desenvolvimento a migração 4, que remove as 19 colunas `REAL` e os gatilhos sem recalcular centavos; as gravações monetárias usam os campos inteiros. Na ocasião, a migração ainda não havia sido publicada e exigia launcher compatível. Em uma cópia do backup de 18/11, foram preservados 5.335 registros e 9.155 valores em centavos, índices e integridade; restaurações dos esquemas 3 e 4 também foram exercitadas.
### Preparação da release 0.12.1

- Consolidadas correções de compatibilidade do launcher com o esquema do banco e da validação de backups, além de melhorias de identificação PLUMA, recuperação de destino removível e documentação.
- Ruff e suíte completa passaram no Windows (396 testes, 1 ignorado) e no Linux com Python 3.12 (393 testes, 4 ignorados).
- Instalação limpa de 0.12.1 e atualização local de 0.11.2 para 0.12.1 validadas em diretórios isolados; arquivo de dados de teste e release anterior permaneceram intactos.
- Na validação do PR, o runner Windows iniciou em 683×480 e os diálogos excederam a área disponível. Restaurada a configuração de 1920×1080 do workflow para validar as escalas de interface no ambiente esperado.
- A release 0.12.1 foi publicada pelo GitHub Actions como `latest`. Os seis artefatos foram baixados anonimamente; manifesto, hashes SHA-256, versão empacotada e assinaturas Ed25519 foram verificados.

- Padronizado o nome público como PLUMA em janelas, launcher, instalador, descrição de atalhos, notas de atualização e documentação de identidade. Contratos técnicos legados, como `%LOCALAPPDATA%\MainERP`, nomes dos pacotes, variáveis `MAINERP_*` e repositório, foram preservados para não quebrar instalações e atualizações.
- Atualizado o AppUserModelID do Windows de `DigitalSolutions.MainERP` para `OTCTecnology.MainERP`, mantendo o segmento técnico do produto para compatibilidade.
- O instalador `.pyz` atualizou o launcher numa cópia isolada da instalação. Com o backup de 18/11, a candidata recusou a abertura sem o novo protocolo e deixou o banco intacto. Pelo novo launcher, a migração preservou 5.335 registros e 9.155 valores em centavos, gerou o backup pré-migração e impediu a seleção de uma versão antiga incompatível. A instalação em uso não foi atualizada.
- O launcher consulta `PRAGMA user_version` em modo somente leitura e identifica o limite de cada release pelo registro `Database.MIGRACOES`, sem importar o aplicativo. A seleção, o rollback e a retenção de releases consideram o banco configurado e a restauração pendente. Sem uma alternativa compatível após uma falha, o launcher preserva os dados e orienta instalar um pacote de recuperação.
- A candidata local do esquema 4 reuniu a migração, a listagem corrigida e as escritas em centavos. O ensaio com o launcher instalado e o backup de 18/11 preservou 5.335 registros e 9.155 valores em centavos, além de criar a cópia pré-migração. Uma falha antes da confirmação fez o launcher voltar ao código anterior, mas o banco permaneceu no esquema 4. Após uma falha depois da confirmação, a restauração de um snapshot do esquema 4 pela candidata recuperou a venda, o recebimento e a baixa de estoque gravados depois da migração. O teste foi local, com dependências copiadas do runtime instalado; não houve publicação nem teste de atualização online.
- A consulta da listagem de vendas passou a selecionar colunas explicitamente e a ler os valores em centavos, sem mudar a ordem dos campos retornados. Com cópias isoladas do backup de 18/11, foram validados a abertura, os filtros por data e cliente, o relatório por período e o comprovante nos esquemas 3 e 4. A migração 4 continua experimental.
- No ensaio isolado com o backup de 18/11, a migração experimental para o esquema 4 preservou 5.335 registros e 9.155 valores em centavos. A abertura com banco novo e a restauração de cópias nos esquemas 3 e 4 funcionaram. Com dados reais, a janela abriu, mas a tela de vendas falhou; a listagem ainda depende da posição dos campos retornados por `SELECT v.*`. O código atual recusou o backup do esquema 4 e voltou a abrir após restaurar a cópia pré-migração. O launcher não foi testado.
- Em uma cópia isolada do código, adaptadas as gravações monetárias para usar apenas centavos. Testes no esquema experimental cobriram produtos, vendas, estoque, duplicatas, pedidos, condicionais e consultas de relatórios. A inicialização normal continua no esquema 3; o experimento não foi publicado.
- Ensaiada em memória a remoção das 19 colunas monetárias `REAL` no esquema 3. A cópia preservou os valores em centavos, índices e chaves estrangeiras. A migração não foi registrada na aplicação: há gravações que ainda dependem das colunas legadas.
- Os testes de atalhos do Windows capturam a saída do PowerShell em bytes quando só verificam o código de saída; a leitura de JSON continua usando UTF-8 explícito. Os 63 testes de atualização passaram no Windows.
- Integrado o workflow Qualidade no PR #2. Ruff e pytest passaram no GitHub Actions (379 testes aprovados, 5 ignorados). Confirmado o ruleset ativo que exige pull request e os dois checks para integrar à `main`.
- Adicionado um workflow independente da publicação para testar a interface no Windows em pull requests para `main`, nas escalas de 125% e 150%. Os dois casos passaram localmente com Python 3.12.0rc3; falta confirmar no GitHub Actions.
- Restaurado um backup do pendrive na inicialização do PLUMA com dados isolados. Os registros das 13 tabelas e as 19 somas em centavos conferiram com o ZIP, que permaneceu inalterado. O banco anterior foi preservado.
- O backup manual preserva o destino indisponível, verifica a escrita em segundo plano e permite cancelar a tentativa sem encerrar o PLUMA. O teste simula indisponibilidade e reconexão em pasta isolada.

## 2026-11-19

### Validação de backups automáticos

- Backups automáticos recentes e recém-criados passam pela validação de esquema, integridade e referências antes de dispensar nova cópia ou aplicar retenção.
- A validação falha de forma explícita; cópias novas inválidas são removidas e cópias recentes inválidas provocam uma nova tentativa.
- Testes cobrem esquema incompleto, referência órfã e preservação de backups antigos quando a nova cópia falha.

### Teste de escrita do backup manual

- As verificações do destino usam arquivo temporário de nome exclusivo e removido ao fechar, sem sobrescrever arquivos preexistentes.
- Teste de regressão confirma que `test_write.tmp` existente permanece intacto.

## 2026-11-18

### Preparação da release 0.12.0

- Consolidadas as melhorias compatíveis de verificação de backups, acompanhamento do backup manual, dimensionamento do diálogo de seleção de produtos e entrada digitada no crediário.
- Ruff e suíte completa aprovados no Windows (383 testes aprovados, 1 ignorado) e no Linux com Python 3.12 (380 aprovados, 4 ignorados).

### Documentação — organização e navegação

- Criado `docs/README.md` como índice para guias de uso, desenvolvimento, recuperação,
  identidade visual e publicação.
- Melhorado o `README.md` da raiz para destacar recursos, instalação, preservação dos dados
  e acesso aos guias, sem duplicar os procedimentos detalhados.
- Criado `docs/backup_recuperacao.md` com orientação para cópia externa e teste isolado de
  restauração; o item correspondente do ROADMAP foi concluído.
- Organizada a navegação de `docs/identidade_visual.md` por seções e removidas referências
  a imagens e documentos que não existem no repositório.
- Corrigidas as instruções das categorias do CHANGELOG para corresponder ao padrão em
  português já utilizado.

### ROADMAP — reorganização por sequência

- Organizadas as fases pela ordem planejada de execução; a Fase F ficou separada como
  trabalho transversal.
- Agrupadas as pendências da Fase B por verificação/CI, distribuição/compatibilidade,
  regras de negócio e persistência.
- Consolidadas em H as referências duplicadas de auditoria, painel e evolução para uso em
  múltiplos computadores; os itens preexistentes do arquivo foram preservados.

### Entrada no crediário

- O campo de entrada mantém o editor numérico e a validação; o tema oculta os botões e o campo desativa incrementos por teclado e roda do mouse. Evitado `NoButtons`, que reduz a largura do editor com o tema Qt.

### Diálogo de backup manual

- Corrigido o ícone para usar `CODE_DIR`, independentemente da pasta de execução.
- Progresso, sucesso, erros e falha ao salvar preferências agora aparecem no diálogo; o fechamento fica disponível após a verificação do ZIP.
- Seguidos os padrões de título, botão primário e estados semânticos do tema. A barra usa o mesmo trilho e acento do splash; mensagens têm fonte maior e janela dimensionada para comportá-las.
- A tela mantém o estado atual do backup visível, como na referência de [Windows Backup](https://support.microsoft.com/en-gb/windows/experience/backup-recovery/back-up-and-restore-with-windows-backup).

### Verificação pós-gravação de backups

- [Backup automático](../mainerp/data/automatic_backup.py): após publicar o snapshot, a cópia é relida (tamanho e SHA-256 do temporário) e passa por `integrity_check`; se falhar, o arquivo é removido e o erro chega à interface via `backup_falhou`.
- [Backup manual](../mainerp/ui/dialogs/backup_dialog.py): o ZIP publicado é relido (tamanho, SHA-256, `testzip` e integridade do banco dentro do ZIP); se falhar, é descartado e o erro é exibido no diálogo, sem registrar a data do último backup.
- Antes de publicar, o arquivo temporário passa por `fsync` nos dois fluxos, para que a releitura não dependa só do cache do sistema.
- Removida a leitura integral do ZIP em memória no `BackupThread`.

### Dialogo de seleção de produto

- Ajustado dimensionamento da janela de [diálogo de seleção de produtos](../mainerp/ui/dialogs/produto_selection_dialog.py) de Medio para Large.

## 2026-11-17

### Preparação da release 0.11.2

- A tentativa de publicar 0.11.1 falhou no teste de backup manual no GitHub Actions, antes do empacotamento; nenhuma release foi publicada.
- A coleta de lixo podia encerrar o `QApplication` durante o teste e destruir o objeto Qt de backup. Os testes de backup manual agora mantêm a aplicação Qt viva durante o módulo e verificam o tratamento da falha mesmo com coleta de lixo.
- Preparada a versão 0.11.2, preservando as tags das tentativas anteriores.
- Ruff aprovado e testes completos aprovados no Windows (375, com 1 ignorado) e no Linux com Python 3.12 (372, com 4 ignorados). Instalação limpa e atualização local de 0.10.10 para 0.11.2 foram verificadas em pastas isoladas, preservando os dados de teste e a release anterior.
- A release 0.11.2 foi publicada pelo GitHub Actions como a mais recente. Os seis artefatos foram baixados sem autenticação; manifesto, hashes SHA-256 e assinaturas Ed25519 foram verificados.
- Em instalação isolada, o launcher da 0.10.10 baixou e instalou a 0.11.2 online, preservando os dados de teste e a release anterior. O teste executou o launcher diretamente com `--somente-atualizar`, sem criar atalho.

### Preparação da release 0.11.1

- Preparada a versão 0.11.1 com as alterações posteriores à 0.10.10 e a correção da disputa de travas WAL. A tag da tentativa anterior foi preservada.
- Validada a instalação limpa e a atualização local de 0.10.10 para 0.11.1 em pastas isoladas, preservando dados de teste e a release anterior. Ruff e testes no Windows passaram novamente (375 aprovados e 1 ignorado).

### Restauração — disputa de travas em WAL

- Reproduzida no Linux a falha com dois processos sincronizados: ambos retinham conexões enquanto aguardavam a trava exclusiva, e uma aplicação terminava com `database is locked`.
- A tentativa de trava exclusiva passa a falhar imediatamente em caso de disputa, fechando a conexão antes de repetir com intervalo variável. O prazo total de 30 segundos, a reserva de escrita inicial e a trava exclusiva durante o snapshot, a cópia e a validação foram mantidos.
- O teste determinístico falhou antes da correção e passou 30 vezes no Linux após ela. Os testes de restauração passaram no Linux (37) e no Windows (36, com o teste específico do Linux ignorado).
- Verificação completa: Ruff aprovado; Windows com 375 testes aprovados e 1 ignorado; Linux em ambiente Python 3.12 isolado com 372 aprovados e 4 ignorados. O GitHub Actions não foi reexecutado.

### Preparação da release 0.11.0

- Preparada a versão 0.11.0 com as funcionalidades e melhorias posteriores à 0.10.10.
- Corrigida a preparação do teste de backups simultâneos para manter a instância do Qt ativa antes da criação dos workers; uma execução completa havia falhado devido à destruição dos objetos Qt.
- O workflow já utiliza os novos caminhos de `instalador/` e `publicacao/`.
- Validação no Windows: Ruff e 375 testes aprovados. Instalador 0.11.0 e atualização local da 0.10.10 foram testados em pastas isoladas, preservando um arquivo de dados de teste e a release anterior.
- A publicação falhou no teste Linux de restauração concorrente em WAL com `database is locked`. O empacotamento e a publicação não foram executados; a release 0.11.0 não foi publicada e sua tag permanece no remoto. As alterações voltaram para `[Unreleased]`, e a versão do código foi restabelecida para 0.10.10 até a correção.

### Vendas em crediário

- Restaurada a entrada no diálogo de pagamento, com validação e cálculo do saldo em centavos; as parcelas usam o valor financiado e exibem o ajuste da última parcela.
- A entrada continua registrada na venda, sem gerar recebimento. Não houve alteração no banco.
- Adicionados testes da regra, da interface e do fechamento em banco temporário.
- O editor da entrada seleciona o valor numérico ao receber clique, mantendo os botões do campo.

## 2026-11-15

### Distribuição — pastas `instalador/` e `publicacao/`

- A pasta `distribuicao/` foi dividida por quem usa cada arquivo. `instalador/` reúne o que o instalador executa e acompanha o download de instalação: `instalar.py`, `instalar.bat`, `criar_atalhos.ps1`, `launcher.pyw` e `criar_release.py` (o instalador usa o `criar_release.py` para empacotar o código). `publicacao/` reúne as ferramentas de quem publica e não vai no `.pyz`: `criar_instalador.py`, `instalador_bootstrap.py`, `assinar_release.py`, `gerar_chave_assinatura.py` e `publicar_atualizacao.bat`.
- O formato instalado (`sistema\launcher.pyw`, `releases\`, `dados\`) e os nomes dos pacotes (`MainERP-<versão>.zip`, `MainERP-Instalador-<versão>.pyz`) não mudaram. Instaladores `.pyz` já publicados continuam funcionando, pois levam o próprio bootstrap e os próprios arquivos.
- publicacao/criar_instalador.py insere a raiz do projeto no sys.path e importa from instalador import criar_release, para que o Pylance resolva o módulo.; `instalador_bootstrap.py` passou a executar `instalador/instalar.py`; `publicar_atualizacao.bat` chama `..\instalador\criar_release.py`. `pyproject.toml`: a exceção E402 vale para `instalador/instalar.py` e `publicacao/criar_instalador.py`.
- Novo `.gitattributes` com `export-ignore` para `.github`, `docs`, `tests`, `publicacao` e arquivos só de desenvolvimento, de modo que o "Source code (zip)" gerado pelo GitHub leve só o necessário para instalar. Substitui, na origem, a limpeza que o instalador fazia e foi removida.
- Substituídos `distribuicao/README.md` por `instalador/README.md` e `publicacao/README.md`; caminhos atualizados em `docs/`, nos testes e em comentários.
- `tests/test_launcher_progresso.py`: o carregador do `launcher.pyw` passou a ser informado de forma explícita (`SourceFileLoader`). Sem isso o teste falha fora do Windows, onde o Python não reconhece `.pyw`, e o workflow de release executa o pytest em Linux.
- Pendente: o workflow `.github/workflows/release.yml` precisa dos novos caminhos (não estava no pacote analisado), e a conferência no Windows com `verificar.bat` e uma instalação de teste isolada.

## 2026-11-12

### Documentação — reorganização, etapa 2 (README e documentos de apoio)

- `README.md` enxugado para a apresentação do sistema: requisitos, instalação resumida, onde ficam os dados, estrutura do projeto e índice de documentos. Tudo o que saiu foi movido para os documentos abaixo; nenhuma das afirmações removidas foi descartada.
- Criado `docs/banco_e_backups.md` com o funcionamento técnico do banco, do backup automático e manual, da restauração e da validação de backups, antes em um único bloco do README. Os parágrafos foram divididos por assunto, sem alterar o conteúdo.
- Criado `docs/desenvolvimento.md` com o ambiente, a verificação (`verificar.bat` e os comandos de Ruff e pytest, conforme o `copilot-instructions.md`), como criar migrações e as convenções de commit, dados e logs.
- Criado `docs/README.md`, índice dos documentos. A seção sobre o tema claro ou escuro foi removida do README porque já consta em `docs/identidade_visual.md`; o README mantém uma frase com o link.
- `docs/instalacao_e_atualizacao.md`: a referência às migrações passou a apontar para `docs/banco_e_backups.md` e `docs/desenvolvimento.md`.
- Conferência: as frases-chave do README original foram buscadas nos documentos novos por script, e os links relativos dos documentos entregues foram verificados. Não foi executado nenhum teste de código, pois só houve alteração de documentação.
- Pendente (etapas 3 e 4): dividir o `docs/identidade_visual.md`, arquivar os documentos históricos da Fase 4.3, ajustar `CHANGELOG.md` e `ROADMAP.md`, e atualizar o `copilot-instructions.md`.

### Documentação — reorganização, etapa 1 (release e instalação)

- Criado `docs/publicar_release.md`, que passa a ser a única descrição do procedimento de release. Reúne o que estava no `README.md`, no `distribuicao/LEIAME.md` e em `docs/nova-relese.md`. A política para falhas segue o `.github/copilot-instructions.md`: a mesma versão só pode ser reutilizada se a GitHub Release não foi publicada, e o estado real da publicação deve ser verificado antes. O exemplo de commit deixou de usar `git add .`.
- Criado `docs/instalacao_e_atualizacao.md` com a instalação, a estrutura de pastas, a atualização, o rollback e o diagnóstico (conteúdo do `distribuicao/LEIAME.md`). Corrigido o que estava desatualizado: o `launcher.json` já recebe a URL padrão do instalador, a estrutura de pastas inclui `runtimes\` e `dados\novidades\`, e a janela de espera do launcher agora é descrita com a barra de progresso implementada.
- Criado `distribuicao/README.md`, curto, com a função de cada script da pasta. As descrições de `assinar_release.py`, `criar_instalador.py` e `instalador_bootstrap.py` foram inferidas dos nomes e da documentação anterior, e precisam ser conferidas nos arquivos.
- `README.md`: a seção "Publicar uma nova versão" virou um ponteiro para `docs/publicar_release.md`, e o link do LEIAME foi trocado. `.github/copilot-instructions.md`: a lista de responsabilidade dos documentos foi atualizada.
- Removidos `distribuicao/LEIAME.md` e `docs/nova-relese.md`. Antes, `git grep` por `LEIAME`, `nova-relese`, `identidade_visual` e `backup_recuperacao` em `tests`, `distribuicao`, `mainerp` e `.github` encontrou apenas a lista do `copilot-instructions.md` e um comentário em `splash_pluma.py`.
- Pendente (etapas 2 a 4): enxugar o `README.md`, criar `docs/README.md`, `docs/desenvolvimento.md` e `docs/banco_e_backups.md`, dividir o `docs/identidade_visual.md`, arquivar os documentos históricos da Fase 4.3, ajustar `CHANGELOG.md` e `ROADMAP.md` e conferir todos os links.

## 2026-11-11

### Splash — identidade Pluma e progresso real

- Nova splash em `mainerp/ui/splash_pluma.py` (`PlumaSplash`), no lugar do desenho que ficava em `show_splash` (`mainerp/app.py`): símbolo e marca Pluma, lema, barra de progresso reta, mensagem da etapa, percentual e rodapé com `© Digital Solutions - <APP_NAME> v<APP_VERSION>`.
- Segue `docs/identidade_visual.md`: cores apenas por tokens de `CoresTema` do tema ativo (sem hexadecimais no componente), superfícies planas, bordas retas e sem gradientes decorativos. A barra usa `border` no trilho e `accent_text` no preenchimento, que mantém contraste nos dois temas. O símbolo é o `pluma-simbolo.svg` da identidade, embutido no módulo e desenhado com `QSvgRenderer`; por isso a release não depende de arquivos de assets, já que o gerador inclui apenas os arquivos Python dos pacotes.
- Progresso sem simulação: `PlumaSplash.atualizar(mensagem, percentual=None)` só move a barra quando o percentual é informado e nunca a faz retroceder. Em `app.py`, as etapas iniciais informam valores fixos (0, 5, 10, 15 e 20%) e as 8 telas da `MainWindow` dividem a faixa de 20% a 100%: `percentual_carregamento_telas` converte a mensagem `Carregando tela i/n: ...` na fração de telas já concluídas. Mensagens sem posição não alteram a barra. A `MainWindow` não foi alterada. Os pesos das etapas são uma escolha de projeto, não uma medição de tempo.
- O tamanho lógico (450 × 300) e o desenho na escala da tela principal foram preservados. `show_splash` não recebe mais parâmetros.
- `tests/test_splash.py` reescrito para a nova splash (tema, escalas 100%, 125% e 150%, barra, percentual que não retrocede e conversão das mensagens de tela).
- Verificação: no Windows, o `verificar.bat` foi aprovado (Ruff e 369 testes aprovados, com 1 ignorado), incluindo os 7 testes de `tests/test_splash.py`. Antes disso, Ruff e esses testes tinham sido executados em um ambiente isolado com módulos do projeto substituídos por stubs. Pendente: conferência visual em 100%, 125% e 150% no Windows.
- O rodapé com o copyright, que a splash anterior exibia, foi mantido.

### Launcher — janela de atualização com progresso real

- A janela `Aviso` de `distribuicao/launcher.pyw` (tkinter, só biblioteca padrão) foi redesenhada: 320 × 180, sem barra de título, borda de 1 px, símbolo Pluma, barra reta e a palavra "Atualizando". O texto detalhado das etapas passou a ir apenas para o `launcher.log`.
- Tema fixo claro. O launcher não importa o aplicativo; as quatro cores usadas são constantes copiadas de `CLARO` (`surface`, `border`, `accent_text`, `text_secondary`), com comentário no código. O símbolo é um PNG com transparência (47 × 49 px) embutido, pois o tkinter não lê SVG.
- Progresso real, informado por uma variável do módulo (`_aviso_progresso`) para não mudar as assinaturas de `baixar`, `extrair_seguro`, `instalar_dependencias` e `instalar_zip`: download em bytes recebidos (quando o servidor informa `Content-Length`), extração arquivo a arquivo, e o `pip` lido linha a linha, com um passo por "Collecting ..." e conclusão em "Successfully installed". O total de pacotes do `pip` só é conhecido no fim da coleta; por isso o avanço da coleta usa os pacotes diretos de `requirements.txt` como base e a instalação em si conta como uma etapa única. As faixas por etapa são uma escolha de projeto, não uma medição de tempo.
- Caminhos originais preservados: sem janela ativa (ou com um objeto sem `progresso`), `baixar` usa `shutil.copyfileobj`, `extrair_seguro` usa `extractall` e `instalar_dependencias` usa `subprocess.run`, como antes. A janela só é registrada em `atualizar()` e é liberada no `finally`.
- Novo `tests/test_launcher_progresso.py` (download por servidor local, extração, caminho inseguro, `pip` simulado com sucesso e falha, caminho original sem janela, registro da janela em `atualizar()` e janela tkinter real, ignorada sem ambiente gráfico).
- Verificação: no Windows, o `verificar.bat` foi aprovado (Ruff e 369 testes aprovados, com 1 ignorado), incluindo os 9 testes de `tests/test_launcher_progresso.py` com a janela tkinter real. Antes disso, no Linux com tkinter 8.6 sob Xvfb, a captura da janela foi conferida visualmente. Pendente: instalação isolada com atualização real (`pip` e pacote) e conferência da janela em 100%, 125% e 150%. O `.pyw` não é coberto pelo Ruff.
- A nova janela só chega às instalações existentes quando o launcher for reinstalado pelo instalador; uma atualização de código não substitui o launcher.

## 2026-11-09

### Preparação da release 0.10.9

- Preparada a versão 0.10.9 com as alterações posteriores à 0.10.7; a tag 0.10.8 não será reutilizada.
- O pipeline usa a seção da versão no CHANGELOG para as notas da release e interrompe a publicação se ela não tiver itens.
- Publicação concluída: Ruff e testes passaram no GitHub Actions em Linux. Downloads públicos, assinaturas e hashes dos pacotes foram verificados; o ZIP de código-fonte não contém a prévia HTML.

### Restauração — concorrência em WAL

- A disputa entre o fim da reserva de escrita e a obtenção da trava exclusiva podia gerar `SQLITE_BUSY`. A aquisição é repetida dentro do prazo de 30 segundos, fechando a conexão anterior; erros diferentes e o esgotamento do prazo continuam sendo informados.
- Adicionado teste que força a disputa e verifica snapshot, banco restaurado e remoção da pendência, além de testes para prazo e outros erros.
- Validação no Windows: Ruff aprovado e 359 testes aprovados, com 1 ignorado. No WSL, 10 disputas WAL forçadas passaram na aquisição da trava; a suíte completa do CI Linux não foi executada.

### Tentativa de release 0.10.8

- Removida a prévia HTML de paleta apontada pelo Microsoft Defender no ZIP do código-fonte e ajustada a referência na documentação. A causa da detecção não foi confirmada.
- A publicação foi interrompida: no GitHub Actions, o teste de restauração concorrente em WAL falhou com `database is locked`. A tag `v0.10.8` permanece, mas a release não foi publicada.

### Interface — ajustes em diálogos

- **Recuo de campos numéricos:** aplicado `setTextMargins` (`DIMENSOES.espacamento`) no editor interno dos spinboxes em venda, condicional (desconto, quantidade e preço), recebimento, parcelas do pagamento e diálogos de quantidade/preço de custo/preço de venda do pedido; `solicitar_preco_venda` ganhou o parâmetro `ajustar_recuo_campo`.
- **Tamanho de janelas:** `FornecedorSelectionDialog` (médio) e `ProdutoSelectionDialog` (grande) passaram a usar `DialogSizeMixin`.
- **Pagamento:** removido o frame "Valor de Entrada"; `valor_entrada` permanece 0.0 em `get_dados()` por compatibilidade com a venda.
- **Ícone:** removido `setWindowIcon` relativo de `ClienteSelectionDialog`, que anulava o ícone da aplicação na barra de título.
- **Pedido:** botões do diálogo "Frete e Desconto" trocados por `QDialogButtonBox`, igual aos demais diálogos.
- **Teste Windows:** a asserção de largura da coluna Nome agora verifica a regra de dimensionamento responsivo, em vez de exigir largura fixa.
- **ROADMAP:** Fase D ajustada com validação de estados visíveis de contraste e conferência de navegação por teclado.

### Release 0.10.7

- Inclui as melhorias de interface, os ajustes em diálogos, a inclusão de recursos visuais no pacote e a validação isolada dos instaladores e do launcher registrados abaixo.
- A tag `v0.10.6` não publicou a release porque dois testes de diálogo falharam no runner Linux ao acessar `QLineEdit.cursorRect()`. O teste agora verifica as margens públicas do editor; a tag não foi reutilizada.
- Validação local em Windows: Ruff passou; pytest aprovou 353 testes (1 ignorado).

## 2026-11-08

### Alterações após 0.10.5

- **Interface:** implementados tokens centralizados para temas claro e escuro, preferência de tema persistida e estilos consolidados. Foram adicionados ícones SVG com licenças, componentes compartilhados para formulários e listagens, navegação mais compacta e ajustes de rolagem e dimensionamento de diálogos.
- **Empacotamento:** o gerador de releases passou a incluir os novos ícones e arquivos de licença; Pillow foi declarado nas dependências.
- **Testes e validação:** ajustes em testes de backup e atualização; validação em diretórios isolados no Windows dos instaladores 0.10.4/0.10.5 e do launcher, cobrindo atualização assinada, abertura da versão nova, preservação de banco fictício, rollback após falha, reparo de `cryptography` e preservação do launcher quando a instalação de dependências falha.

As alterações foram consolidadas na release 0.10.7. Os itens ainda pendentes permanecem no `ROADMAP.md`.
