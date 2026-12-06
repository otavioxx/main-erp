# Roadmap do PLUMA

Roadmap do produto, organizado pela sequência de execução. O histórico de mudanças publicadas
está no [CHANGELOG](CHANGELOG.md); os guias estão no
[índice da documentação](docs/README.md).

## Regras de trabalho

- Uma fase por vez. Cada fase deve deixar o sistema funcionando e terminar com `verificar.bat` verde.
- Testes sempre com dados e instalações isolados, nunca com dados de produção.
- Cada item pendente deve ter um critério de pronto de uma linha. Notas longas ficam no CHANGELOG ou em `docs/`.

## Concluído (resumo)

- **Fases 0 a 3:** higiene do código, logging central, testes, banco em camada própria, centavos inteiros, pacote `mainerp/` e listagens com configuração comum.
- **Fase 4:** versionamento semântico, releases assinadas (Ed25519, SHA256), atualização online, GitHub Actions, tela Sobre e runtimes isolados por release.
- **Fase 4.1:** backup automático e manual verificados, restauração redesenhada e testada, travas do sistema operacional.
- **Fase 4.3:** tokens de tema claro e escuro, raio zero e estilos locais consolidados no tema central.

---

## Fase A: Proteção dos dados (prioridade máxima)

**Objetivo:** a perda do disco do PC não pode significar perda do sistema.

- [x] Verificar a cópia depois de gravar (tamanho e hash) e avisar na interface se falhar.
- [x] Evitar sobrescrever arquivos existentes ao testar a escrita no destino do backup manual.
- [x] Validar esquema e consistência dos backups automáticos recentes e dos novos antes da retenção.
- [x] Tratar destino ausente (pendrive desconectado, pasta indisponível): avisar sem travar o sistema e tentar de novo na próxima oportunidade.
- [x] Validar uma restauração a partir da cópia externa em instalação isolada, conferindo registros e totais.
- [x] Documentar a rotina de cópia externa e teste periódico de restauração em `docs/backup_recuperacao.md`.

**Pronto quando:** cópias externas forem verificadas e uma restauração completa puder ser realizada em instalação isolada.

## Fase B: Base técnica e estabilidade

**Objetivo:** corrigir pendências técnicas que podem comprometer a manutenção, a integridade e a evolução do sistema.

### Verificação e CI

- [x] Corrigir e incluir no CI o teste de interface Windows que falha nas escalas 1.25 e 1.5.
- [x] Executar Ruff e pytest em pull requests e exigir esses checks para integrar à `main`.
- [x] Declarar Pillow em `requirements.txt` e validar instalação limpa.
- [x] Corrigir o teste `test_release_updates` para não depender da codificação do PowerShell no Windows.

### Distribuição e compatibilidade

- [x] Recusar publicação de versão igual ou inferior à última release antes de marcar como `latest`.
  - [x] Validar a versão no workflow atual antes do empacotamento e novamente antes da publicação.
  - [x] Definir proteção para tags que apontem para workflows anteriores e para publicações externas.
- [x] Restringir `--destino` alternativo a instalações sem atalhos com `MAINERP_DATA` explícito.
- [x] Definir procedimento seguro para a trava legada `.update.lock`, sem apagar trava em uso.
- [x] Adotar centavos como fonte única e remover as colunas `REAL` pela migração 4, validada em cópia do banco.
  - [x] Validar pelo instalador o launcher compatível e o bloqueio da migração 4 com launcher antigo.
  - [x] Atualizar o launcher das instalações em uso antes de distribuir a migração 4.
- [x] Registrar adaptadores explícitos de `date` e `datetime` no SQLite, preservando o formato ISO existente.

### Regras de negócio e validações

- [x] Unificar o cálculo do total do pedido (subtotal - desconto + frete) entre modelo, utilitários e tela.
- [x] Restringir recebimento e cancelamento a pedidos pendentes, impedindo recebimento duplicado.
- [x] Registrar nos pedidos apenas valor de compra e quantidade; recebimento altera só o estoque e o produto exibe o histórico de entradas.
- [x] Validar no modelo quantidades e valores dos itens do pedido, além das validações da tela.
- [x] Adicionar testes para transições de status, recebimento duplicado e validação dos itens.
- [x] Definir como itens em condicionais ativas afetam o estoque disponível e aplicar a regra na venda, devolução e conversão.
- [x] Validar no modelo das condicionais quantidades, preços, descontos e transições de status.
- [x] Unificar o prazo padrão de devolução e validar as datas informadas na condicional.
- [x] Adicionar testes para estoque, validações, estados e prazos de condicionais.
- [x] Definir a regra para desconto total e venda com valor zero: mínimo de R$ 0,01 em todas as formas de pagamento.
- [x] Centralizar as validações da venda no fluxo comum e revalidar o estoque ao finalizar.
- [x] Unificar as regras de cancelamento e exclusão, impedindo devolução duplicada de estoque e exclusão com parcelas pagas.
- [x] Adicionar testes para validações, valor zero, estoque e transições de cancelamento/exclusão.
- [x] Definir a regra para pagamentos parciais e excedentes no crediário, incluindo valores acima do saldo devedor.
- [x] Validar no modelo valor, data e forma de pagamento dos recebimentos.
- [x] Redistribuir diferenças entre parcelas em centavos, sem perda por arredondamento.
- [x] Manter os vencimentos das parcelas a cada 30 dias (decisão de 30/11/2026).
- [x] Adicionar testes para pagamentos parciais/excedentes, validações, arredondamento e vencimentos.
- [x] Definir regras para devolução parcial, valor líquido após descontos, destino do item e opções de ressarcimento, respeitando os direitos do consumidor.
- [x] Definir como devoluções de vendas a prazo reduzem parcelas em aberto antes de gerar crédito sobre valores já pagos.
- [x] Definir regras do vale-troca: titularidade, uso parcial, saldo remanescente, validade e estorno em cancelamentos.
- [x] Avaliar a persistência do desconto rateado por item: dispensada em 2026-12-05, porque o rateio é calculado na devolução e a venda com devolução não pode ser alterada.
- [x] Definir uma regra única para preço de venda zero, alinhando cadastro de produtos e validação da venda: em 2026-12-05, o usuário decidiu pelo markup mínimo opcional em Configurações (preço de venda mínimo = custo + markup mínimo) e pelo campo Markup no cadastro. Com o mínimo ativo, produto com custo não pode ter venda zero; venda e condicional continuam recusando item com preço zero.
- [x] Rejeitar estoque negativo no modelo de produto, inclusive em atualizações diretas: em 2026-12-05, virou a opção "Permitir estoque negativo" em Configurações (desmarcada por padrão), que vale para o cadastro, as vendas e as condicionais.
- [x] Impedir a inativação de produto quando não for possível verificar pedidos e condicionais vinculados: em 2026-12-05, a falha na consulta vira um motivo de recusa.
- [x] Definir a regra de inativação de clientes com vendas ou parcelas em aberto, preservando o recebimento de valores existentes: em 2026-12-05, o usuário decidiu impedir a inativação com parcelas em aberto, condicionais em aberto ou vale-troca com saldo; clientes já inativos não mudam.
- [x] Exigir nome não vazio e validar CPF/CNPJ quando informado; normalizar o documento para impedir duplicidade por formatação: em 2026-12-05, CPF/CNPJ gravado sem pontuação, com dígitos verificadores (inclusive CNPJ alfanumérico) e sem repetidos; nome obrigatório no modelo; CPF/CNPJ, e-mail e telefone podem ser exigidos em Configurações.
- [x] Diferenciar erros de integridade no cadastro de clientes, sem reportar toda falha como CPF/CNPJ duplicado: em 2026-12-05, a repetição é conferida antes de gravar e nomeia o cliente; outros erros têm mensagem própria.
- [x] Validar email e telefone somente quando informados: em 2026-12-05, e-mail no formato nome@dominio.com e telefone com DDD (10 ou 11 dígitos, gravado só com os dígitos); opcionais, com a opção de exigi-los em Configurações.
- [x] Adicionar testes para validações de clientes, documentos duplicados com formatações diferentes e inativação: em 2026-12-05, `test_documentos.py`, `test_contatos.py`, `test_campos_obrigatorios.py` e `test_inativacao_cadastros.py`.
- [x] Definir a regra de inativação de fornecedores com pedidos pendentes, preservando o tratamento dos pedidos existentes: em 2026-12-05, o usuário decidiu impedir a inativação com produtos ativos cadastrados ou pedidos pendentes.
- [x] Exigir nome não vazio e validar CNPJ quando informado; normalizar o documento para impedir duplicidade por formatação: em 2026-12-05, como nos clientes, com o nome exigido também no modelo.
- [x] Diferenciar erros de integridade no cadastro de fornecedores, sem reportar toda falha como CNPJ duplicado: em 2026-12-05, como nos clientes.
- [x] Validar email e telefone somente quando informados: em 2026-12-05, como nos clientes.
- [x] Adicionar testes para validações de fornecedores, CNPJ duplicado com formatações diferentes e inativação: em 2026-12-05, nos mesmos arquivos dos clientes.
- [x] Exibir nas configurações avançadas somente valores reais, removendo informações fixas ou desatualizadas: em 2026-12-05, conferido que não há tela de configurações avançadas; os valores fixos sem uso saíram dos padrões de `config.py`.
- [x] Validar dados da empresa no modelo, não apenas na tela, incluindo CNPJ e contatos quando informados: em 2026-12-05, `Empresa.salvar` confere CNPJ, telefone e e-mail.
- [x] Recusar logos inválidos antes de persistir os dados da empresa: em 2026-12-05, o arquivo é conferido de novo ao salvar, e imagens grandes são reduzidas.
- [x] Remover opções de configuração sem efeito ou implementar seu comportamento correspondente: em 2026-12-05, removidas as seções de vendas, estoque, segurança, empresa e aparência (fonte e cor) que nada lia, e as funções sem uso.
- [x] Adicionar testes para validação dos dados da empresa, logo inválido e valores exibidos nas configurações: em 2026-12-05, em `test_config_view.py` e `test_documentos.py`.

### Persistência e tratamento de falhas

- [x] Criar migração SQLite aditiva para registrar devoluções e movimentações de vale-troca vinculadas às vendas e clientes.
- [x] Tornar atômicas as operações de venda, devolução, estoque, parcelas e vale-troca, além do recebimento de pedidos e conversão de condicionais; qualquer falha deve reverter todas as etapas.
- [x] Remover ou alinhar o método legado de criação de tabelas de condicionais ao esquema versionado.
- [x] Validar identificadores dinâmicos (tabelas, campos e ordenação) nos utilitários SQL; valores já devem continuar parametrizados.
- [x] Substituir ou remover o helper legado de backup que copia o arquivo SQLite diretamente, sem snapshot consistente.
- [x] Avisar quando não for possível remover um backup manual que falhou na verificação.
- [x] Proteger a atualização do texto “Registros exibidos” em `listagem_modelo.py` quando a tabela já tiver sido destruída durante o encerramento após uma falha.

**Pronto quando:** as verificações automatizadas estiverem funcionando no CI e as pendências técnicas prioritárias estiverem corrigidas, sem regressões.

## Fase I: Licenciamento e ativação offline

**Objetivo:** controlar a validade e o uso do PLUMA por máquina, sem exigir conexão com a internet ou serviços pagos.

- [ ] Criar sistema de geração de licenças assinadas com Ed25519, usando chave exclusiva para licenciamento.
- [ ] Criar identificador de máquina para vincular cada licença a um único computador.
- [ ] Desenvolver License Manager local para cadastrar empresas, definir validade e emitir licenças.
- [ ] Implementar validação da licença na inicialização do PLUMA.
- [ ] Criar tela de ativação para importar o arquivo de licença.
- [ ] Implementar avisos de vencimento e regras de bloqueio após a expiração.
- [ ] Armazenar a licença em `dados/`, preservando-a durante atualizações.
- [ ] Implementar proteção básica contra retrocesso do relógio do Windows.
- [ ] Documentar o processo de emissão, ativação, renovação e transferência de licença.
- [ ] Testar ativação, validade, expiração, troca de máquina e funcionamento offline em instalações isoladas.

**Pronto quando:** o PLUMA exigir uma licença válida vinculada à máquina, funcionar offline e preservar a licença durante atualizações.

## Fase C: Relatórios e visualizador embutido

**Decisão registrada:** manter ReportLab. HTML/CSS com Jinja2, QtWebEngine e WeasyPrint foram descartados por peso e complexidade de instalação. As prioridades são aparência e visualização dentro do sistema.

### C1. Visualizador

- [x] Inventariar os 10 relatórios: onde são abertos, tamanho de página, logos, totais e impressão. Resultado em `docs/relatorios.md`.
- [x] Prototipar `QPdfView` em diálogo independente: navegação, zoom, ajuste de largura, busca, salvar como, abrir externamente e imprimir. `QtPdf` e `QtPdfWidgets` não vêm no PyQt6: validar `PyQt6-Pdf` com a versão do PyQt6 em uso e numa instalação limpa do Windows.
- [x] Integrar nos pontos de abertura (`ExportUtils.abrir_arquivo` e `ProdutoView._abrir_arquivo`), mantendo a abertura externa como opção e como alternativa em caso de falha.

### C2. Aparência

- [x] Definir o padrão visual dos relatórios, alinhado a `docs/identidade_visual.md`: cabeçalho, tipografia, cores de tabela e rodapé, otimizados para impressão em impressora toner. Aprovado: seções emolduradas, poucos fundos, retrato sempre que possível e moeda no formato brasileiro. Descrito em `docs/relatorios.md`.
- [x] Registrar uma fonte TTF livre, com licença verificada, no ReportLab no lugar da Helvetica padrão, e incluí-la no gerador de release. Source Sans 3 (SIL OFL 1.1).
- [x] Extrair componentes compartilhados (cabeçalho, estilos, tabelas, rodapé com paginação): `mainerp/reports/padrao_pdf.py`. Os relatórios passam a usá-lo na migração da C3.

### C3. Estrutura

- [x] Separar dados de layout: cada relatório passa a ter uma função que busca e calcula (em centavos) e outra que só desenha. Tirar o SQL de dentro dos `print_*.py`.
- [x] Migrar um relatório por vez, começando por vendas, com comparação visual antes e depois. Os demais seguem em sequência. Migrados: vendas, pedidos, condicionais, recebimentos e produtos (relatórios) e todos os comprovantes (venda, pedido, condicional, devolução e recebimento).

**Pronto quando:** todos os relatórios abrem no visualizador do sistema, com o mesmo padrão visual, e a abertura externa continua disponível.

## Fase D: Identidade visual

**Objetivo:** concluir a validação visual e de usabilidade dos componentes do sistema.

- [x] Validação visual das telas nos dois temas, somente em 100% no Windows (conferidas também 125% e 150%).
- [x] Padronizar botões de confirmação/cancelamento nos diálogos e configurações.
- [x] Padronizar tabelas e nomes de colunas. Aplicar uma ordem padrão e colunas minimas para cada cadastro. Em produtos por exemplo, padronizar Código, Descrição, Cor e Tamanho como colunas minimas e manter essa ordem em tudo que as usa, demais colunas necessárias em viwes, gialogos ou impressões entrar após elas.
- [x] Remover completamente cores indicativas das tabelas (exceto cadastros inativos, por decisão do usuário).
- [x] Aplicar a classe semântica correta às ações de restauração e aos botões destrutivos.
- [x] Corrigir o carregamento do ícone nos diálogos que usam caminho relativo.
- [x] Validar contraste dos estados visíveis (foco, seleção, desativado e hover) nos dois temas.
- [x] Conferir navegação por teclado e atalhos nas listagens e diálogos principais.
- [x] Redesenhar os diálogos de venda, condicional e pedido: janelas maximizadas, código do cliente e do fornecedor, entrada rápida com EAN (também no pedido), alterar quantidade e modo Retirar na condicional.
- [x] Relatórios com identidade própria para impressão: seguem o padrão de `docs/relatorios.md` (tons de cinza, aprovado na C2), e não os tokens de cor das telas.

**Pronto quando:** telas e relatórios estiverem consistentes nos dois temas e a navegação principal estiver validada.

## Fase C4: Impressão dos relatórios

- [ ] Validar em impressoras reais e tamanhos personalizados, incluindo etiquetas. Registrar os limites que os testes automatizados não cobrem.

## Fase E: Operação, distribuição e launcher

**Objetivo:** consolidar a distribuição e a atualização do sistema depois da estabilização técnica, dos relatórios e do licenciamento.

- [x] Validar em Windows limpo ou VM: destino padrão, atalhos e avisos.
- [x] Permitir releases somente de tags sobre commits de `main` e revisar a proteção da branch e o escopo do secret de assinatura.
- [x] Fixar as GitHub Actions em SHAs imutáveis.
- [ ] Planejar a atualização do launcher fixo e a rotação da chave de assinatura.
- [ ] Documentar como conferir o instalador `.pyz` antes da primeira execução (SHA-256 de `instalador.sha256` e origem no GitHub). A verificação automática da assinatura só existe depois de instalado, pelo launcher.
- [x] Conferência automática do conteúdo do ZIP e do instalador antes de publicar.
- [ ] Ampliar a validação de tipos e regras de negócio na restauração, com bancos legados.

**Pronto quando:** instalação, atualização, recuperação e inicialização estiverem validadas em ambiente Windows limpo, sem comprometer os dados ou a licença.

## Fase H: Evolução do produto

**Objetivo:** priorizar recursos que melhorem a operação diária das pequenas empresas.

- [x] **Prioridade alta:** registrar devoluções parciais vinculadas à venda original, com retorno dos itens ao estoque.
  - [x] Vendas à vista, com ressarcimento em dinheiro, Pix ou cartão, comprovante e prazo configurável.
  - [x] Vendas no crediário, com abatimento das parcelas em aberto pelo saldo real.
  - [x] Relatório de devoluções por período e cliente, com o ressarcido por forma (incluindo vale-troca).
  - [x] Relatório de vendas com o valor devolvido de cada venda e o total líquido (problema 9 de `docs/relatorios.md`).
- [x] **Prioridade alta:** emitir e resgatar vales-troca vinculados ao cliente, com saldo auditável, uso parcial e reversão em vendas canceladas.
  - [x] Emissão do vale como forma de ressarcimento da devolução, com número no comprovante.
  - [x] Uso do vale na venda (à vista e como entrada no crediário), consumindo o mais antigo primeiro, na mesma transação da venda.
  - [x] Estorno ao vale no cancelamento; venda que usou vale não pode ser alterada nem excluída (desfeita pela devolução, sem botão de cancelar).
  - [x] Devolução de venda paga com vale: a parte paga com vale volta como vale.
  - [x] Quadro no formulário de clientes com abas de parcelas em aberto e vales em aberto.
- [x] **Prioridade alta:** conciliar devoluções de vendas a prazo com parcelas em aberto e o valor já pago antes de emitir crédito.
- [x] **Prioridade alta:** testar devolução, estoque, crediário, saldo do vale e cancelamento da venda.
- [ ] **Prioridade alta:** configurar estoque mínimo por produto e listar itens para reposição, considerando pedidos pendentes e fornecedor; criação do pedido continua manual.
- [ ] **Prioridade alta:** destacar parcelas vencidas com os dias de atraso em Recebimentos e avisar no cabeçalho das listagens o que pede ação (parcelas e condicionais vencidas), sem repetir o que já aparece nos filtros ou no rodapé. O saldo em aberto por cliente já aparece no quadro "Em aberto" do cadastro.
- [ ] **Prioridade média:** painel enxuto com vendas por período e produtos mais vendidos, estoque baixo e recebíveis vencidos.
- [ ] **Prioridade posterior:** avaliar contas a pagar e despesas, com visão simples de compromissos e fluxo de caixa.
- [ ] **Evolução futura:** auditar alterações de vendas, preços e estoque, registrando quem alterou o quê e quando.
- [ ] **Se houver uso em mais de um PC:** reavaliar a persistência compartilhada. A decisão atual é manter SQLite para uso em um único PC; PostgreSQL não está planejado enquanto esse cenário atender.

**Pronto quando:** os recursos forem implementados conforme a prioridade e validados nos fluxos reais de operação.

## Fase G: Futuro

**Objetivo:** manter ideias de evolução que não são necessárias para a operação atual.

- [ ] Frontend mais moderno: reavaliar só depois das fases anteriores. A decisão atual é seguir em Qt Widgets.

**Pronto quando:** cada item for reavaliado conforme a necessidade real do produto, antes de entrar em desenvolvimento.

## Fase F: Qualidade contínua

**Objetivo:** reduzir gradualmente a dívida técnica sem criar uma fase de refatoração extensa que atrase as entregas.

Estas tarefas são transversais: devem avançar aos poucos, junto com as demais fases.

- [ ] Revisar os 131 `except Exception` ao tocar em cada módulo, restringindo ou registrando.
- [ ] Evitar que falhas em consultas de persistência sejam retornadas como listas vazias ou ausência de registro.
- [x] Diferenciar nos rótulos os percentuais de lucro sobre venda e markup sobre custo: em 2026-12-05, o usuário decidiu remover as duas colunas da tela Produtos.
- [ ] Dividir arquivos grandes quando forem alterados (`produto_view`, `print_venda`, `styles`, `backup_dialog`, `duplicata`).

---

## Ordem sugerida

**B (restante) → I → D → C4 → E → H → G**

Já concluídas: A e C1–C3. Adiantados por decisão do usuário: as devoluções e o vale-troca da Fase H e os itens de CI da Fase E.

A Fase B termina a base técnica, começando pela atomicidade das operações, que protege os dados em todos os fluxos. A Fase I estabelece o licenciamento antes da consolidação da distribuição. D finaliza a identidade visual antes da validação de impressão C4. A Fase E consolida a operação e a distribuição já considerando o licenciamento. A Fase H prioriza recursos concretos do produto, enquanto a G permanece como planejamento futuro.

A Fase F é transversal e deve avançar continuamente, sem alterar a ordem principal.

## Observações de planejamento

- A Fase I deve usar uma chave Ed25519 exclusiva para licenciamento, independente da chave de assinatura das atualizações.
- A licença deve ficar na pasta `dados/`, fora das releases, para sobreviver às atualizações.
- O licenciamento será offline; a assinatura protege a autenticidade da licença, mas não torna impossível a alteração deliberada do código por alguém com acesso a ele.
- A decisão atual é manter o sistema desktop em Qt Widgets, com SQLite e ReportLab.
