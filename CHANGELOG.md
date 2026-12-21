# Histórico de versões

Este arquivo registra as alterações relevantes do PLUMA a cada versão, seguindo as recomendações do [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).

As alterações são organizadas nas categorias:

- **Adicionado:** novas funcionalidades.
- **Alterado:** mudanças em funcionalidades existentes.
- **Descontinuado:** funcionalidades que serão removidas em versões futuras.
- **Removido:** funcionalidades retiradas.
- **Corrigido:** correções de erros e comportamentos inesperados.
- **Segurança:** melhorias relacionadas à proteção e segurança do sistema.

## [Unreleased]

## [0.19.1] - 2026-12-20

### Alterado

- Na lista de parcelas pelo navegador, o destaque do valor diz o que soma ("Total vencido" ou "Total em aberto", conforme o filtro) e ocupa menos espaço.
- As listas pelo navegador (parcelas, clientes, condicionais, vendas e produtos) passam de página com os botões "Anteriores" e "Próximas", de 100 em 100, em vez de mostrar só os 100 primeiros registros.
- No iPhone, o PLUMA pelo navegador pode ser adicionado à tela de início pelo Safari: abre em tela cheia, com o ícone da Pluma e sem zoom de pinça ou de dois toques.

## [0.19.0] - 2026-12-20

### Adicionado

- Acesso pelo navegador, opcional e desligado por padrão (Configurações, Acesso pelo navegador). Com o Pluma aberto, mostra parcelas em aberto, clientes, condicionais, vendas, produtos e fornecedores, e permite receber parcelas com as mesmas regras do sistema. Na venda, aparece quem recebeu cada parcela pelo navegador. Funciona no próprio computador; o acesso de fora da loja, com login pela Cloudflare, ainda está em fase de teste.

### Alterado

- O banco de dados é atualizado na primeira abertura desta versão, com um backup automático antes. Depois disso, as versões anteriores do aplicativo não abrem o banco atualizado nem os backups feitos nesta versão.
- Recebimentos: se o valor da parcela mudou por outro recebimento enquanto a janela estava aberta, o Pluma avisa, não registra nada e mostra os valores atuais.

## [0.18.0] - 2026-12-19

### Adicionado

- EAN automático e único nos produtos. Produto cadastrado sem EAN recebe um EAN-13 gerado a partir do código (começa com 2, faixa reservada para uso interno), e apagar o EAN no cadastro volta ao automático. O EAN digitado precisa ter 13 dígitos com o dígito verificador correto, e o PLUMA não aceita dois produtos com o mesmo EAN. No cadastro em lote, cada produto recebe o seu EAN. Os produtos já cadastrados recebem o EAN automático na atualização.
- Quadro Produtos em Configurações, para escolher se a cor e o tamanho são obrigatórios no cadastro de produtos. Por padrão os dois continuam obrigatórios, como antes; desmarcados, o produto pode ser salvo sem eles. Produtos já cadastrados sem cor ou tamanho continuam sendo vendidos normalmente.
- Grupo, subgrupo e coleção no cadastro de produtos, opcionais e independentes entre si. São listas como as de cor e tamanho, com o botão "+" para incluir e excluir itens. Na tela Produtos e no relatório de produtos, os filtros de grupo, subgrupo e coleção aparecem quando algum produto tem o campo preenchido.
- Listas do cadastro de produtos em Configurações: cores, tamanhos, grupos, subgrupos e coleções podem ser incluídos, renomeados e excluídos. Renomear muda também todos os produtos que usam o nome, inclusive os inativos. Cada lista não aceita nomes iguais, mesmo que só mudem maiúsculas, acentos ou espaços: o Pluma avisa que o nome já existe e não altera nada.
- Movimentações de estoque: ao editar um produto, a aba Movimentações mostra cada entrada e saída com data, tipo, quantidade, saldo e origem (pedido recebido, venda, venda cancelada ou excluída, devolução, ajuste ou contagem). São registradas a partir desta versão; condicionais não entram, porque só reservam as peças.
- Preço promocional no cadastro de produtos, com início e fim opcionais: sem datas, vale até ser removido. Precisa ser menor que o preço de venda e pode ficar abaixo do markup mínimo. Na venda e na condicional, incluir um produto com promoção no dia abre uma janela com os dois preços para escolher; o normal vem selecionado. Cada produto tem um só preço na venda: o último escolhido vale para todas as unidades.
- Tela Estoque, no menu lateral, com as abas Movimentações e Inventário. Movimentações mostra as movimentações de todos os produtos, com data e hora, tipo, quantidade, saldo e origem. Dá para filtrar por nome do produto, tipo, entradas ou saídas e período (abre nos últimos 30 dias), e buscar pelo código (F3) ou EAN (F4) em qualquer data. Os totais de entradas e saídas acompanham os filtros. O botão "Ajustar estoque…" registra o ajuste de qualquer produto sem abrir o cadastro, e "Relatório" gera o PDF das movimentações exibidas.
- Inventário de estoque: conte todos os produtos ou só os de um grupo, subgrupo, coleção ou fornecedor. Cada leitura do código de barras soma uma peça, ou você informa o total (F6 alterna). A contagem é salva na hora e pode ser pausada e retomada. As peças em condicional aparecem separadas das que estão na loja e não contam como falta. Ao finalizar, o Pluma lança as diferenças nas movimentações, e os produtos do inventário que não foram contados ficam com estoque 0 (só as peças em condicional permanecem); antes de confirmar, ele avisa quantos são. Dá para imprimir a folha de contagem e o relatório das diferenças. Dá para vender durante o inventário: as vendas feitas depois da contagem de um produto continuam valendo.

### Alterado

- Venda e condicional: ao incluir um produto, o Pluma pede só a quantidade e usa o preço de venda do cadastro. O campo de preço da entrada rápida e a janela de preço da busca (F3) saíram; na entrada rápida, o Enter na quantidade já inclui o item. Para negociar o valor, use o desconto (F10). No pedido, o custo continua sendo digitado.
- Nas tabelas do cadastro de produto, do "Em aberto" do cliente e das listas de cores, tamanhos e grupos, a roda do mouse muda a linha selecionada, como nas demais telas.
- O banco de dados é atualizado na primeira abertura desta versão, com um backup automático antes. Depois disso, as versões anteriores do aplicativo não abrem o banco atualizado nem os backups feitos nesta versão.
- Nova organização da tela Configurações: os cartões ficam numa coluna só, agrupados nas seções Empresa, Produtos e estoque, Clientes e vendas, Aparência e Backup. À esquerda, um índice leva direto a cada seção e acompanha a rolagem, e o campo "Buscar configuração" mostra só os cartões com as palavras digitadas (sem diferença de acentos ou maiúsculas). Os cartões escondidos pela busca não perdem as alterações, e a barra "Há alterações não salvas" continua salvando tudo de uma vez.
- Os atalhos da área de trabalho e do menu Iniciar passam a se chamar "Pluma" em vez de "MainERP". Os atalhos antigos são substituídos ao executar o instalador atualizado; o item fixado na barra de tarefas não é alterado.
- Cadastro de produto: o preço de custo e o markup ficam lado a lado, e o fornecedor ao lado da coleção, para a janela continuar cabendo na tela.
- O estoque não é mais digitado no cadastro do produto. O botão "Ajustar estoque…" registra uma entrada, uma saída ou uma contagem, sempre com o motivo, e mostra o resultado antes de confirmar. O ajuste vale na hora, mesmo que o cadastro seja cancelado depois.
- Valores em dinheiro aparecem nas telas igual aos relatórios em PDF: valores negativos com o sinal antes do R$ ("-R$ 25,00" em vez de "R$ -25,00") e meio centavo arredondado para cima.

### Corrigido

- Pedido: o desconto não pode mais ficar maior que o subtotal dos produtos quando itens são removidos ou alterados depois de aplicá-lo. Antes, a diferença era abatida do frete e o total podia chegar a zero. Ao confirmar, o Pluma avisa e pede para ajustar o desconto.
- Pedido e condicional: ao cancelar a janela e escolher Salvar, o que não pôde ser salvo continua aberto para correção. Antes, a janela fechava e o que foi digitado se perdia. No pedido, isso também acontecia ao fechar pelo X.
- Converter uma condicional em venda mantém os preços e o desconto combinados na condicional. Antes, a venda abria com o preço atual do cadastro e sem o desconto. Se algum item não puder entrar na venda, o Pluma avisa quais são.
- Editar um pedido quando os itens não puderam ser lidos do banco mostra uma mensagem de erro, em vez de abrir o pedido vazio. Antes, adicionar um item e salvar apagava os itens que já estavam no pedido.
- Condicional: incluir de novo um produto com outro preço atualiza também o preço unitário. Antes, só o subtotal mudava, e os dois não batiam.
- Clientes e Fornecedores: o título da coluna Código não aparece mais cortado. Em Fornecedores, com a janela estreita ou a escala do Windows em 150%, a coluna Observação diminui antes do Nome, e os nomes longos deixam de ser cortados.

## [0.17.0] - 2026-12-06

### Adicionado

- Venda, condicional e pedido: o cliente (ou o fornecedor) pode ser escolhido digitando o código e teclando Enter; a lupa ao lado (F2) continua abrindo a busca. Código inexistente, inválido ou de cadastro inativo mostra um aviso e mantém o cliente já escolhido. As janelas abrem com o cursor nesse campo.
- Entrada rápida de produtos aceita o código de barras (EAN), além do código do produto, e passa a existir também no pedido, com o custo unitário. Ao lado dos campos aparece a descrição do produto encontrado; avisos (produto não encontrado, inativo, sem preço ou sem estoque) ficam na cor de atenção. Produto inativo não entra mais pelo código.
- Botão "Alterar qtde" nos itens de venda, condicional e pedido, também pelo Enter ou duplo clique no item, conferindo o estoque disponível na venda e na condicional.
- Modo Retirar na condicional (F6 ou o botão Retirar): digitando o código ou o EAN e a quantidade, as peças saem da condicional, e o item é removido ao chegar a zero. O modo continua ligado até teclar F6 de novo ou clicar em Incluir; enquanto isso, a linha fica com borda vermelha e sem o campo de preço.

### Alterado

- Novo ícone do Pluma: a pluma clara sobre um quadrado azul-escuro, nas mesmas cores da tela de abertura. O ícone passa a ter todos os tamanhos usados pelo Windows (de 16 a 256 px) e fica nítido na barra de tarefas. Ao abrir, o Pluma também atualiza o ícone dos atalhos da área de trabalho e do menu Iniciar quando ele muda numa atualização, sem precisar reinstalar (em alguns computadores, o Windows só mostra o ícone novo depois de reiniciar a sessão).
- Setas no campo de busca: nas listagens e nas janelas Selecionar Cliente, Produto e Fornecedor, as setas para cima e para baixo (e PageUp/PageDown) movem a linha selecionada da tabela enquanto o cursor continua na busca. Assim dá para digitar parte do nome, descer até o registro com as setas e confirmar com Enter, sem usar o mouse.
- Novo desenho das janelas de venda, condicional e pedido: abrem maximizadas sobre o sistema, sem o título grande; a devolução prevista da condicional fica na linha do cliente; as ações dos itens ficam numa barra acima da tabela, com a observação à direita marcada com ✓ quando preenchida; e o rodapé, numa linha só, mostra a quantidade de itens e de peças, os totais e os botões de confirmar e cancelar juntos à direita.
- Cadastro de cliente: a caixa "Cliente ativo" saiu do formulário, como já acontecia no de fornecedores; o cliente passa a ser inativado ou reativado só pelo botão Inativar/Reativar da tela Clientes, e salvar o cadastro mantém a situação. O campo Observações ocupa o espaço livre. As abas Parcelas e Vales ganharam aparência de ficha: a aba aberta fica destacada, ligada à tabela, com uma linha azul em cima, e sem a faixa escura que aparecia atrás das abas. A mesma aparência vale para as abas da janela Sobre.
- Navegação pelo teclado nas listagens e janelas: ao abrir uma tela pela barra lateral, o cursor já fica na tabela, e os atalhos (Ctrl+N, Ctrl+F, Delete etc.) funcionam sem precisar clicar nela; Enter ou duplo clique na linha abre a edição (em Recebimentos, o recebimento da parcela); o Tab passa da tabela e do campo Observação para o próximo campo, em vez de ficar preso neles (as setas continuam movendo a seleção); e nas janelas Selecionar Cliente, Fornecedor e Produto, Ctrl+N também cadastra um novo registro, como nas listagens (F1 continua funcionando).
- Navegação pelo teclado mais visível: o botão, a caixa de marcação ou a opção com foco ganham uma borda azul destacada; a linha selecionada nas tabelas tem uma linha azul em cima e embaixo; campos e listas desativados ficam acinzentados; no tema escuro, a caixa marcada e a aba ativa ficaram mais visíveis. Clicar nos botões da barra de ações das listagens não tira mais o foco da tabela, então as setas, o Enter e o Delete continuam funcionando logo depois.
- Em Configurações, os botões "Restaurar…" (que apenas abre a janela de restauração) e "Remover" (logotipo) deixaram de ser amarelo e vermelho e ficaram neutros. O vermelho fica reservado para ações que apagam, cancelam, inativam ou substituem dados, como Excluir e "Restaurar este backup". O aviso "Modificações não salvas" das telas de venda, condicional e pedido passou a aparecer na cor de atenção do tema.
- Colunas das tabelas padronizadas nas telas e nos relatórios em PDF: os produtos começam sempre por Código, Descrição, Cor e Tamanho; os itens de venda, condicional e pedido seguem com Referência, Qtde, Preço unit. (Custo unit. no pedido) e Total, com valores à direita; vendas, condicionais, pedidos, recebimentos e devoluções começam por Nº, Data e Cliente (ou Fornecedor); os cadastros mostram "Código" no lugar de "ID"; "Status" passou a "Situação" nas telas e nos filtros; e os nomes ficaram iguais entre telas e PDFs (por exemplo, "Preço de venda", "Devolução prevista", "E-mail").
- As listagens deixaram de usar cores para indicar situação: o status de pedidos, recebimentos e condicionais e o desconto dos pedidos aparecem em texto normal. A listagem de Condicionais ganhou a coluna Situação (Ativa, Vencida, Devolvida ou Convertida), e em Recebimentos a parcela em aberto com vencimento passado aparece como "Vencido". Clientes, fornecedores e produtos inativos continuam em vermelho.
- Botões das janelas padronizados: o botão de confirmar é sempre azul e fica à esquerda de Cancelar, e mostra o nome da ação no lugar de "OK" (Salvar nos cadastros, Selecionar nas janelas de seleção, Confirmar na forma de pagamento, Receber no recebimento, Aplicar em frete e desconto). As janelas de seleção e a forma de pagamento passaram a destacar o botão de confirmar. Os botões F10 de desconto e de frete deixaram de ser amarelos, cor que fica reservada para avisos.
- Nova aparência da tela de abertura e da janela de atualização: fundo azul-escuro em gradiente, o símbolo e o nome Pluma lado a lado, uma barra de progresso fina e o percentual concluído. As duas telas são iguais nos temas claro e escuro. A tela de abertura mostra apenas a etapa em andamento e a versão. Em instalações já existentes, a nova janela de atualização só aparece depois de executar o instalador novamente; a tela de abertura muda com a atualização normal.
- Padronização visual das telas: os valores em reais aparecem com separador de milhar (R$ 1.234,56) e as colunas de valor das listagens ficam alinhadas à direita; o resumo financeiro das telas de venda, condicional e pedido fica à direita, sob a coluna de valores; as listas suspensas têm uma seta simples e as opções únicas (como Todos/Concluída/Cancelada) são redondas; os filtros dos relatórios deixaram de repetir o título dentro da janela; o título de Restaurar backup segue o das outras telas; o campo de observações do cadastro de fornecedores ocupa o espaço livre; o cadastro de fornecedores deixou de ter a opção de status, e o fornecedor passa a ser inativado ou reativado só pelo botão Inativar/Reativar da tela Fornecedores (ao salvar o cadastro, a situação fica como estava); no visualizador de PDF, o fundo em volta das páginas ficou cinza no tema claro e os botões de página, zoom e busca ficaram do tamanho dos campos ao lado; o nome aparece como "Pluma" nas telas e mensagens; em telas com o Windows em 150%, a descrição dos produtos não é mais cortada (as colunas Cor e Fornecedor estreitam antes), o filtro de Produtos não se sobrepõe à opção "Mostrar inativos", os campos de Configurações mostram o começo do texto e o resumo financeiro de venda, condicional e pedido ocupa uma linha só, deixando mais itens visíveis; e o rodapé passou a "© OTC Technology - Pluma", com a versão mantida na barra lateral.

### Corrigido

- No tema escuro, a opção marcada que estava com o cursor (por exemplo, a forma de pagamento escolhida) ganhava uma borda branca. Agora a borda é azul-clara, como a das outras opções com foco.
- Uma falha ao finalizar uma venda (por exemplo, o banco ocupado por um backup ou o estoque alterado durante o pagamento) podia deixar a venda gravada pela metade: sem itens, sem a baixa de estoque ou, no crediário, sem as parcelas. Agora a venda, os itens, a baixa de estoque, as parcelas e o uso do vale-troca são gravados juntos: se algo falhar, nada fica gravado e a venda pode ser refeita.
- Ao converter uma condicional em venda, a condicional passa a ser marcada como convertida junto com a venda. Antes, uma falha nessa etapa deixava a venda gravada e a condicional ainda ativa, com os produtos reservados.

## [0.16.0] - 2026-12-05

### Adicionado

- Listas de cores e tamanhos no cadastro de produtos. Cor e Tamanho passaram a ser listas suspensas, que funcionam como a do fornecedor (o clique abre a lista, digitar o começo do nome vai direto ao item, Backspace ou Delete deixam em branco). O botão "+" ao lado de cada lista abre uma janela com as cores (ou os tamanhos) cadastrados, o botão "Nova cor" ("Novo tamanho") para incluir e o botão Excluir, no topo, para excluir o item selecionado. Uma cor ou um tamanho em uso em algum produto ativo não pode ser excluído. As listas começam com as cores e os tamanhos dos produtos já cadastrados, e o produto que usa um valor fora da lista continua com ele.
- Campo Markup no cadastro do produto, entre o preço de custo e o preço de venda: ao informar o markup, o preço de venda é calculado a partir do custo, e ao mudar o preço de venda (ou o custo) o markup é recalculado. O markup é o percentual sobre o custo; sem custo, o campo fica desabilitado.
- Quadro Preços em Configurações, com a opção "Exigir markup mínimo" (desmarcada por padrão). Marcada, o preço de venda não pode ficar abaixo do custo mais esse percentual: o cadastro do produto mostra o preço mínimo e não salva abaixo dele. É conferido ao cadastrar um produto ou ao mudar o custo ou o preço; produtos já cadastrados abaixo do mínimo continuam sendo vendidos normalmente.
- Quadro Clientes em Configurações, para tornar obrigatórios no cadastro de clientes o CPF/CNPJ, o e-mail e o telefone (por padrão, nenhum). Os campos marcados são exigidos ao cadastrar ou editar um cliente e aparecem como "(obrigatório)" no cadastro; quem já está cadastrado sem eles só precisa completá-los ao ser editado. O nome passa a ser sempre obrigatório.
- Relatório de devoluções, pelo botão Relatório na tela Devoluções, com o período e o cliente filtrados na tela (ou só a devolução buscada pelo número). Lista cada devolução com o valor devolvido, o abatido das parcelas, o ressarcido e a forma, e traz nos totais o ressarcido em dinheiro, Pix, cartão e vale-troca; num ressarcimento misto, cada parte entra na sua forma.
- Opção "Permitir estoque negativo", no novo quadro Estoque de Configurações, desmarcada por padrão. Marcada, vendas e condicionais podem passar do estoque disponível: o PLUMA mostra o disponível, as unidades reservadas em condicionais e quanto o estoque ficará negativo, e pede confirmação. O cadastro do produto também passa a aceitar estoque negativo. Desmarcada, nada muda: vendas, condicionais e cadastro não deixam o estoque ficar negativo. A opção pode ser desmarcada a qualquer momento, e o estoque que já estiver negativo permanece como está.

### Alterado

- O banco de dados é atualizado na primeira abertura desta versão, com um backup automático antes. Depois disso, as versões anteriores do aplicativo não abrem o banco atualizado nem os backups feitos nesta versão.
- No cadastro de produtos, o fornecedor passou para o quadro "Informações do Produto", abaixo da referência, como uma lista suspensa no lugar do botão Selecionar. O clique abre a lista; digitar o começo do nome vai direto ao fornecedor; Backspace ou Delete deixam o campo em branco (produto sem fornecedor). A lista mostra os fornecedores ativos e, se for o caso, o fornecedor inativo já ligado ao produto.
- Nos cadastros de clientes e fornecedores, o Enter passa para o campo seguinte, como no cadastro de produtos, até a observação e depois o botão Salvar; antes, o Enter em qualquer campo salvava o cadastro.
- Clientes com parcelas em aberto, condicionais em aberto ou vale-troca com saldo não podem mais ser inativados, nem pelo botão de inativar nem desmarcando "Cliente ativo" no cadastro; o aviso lista as pendências. Da mesma forma, fornecedores com produtos ativos cadastrados ou pedidos pendentes não podem ser inativados. Quem já está inativo continua como está e pode ser reativado.
- Os dados da empresa em Configurações seguem as mesmas regras de clientes e fornecedores: CNPJ, telefone e e-mail, quando preenchidos, são conferidos ao salvar, e o telefone é gravado só com os números.
- E-mail e telefone de clientes e fornecedores, quando preenchidos, passam a ser conferidos ao salvar: o e-mail precisa ter o formato nome@dominio.com, e o telefone, o DDD e o número (10 ou 11 dígitos; o celular começa com 9 depois do DDD). O telefone passa a ser gravado só com os números e aparece formatado, como (11) 99999-8888, nas telas e no cabeçalho dos PDFs. Cadastros antigos fora do formato ficam como estão e só precisam ser corrigidos quando editados.
- CPF e CNPJ de clientes, e CNPJ de fornecedores e da empresa, passam a ser conferidos ao salvar: documentos com dígitos verificadores errados não são aceitos, e o mesmo CPF/CNPJ não pode ser usado em dois clientes (nem o mesmo CNPJ em dois fornecedores), com ou sem pontuação; a mensagem informa quem já usa o documento. O campo continua opcional. O CNPJ alfanumérico, emitido pela Receita desde julho de 2026, é aceito. Os documentos passam a ser gravados sem pontuação e aparecem formatados nas telas e nos PDFs. Cadastros antigos com documento inválido ficam como estão, mas, ao editá-los, só é possível salvar depois de corrigir ou apagar o documento; inativar e reativar não exigem a correção.
- As listas de produtos seguem a mesma ordem e os mesmos nomes de coluna: Código, Descrição, Cor e Tamanho. Vale para a tela Produtos, a seleção de produto, os itens de venda, condicional e pedido, a escolha dos itens da devolução, os comprovantes de venda, condicional e pedido e o relatório de produtos. Nos comprovantes de venda e de condicional, a cor passa a vir antes do tamanho, e a devolução ganhou a coluna Código.
- O comprovante de devolução mostra o código, a cor e o tamanho de cada item devolvido.
- O relatório de vendas ganhou a coluna "Devolvido", com o valor já devolvido de cada venda, e, nos totais, "Devoluções" e "Total líquido". O total de cada venda e o valor total continuam sendo os originais.
- Logos de empresa com mais de 600 pixels no lado maior são reduzidos ao salvar, sem mudar a proporção. Deixam o banco e os PDFs mais leves, sem perda visível na impressão.

### Removido

- Caixa "Produto Ativo" do cadastro de produtos. Para inativar ou reativar um produto, use o botão Inativar/Reativar da tela Produtos.
- Colunas "Lucro %" e "Markup %" da tela Produtos.

### Corrigido

- No cadastro de produtos, o Enter no preço de custo deixava o cursor parado quando o markup estava desabilitado; agora vai para o preço de venda.
- Relatórios e comprovantes não terminam mais com uma página em branco quando o conteúdo chega ao pé da página.
- Se o arquivo do logo for apagado ou trocado depois de escolhido, Configurações avisa e não salva, em vez de mostrar um erro genérico.
- Quando um backup manual não passa na verificação e não pode ser apagado, a mensagem informa onde está o arquivo e pede para apagá-lo e não usá-lo para restaurar. Antes, ela dizia que a cópia tinha sido descartada.
- Um produto não é mais inativado quando o PLUMA não consegue conferir se ele está em pedidos ou condicionais ativos: a inativação é recusada e o motivo é informado. Antes, a falha era tratada como se não houvesse nenhum vínculo.

## [0.15.1] - 2026-12-05

### Corrigido

- No visualizador de relatórios e comprovantes, o zoom com Ctrl + roda do mouse funciona desde a abertura, nos mesmos passos dos botões, e a porcentagem do seletor de zoom acompanha a mudança. Os passos partem do tamanho que aparece na tela, também em "Largura da página" e "Página inteira".

## [0.15.0] - 2026-12-03

### Adicionado

- Devolução de itens de vendas, total ou parcial, pelo botão Devolver em Vendas. O valor considera o desconto da venda, os itens voltam ao estoque e o ressarcimento é registrado em dinheiro, Pix ou cartão.
- Nas vendas no crediário, a devolução abate primeiro as últimas parcelas em aberto e só ressarce o que o cliente já pagou além dos itens que ficam com ele. Parcelas zeradas são canceladas, e o comprovante lista as parcelas ajustadas.
- Ressarcimento da devolução em vale-troca, emitido em nome do cliente da venda. O comprovante mostra o número do vale; o vale não tem validade e não é convertido em dinheiro.
- Uso do vale-troca no pagamento da venda: a tela mostra o saldo do cliente, o valor a usar e o restante, pago pela forma escolhida. No crediário, o vale reduz o valor financiado. Venda paga só com vale aparece com a forma "Vale-troca".
- Venda paga com vale-troca não pode ser excluída nem alterada; para desfazê-la, registre a devolução dos itens.
- Na devolução de uma venda paga com vale-troca, a parte paga com vale volta como vale; só o restante pode ser ressarcido em dinheiro, Pix ou cartão. O comprovante e a tela Devoluções mostram as duas partes.
- No cadastro de clientes, o quadro "Em aberto" mostra as parcelas e os vales-troca em aberto do cliente, com os totais.
- Tela Devoluções, com consulta por período e cliente e reimpressão do comprovante.
- Prazo de devolução configurável em Configurações. Após o prazo, o sistema pede confirmação antes de registrar a devolução.
- Relatórios e comprovantes abrem em um visualizador dentro do sistema, com navegação entre páginas, zoom, busca no texto e impressão. O visualizador abre maximizado e, enquanto estiver aberto, o restante do sistema fica bloqueado; minimizá-lo minimiza o sistema inteiro. Também é possível salvar uma cópia ou abrir o documento no leitor de PDF do Windows.

### Alterado

- O banco de dados é atualizado na primeira abertura desta versão, com um backup automático antes. Depois disso, as versões anteriores do aplicativo não abrem o banco atualizado nem os backups feitos nesta versão.
- Ao gerar um relatório ou comprovante, o documento abre direto, sem a mensagem com o caminho do arquivo.
- Relatório de vendas com novo visual, em página retrato e pensado para impressão: cabeçalho da empresa e paginação ("Página 1 de 2") em todas as páginas, quadro com os filtros usados, valores no formato brasileiro (R$ 1.234,56) e totais com quantidade de vendas, descontos, ticket médio e valor total. As vendas aparecem da mais recente para a mais antiga, como na tela.
- Relatório de pedidos no mesmo padrão: página retrato, quadro de filtros, valores no formato brasileiro, nomes de fornecedor completos e totais por situação (pendentes, recebidos e cancelados) com valor dos produtos, descontos, frete e valor total. As observações dos pedidos aparecem em um quadro ao final.
- Relatório de condicionais no mesmo padrão: página retrato, quadro de filtros, valores no formato brasileiro e totais com quantidade de condicionais, itens, contagem de ativas, convertidas e devolvidas e valor total. As condicionais aparecem da mais recente para a mais antiga.
- Relatório de recebimentos no mesmo padrão, agora em página retrato: quadro de filtros, parcela no formato "2/3", como na tela, no lugar do código interno, data e forma do pagamento só nas parcelas pagas, situação Aberta, Vencida ou Paga, linha de total e totais em aberto, vencido e recebido, com a quantidade de parcelas.
- Relatório de produtos no mesmo padrão, em página paisagem para caber as dez colunas sem cortar nomes: quadro de filtros, valores no formato brasileiro, linha de total com peças e valor em estoque e totais com quantidade de produtos. A coluna "Lucro %" saiu do relatório. Ao ordenar por nome, nomes acentuados ficam no lugar certo, como na tela. Quando nenhum produto passa nos filtros, o relatório é gerado com o aviso, em vez de mostrar falha.
- Comprovante de venda no mesmo padrão, mostrando a venda como foi registrada: itens com o total de cada linha, desconto, valor pago com vale-troca, entrada, valor financiado e as parcelas criadas na venda (número, vencimento e valor), sem a situação atual das parcelas. As devoluções da venda aparecem em um quadro, com os valores registrados na devolução. O arquivo leva o número da venda (`venda_12_Cliente.pdf`): duas vendas do mesmo cliente no mesmo dia não se sobrescrevem mais.
- Comprovante de pedido no mesmo padrão: dados do pedido com situação e data de recebimento, itens com nome, cor e referência completos (antes cortados), linha de total com a quantidade de peças, observações em um quadro e totais com valor dos produtos, desconto, frete e total do pedido, em formato brasileiro.
- Comprovante de condicional no mesmo padrão: dados com devolução prevista e situação, itens com o total de cada linha e nome completo, observações em quadro e totais com quantidade de peças, subtotal, desconto e total. O arquivo leva o número da condicional (`condicional_15_Cliente.pdf`): duas condicionais do mesmo cliente no mesmo dia não se sobrescrevem mais.
- Comprovante de devolução no mesmo padrão: dados da devolução e da venda, itens devolvidos com linha de total, parcelas ajustadas, quadro de ressarcimento (com as partes em vale-troca e na outra forma, quando houver), aviso do vale-troca e linha de assinatura do cliente.
- Comprovante de recebimento no mesmo padrão: dados do cliente, da venda e da parcela, e valores com o valor da parcela, o valor recebido e o saldo em aberto da venda após o pagamento. O número do comprovante passa a ser o do pagamento registrado, o mesmo para cada recebimento, em vez do código da parcela em aberto.
- Vendas com devolução não podem ser excluídas.
- Os títulos das listagens e o total de Vendas, Pedidos e Condicionais ficaram em destaque.
- Barra de ações padronizada em todas as listagens: a ação principal em azul, a de excluir, cancelar ou inativar separada e em vermelho leve, e Imprimir e Relatório à direita, com nomes curtos.
- Os botões comuns ganharam fundo azul claro e ficaram fáceis de distinguir dos desabilitados.
- As listagens abrem com a primeira linha do topo selecionada, também ao voltar para a tela.
- Clientes, Fornecedores e Produtos, e as janelas de seleção correspondentes, aparecem em ordem alfabética pelo nome, com nomes acentuados no lugar certo.
- Cabeçalho das telas simplificado: o título é só o nome da tela, sem textos que repetiam os filtros e a contagem de registros.
- Em Clientes, Produtos e Fornecedores, a opção "Mostrar inativos (F11)" fica nos filtros, como uma caixa de marcação.
- A caixa de marcação mostra um sinal de visto quando marcada.
- Filtros e ações aparecem em barras mais simples, sem moldura, deixando mais espaço para a lista. O botão Pesquisar saiu (Ctrl+F continua levando à busca).
- "Limpar filtros" só fica disponível quando há algum filtro aplicado.
- O campo de busca procura pelo nome. Clientes e Fornecedores ganharam busca por código (F3) e por CPF/CNPJ ou CNPJ (F4); Vendas, Pedidos, Condicionais e Devoluções, busca pelo número (F3), que encontra registros de qualquer data.
- A busca por nome ignora acentos e maiúsculas.
- Produtos podem ser filtrados por cor e por tamanho, em listas montadas com os valores cadastrados.
- As janelas Selecionar Cliente, Selecionar Fornecedor e Selecionar Produto têm os mesmos filtros das telas: busca por nome, código (F3), CPF/CNPJ ou CNPJ (F4) e, em produtos, cor, tamanho, EAN (F4) e referência (F5), além de "Limpar filtros". Abrem com a primeira linha selecionada.
- No cadastro de produto, o campo Cor vem antes de Tamanho, na mesma ordem das tabelas.
- Campos de data: ao clicar ou entrar com Tab, a data inteira é selecionada, e basta digitar os números (12112026 vira 12/11/2026). Ano com dois dígitos é completado ao sair do campo.
- Todos os campos de data ficam vermelhos enquanto a data for inválida, com a explicação ao passar o mouse; antes, o vencimento do pagamento, a data prevista da condicional e as datas dos relatórios não avisavam.
- Tela Sobre redesenhada, com o símbolo do PLUMA e três abas: Visão geral (o que o sistema faz e suporte), Novidades (mudanças da versão e histórico das 5 últimas) e Informações técnicas (versão, banco, último backup e pasta de dados). O botão "Copiar informações" prepara um texto para enviar ao suporte.
- Tela Configurações reorganizada em cartões. Os campos podem ser alterados direto, sem o botão Editar, e uma barra avisa quando há alterações não salvas, com Descartar e Salvar alterações; ao sair da tela com alterações pendentes, o sistema pergunta o que fazer.
- O endereço da empresa é informado em partes (CEP, logradouro, número, complemento, bairro, cidade e UF) e aparece montado nos comprovantes e relatórios. O endereço já cadastrado é mostrado em Logradouro para ser separado.
- Ao trocar o tema, o PLUMA oferece reiniciar para aplicá-lo na hora.
- Configurações mostra o último backup, manual ou automático, quantas cópias automáticas existem e um botão para abrir a pasta dos backups.
- Os campos de texto que selecionam o conteúdo ao entrar (nome, cor, tamanho, EAN e referência do produto, dados do fornecedor) passaram a selecionar também quando se clica neles, e não só com Tab.
- Campos numéricos (preços, estoque, quantidades, parcelas, descontos, valor recebido e prazo de devolução) aceitam o valor só pela digitação: a roda do mouse e as setas do teclado não alteram mais o número por engano. Ao entrar no campo, o valor fica selecionado.
- As listas suspensas abrem com altura limitada e rolagem, em vez de ocupar a tela inteira.
- A coluna Cor das tabelas de produtos ficou mais larga e mostra cores com até 20 caracteres sem cortar.
- Barra lateral reorganizada: símbolo da Pluma no topo, telas agrupadas em Movimento e Cadastros, Configurações e Sobre no rodapé junto da versão, nomes sem caixa alta e item ativo mais visível.
- Os botões que dependem de um registro ficam desabilitados até que um registro seja selecionado e quando a situação dele não permite a ação.
- Em Clientes, Fornecedores e Produtos, Inativar e Reativar viraram um único botão, que muda conforme o registro selecionado.
- A tecla Delete exclui, cancela ou inativa o registro selecionado na lista, sempre com confirmação.
- O contorno do item com foco na barra lateral passou de tracejado para contínuo.
- A tela de novidades exibida após uma atualização ganhou cabeçalho com o símbolo da Pluma, a mensagem "Tudo pronto! O PLUMA está atualizado.", a versão instalada e etiquetas com o número de novidades, melhorias e correções.
- Janela de restauração de backup redesenhada: os backups aparecem por data e origem (automático, manual, antes de restaurar ou de atualizar), a verificação é feita ao selecionar, e o painel ao lado mostra quantos clientes, produtos, vendas e outros registros o backup tem em comparação com os dados de hoje. A restauração exige marcar a confirmação de que os lançamentos posteriores ao backup serão perdidos.
- Quando um produto não pode entrar numa venda ou condicional porque todo o estoque está reservado, o aviso lista as condicionais que o reservam (número, cliente, devolução prevista e se está atrasada) e indica como liberá-lo. Na condicional, o aviso não fala mais em "vendido".

### Corrigido

- O comprovante de condicional ignorava o desconto e mostrava o valor cheio dos itens; agora o total é o mesmo da tela e do relatório.
- Pedidos recebidos depois das 21h ficavam com a data de recebimento do dia seguinte. Os pedidos já recebidos mantêm a data registrada.
- O relatório de pedidos não era gerado quando algum pedido do período tinha observação.
- O relatório de recebimentos ignorava o cliente digitado no filtro da tela e saía com todos os clientes.
- No relatório de recebimentos, uma parcela paga com valor diferente do original aparecia com o valor recebido na coluna Valor; agora mostra o valor da parcela, e o recebido entra no total recebido.
- Quando um relatório ou comprovante não pode ser gerado, o aviso explica a falha; antes, mostrava "Arquivo salvo em: None".
- Em Condicionais, "Limpar filtros" voltava o status para "Todos" em vez de "Ativas"; em Clientes, Produtos e Fornecedores, não desmarcava "Mostrar inativos".
- Data inválida nos filtros (inclusive em Devoluções) e no recebimento agora fica destacada em vermelho, com a dica do formato correto. Antes, o filtro deixava de ser aplicado sem nenhum aviso.
- Vendas antigas no crediário em que a soma da entrada, dos recebimentos e das parcelas em aberto não fechava com o total são corrigidas automaticamente na atualização: diferenças de até 5 centavos são acertadas na última parcela em aberto, e recebimentos lançados acima do total de uma venda já quitada passam a somar exatamente o total.

## [0.14.0] - 2026-11-30

### Adicionado

- Histórico de entradas de compra no cadastro do produto, com data, quantidade e valor unitário.

### Alterado

- Removida a tela de configurações avançadas, que apenas exibia valores sem permitir edição.
- Ajustadas a barra de progresso e a distribuição de espaço nos diálogos de backup e restauração.
- Redesenhada a tela de configurações da empresa com layout simples, alinhado e responsivo.
- Simplificados os diálogos de backup e restauração, priorizando formulário, tabela, status em texto e ações no rodapé.
- Padronizado o botão Editar da tela de configurações como ação secundária.
- Uniformizados os botões de logo, aparência e backup nas configurações.
- Destinos alternativos do instalador exigem execução sem atalhos e um local de dados explícito.
- Pedidos registram apenas valor de compra e quantidade; o recebimento atualiza somente o estoque.
- Itens em condicionais ativas ficam reservados: vendas e novas condicionais usam apenas o estoque disponível, e a devolução libera a reserva.
- Vendas exigem total mínimo de R$ 0,01 em todas as formas de pagamento; o crediário exige pelo menos R$ 0,01 por parcela.

### Corrigido

- Corrigido o dimensionamento do diálogo de restauração em 150% e a largura do botão de tema nas configurações.
- Corrigida a atualização da listagem de pedidos ao alterar período ou status dos filtros.
- Unificado o total dos pedidos, incluindo desconto e frete também nas atualizações pelos utilitários.
- Pedidos já recebidos ou cancelados não podem mais ser recebidos novamente nem cancelados, evitando entrada de estoque em duplicidade; falhas no recebimento não deixam o estoque parcialmente atualizado.
- Validados quantidade e valor dos itens dos pedidos na gravação; criação e edição agora salvam cabeçalho e itens atomicamente.
- Validados quantidades, preços e descontos de condicionais no modelo; condicionais encerradas não podem ser editadas, excluídas nem ter o status alterado novamente.
- Unificado o prazo padrão de devolução das condicionais em dois dias; datas inválidas ou anteriores à saída são recusadas.
- O estoque disponível, incluindo reservas de condicionais, é conferido novamente após a confirmação do pagamento.
- Alinhado o preço ao subtotal ao adicionar novamente um produto com preço diferente à venda.
- Cancelamento e exclusão protegem parcelas pagas e devolvem o estoque apenas uma vez; vendas canceladas não podem ser excluídas.
- Vendas com parcelas em aberto podem ser canceladas se nenhuma parcela tiver sido paga; as parcelas abertas deixam de ser cobradas. Ao excluir uma venda com entrada, o sistema avisa que ela não será estornada.
- Recebimentos acima do valor da parcela quitam as próximas parcelas por ordem de vencimento sem contar o valor recebido em duplicidade; valores acima do saldo devedor da venda são recusados.
- Diferenças de recebimentos parciais são divididas entre as parcelas sem sobra de centavos, e parcelas canceladas não podem ser recebidas.
- Recebimentos com data futura, anterior à venda ou inválida e formas de pagamento diferentes de Dinheiro, Pix ou Cartão são recusados.

## [0.13.1] - 2026-11-20

### Corrigido

- Corrigida a exibição do aviso ao abrir o sistema sem um launcher compatível.

## [0.13.0] - 2026-11-20

### Alterado

- Os valores monetários passam a ser armazenados exclusivamente em centavos, preservando os valores já registrados.
- A atualização do banco exige o launcher compatível. Versões anteriores do aplicativo não abrem o banco migrado.

## [0.12.1] - 2026-11-20

### Alterado

- O histórico de entradas do produto agora aparece ao lado esquerdo do formulário.
- Padronizado o nome visível do produto como PLUMA na interface, no instalador e nas mensagens.

### Corrigido

- O launcher evita abrir versões incompatíveis com o banco e orienta a recuperação sem descartar lançamentos.
- Evitada a sobrescrita de arquivos existentes durante o teste de escrita do destino do backup manual.
- Backups automáticos recentes e novos agora passam por validação de esquema e consistência antes da retenção.
- O backup manual mantém o destino escolhido se o pendrive for desconectado e permite voltar ao sistema e tentar novamente.

## [0.12.0] - 2026-11-18

### Alterado

- Aprimorado o diálogo de backup, com barra de progresso no estilo do splash, mensagens mais legíveis e resultado no próprio diálogo.
- O valor de entrada no crediário passa a ser informado por digitação, sem incrementos por setas ou roda do mouse.
- Ajustado o dimensionamento do diálogo de seleção de produtos para evitar rolagem horizontal em telas estreitas.

### Corrigido

- Reforçada a verificação de backups manuais e automáticos após a gravação, descartando cópias com tamanho, hash ou integridade inválidos.

## [0.11.2] - 2026-11-17

### Adicionado

- Restaurada a opção de informar entrada nas vendas em crediário, com parcelamento do saldo.

### Alterado

- Redesenhada a tela de abertura do sistema com a identidade visual Pluma, barra de progresso e indicação da etapa de carregamento.
- Redesenhada a janela exibida durante as atualizações, com a identidade visual Pluma e barra de progresso do download e da instalação.
- Atualizada a identidade do produto para PLUMA em telas, avisos e ícone. Para receber a nova janela de atualização, instalações existentes precisam atualizar o launcher pelo instalador.

### Corrigido

- Corrigida a seleção do valor de entrada ao clicar no campo de crediário.
- Corrigida uma disputa de travas ao aplicar a mesma restauração simultaneamente em modo WAL.

### Removido

- Removida a exclusão automática de arquivos de desenvolvimento da pasta de origem após a instalação pelo ZIP de código.

## [0.10.10] - 2026-11-10

### Alterado
- Reformulada a janela Sobre, com informações institucionais e canal de suporte.

### Adicionado
- Link clicável para contato com o suporte por e-mail.
- Exibição automática da versão instalada e da data de lançamento.

## [0.10.9] - 2026-11-09

### Corrigido

- Corrigida uma falha na restauração do banco de dados causada por disputas momentâneas pelo acesso exclusivo ao arquivo.

### Removido

- Removida a prévia HTML da paleta de cores do código-fonte após alerta do Microsoft Defender.

## [0.10.7] - 2026-11-09

### Adicionado

- Adicionados temas claro e escuro.
- Adicionados ícones SVG monocromáticos.

### Alterado

- Padronizados os estilos, formulários, listagens e dimensões dos diálogos.
- Ajustadas a navegação e as margens dos campos numéricos.
- Aprimorados o dimensionamento e a apresentação dos diálogos de seleção e pedidos.

## [0.10.5] - 2026-11-08

### Corrigido

- Corrigida a preparação da dependência de assinatura no runtime principal do launcher, garantindo seu funcionamento também em instalações existentes antes da atualização do aplicativo.

## [0.10.4] - 2026-11-08

### Adicionado

- Adicionada verificação em segundo plano dos backups automáticos e manuais recentes.
- Adicionados avisos na barra de status sobre a idade dos backups, resultados e falhas de agendamento ou retenção.

### Alterado

- Reforçada a verificação dos backups, com alertas e novas tentativas em caso de arquivos inválidos ou inacessíveis.
- Aprimorada a segurança da restauração, com validação dos dados e referências antes de alterar o banco atual.
- Reforçada a proteção contra operações simultâneas durante a preparação e execução de restaurações.
- Aprimorado o tratamento de falhas na restauração, com orientações para preservar o banco de dados e os arquivos necessários à recuperação.
- Ajustado o controle de retenção para evitar exclusões indevidas quando forem identificadas datas futuras nos backups.

### Corrigido

- Corrigidas falhas de concorrência durante a restauração do banco de dados.
- Corrigida a possibilidade de sobrescrita de arquivos durante a criação simultânea de backups.
- Corrigida a retomada do agendamento de backups automáticos após fechamentos interrompidos.
- Corrigida a identificação de backups manuais criados no mesmo segundo, evitando nomes duplicados.

## [0.10.2] - 2026-11-07

### Alterado

- Aprimorado o instalador autocontido, que agora utiliza uma pasta temporária removida após a execução, sem apagar arquivos do usuário.
- Adicionado um atalho complementar na pasta do sistema durante a instalação pelo instalador.

### Corrigido

- Corrigida a limpeza de arquivos de desenvolvimento após a instalação pelo ZIP de código, preservando checkouts Git e dados existentes.

## [0.10.1] - 2026-11-07

### Corrigido

- Corrigida a identificação visual do aplicativo nos atalhos, permitindo ao Windows associar corretamente o ícone à janela e à barra de tarefas.

## [0.10.0] - 2026-11-07

### Adicionado

- Adotado o versionamento semântico estável no formato MAJOR.MINOR.PATCH.
- Adicionada a assinatura digital dos pacotes de atualização com Ed25519.
- Adicionada a validação de assinatura, hash SHA256 e versão dos pacotes antes da instalação de atualizações online.
- Adicionados ambientes Python isolados por versão para preservar a possibilidade de rollback.

### Alterado

- Aprimorado o processo de geração de releases, com validação do formato de versão e da tag correspondente.
- Aprimorado o instalador para verificar a versão ativa antes de confirmar a conclusão da instalação.
- Restringidos os arquivos incluídos nos pacotes de distribuição.

### Corrigido

- Corrigido o funcionamento dos backups manuais com SQLite, garantindo snapshots consistentes mesmo com WAL ativo.
- Corrigido o processo de restauração, que agora valida os dados e prepara um snapshot anterior antes de aplicar alterações.
- Corrigidos detalhes de apresentação e dimensionamento das tabelas dos relatórios.

## [0.10] - 2026-11-07

### Adicionado

- Implementado o launcher com consulta automática de atualizações públicas no GitHub Releases.
- Adicionada a possibilidade de utilizar URLs personalizadas e desativar a busca por atualizações.
- Publicados o manifesto e os pacotes de versão no GitHub para distribuição e atualização online.

## [0.09] - 2026-11-07

### Adicionado

- Implementada a distribuição e atualização online por meio de releases públicas do GitHub.

### Alterado

- Configurados o launcher e o instalador para utilizar o repositório público como origem padrão das atualizações, preservando as opções de personalização e desativação.

## [0.08] - 2026-11-07

### Adicionado

- Adicionadas migrações versionadas para atualização do esquema do banco de dados.
- Adicionado backup automático antes das alterações no esquema do banco.

### Alterado

- Padronizados os cálculos e a persistência de valores monetários em centavos para vendas, parcelas, recebimentos, produtos, pedidos e condicionais.
- Ajustado o pagamento parcial do saldo final para gerar automaticamente uma parcela com o valor restante.

### Corrigido

- Corrigidos problemas de exibição e entrada de valores nas vendas.
- Corrigida a consistência dos valores monetários entre as telas e o banco de dados, preservando a compatibilidade com a interface existente.

## [0.07]

### Adicionado

- Primeira versão distribuída por instalador, com releases versionadas, atualização local e rollback automático.
