# Roadmap do PLUMA

Roadmap do produto, organizado pela sequência de execução. O histórico de mudanças publicadas
está no [CHANGELOG](CHANGELOG.md), as decisões técnicas no [DEVLOG](docs/DEVLOG.md) e os guias
no [índice da documentação](docs/README.md).

## Regras de trabalho

- Uma fase por vez. Cada fase deve deixar o sistema funcionando e terminar com `verificar.bat` verde.
- Testes sempre com dados e instalações isolados, nunca com dados de produção.
- Cada item pendente deve ter um critério de pronto de uma linha. Notas longas ficam no CHANGELOG ou em `docs/`.
- Itens concluídos saem desta lista e entram no resumo abaixo; o detalhe fica no DEVLOG.

## Ordem de execução

**I → C4 → E (restante) → H (restante) → G**, com a Fase F avançando junto, sem alterar a ordem.

A Fase I estabelece o licenciamento antes da consolidação da distribuição. A C4 valida a impressão
em equipamentos reais. A Fase E conclui a operação e a distribuição já considerando o licenciamento.
A Fase H prioriza recursos concretos do produto, enquanto a G permanece como planejamento futuro.

---

## 1. Fase I: Licenciamento e ativação offline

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

**Observações:**

- A Fase I deve usar uma chave Ed25519 exclusiva para licenciamento, independente da chave de assinatura das atualizações.
- A licença deve ficar na pasta `dados/`, fora das releases, para sobreviver às atualizações.
- O licenciamento será offline; a assinatura protege a autenticidade da licença, mas não torna impossível a alteração deliberada do código por alguém com acesso a ele.

## 2. Fase C4: Impressão dos relatórios

- [ ] Validar em impressoras reais e tamanhos personalizados, incluindo etiquetas. Registrar os limites que os testes automatizados não cobrem.

**Pronto quando:** relatórios, comprovantes e etiquetas tiverem sido impressos nos equipamentos em uso, com os limites registrados em `docs/relatorios.md`.

## 3. Fase E: Operação, distribuição e launcher (restante)

**Objetivo:** consolidar a distribuição e a atualização do sistema depois do licenciamento.

- [ ] Planejar a atualização do launcher fixo e a rotação da chave de assinatura.
- [ ] Documentar como conferir o instalador `.pyz` antes da primeira execução (SHA-256 de `instalador.sha256` e origem no GitHub). A verificação automática da assinatura só existe depois de instalado, pelo launcher.
- [ ] Ampliar a validação de tipos e regras de negócio na restauração, com bancos legados.

**Pronto quando:** instalação, atualização, recuperação e inicialização estiverem validadas em ambiente Windows limpo, sem comprometer os dados ou a licença.

## 4. Fase H: Evolução do produto (restante)

**Objetivo:** priorizar recursos que melhorem a operação diária das pequenas empresas.

Prioridade alta:

- [ ] Configurar estoque mínimo por produto e listar itens para reposição, considerando pedidos pendentes e fornecedor; criação do pedido continua manual.
- [ ] Destacar parcelas vencidas com os dias de atraso em Recebimentos e avisar no cabeçalho das listagens o que pede ação (parcelas e condicionais vencidas), sem repetir o que já aparece nos filtros ou no rodapé. O saldo em aberto por cliente já aparece no quadro "Em aberto" do cadastro.

Produtos e estoque (decidido em 2026-12-06; ordem sugerida: EAN → grupos e cadastros auxiliares → movimentações → promoção → fotos):

- [ ] EAN automático e único: produto sem EAN recebe um EAN-13 interno (`2` + código com 11 dígitos + dígito verificador); o EAN digitado só é aceito com 13 dígitos e dígito verificador válido; apagar o EAN no cadastro restaura o automático; dois produtos nunca têm o mesmo EAN; os produtos já cadastrados recebem o EAN automático na atualização.
- [ ] Grupo, subgrupo e coleção no produto, opcionais e independentes entre si, em listas como Cor e Tamanho, e disponíveis como filtro na tela Produtos e nos relatórios.
- [ ] Cadastros auxiliares em Configurações: incluir, renomear (atualizando os produtos que usam o nome) e excluir grupos, subgrupos, coleções, cores e tamanhos; item em uso por produto ativo não é excluído.
- [ ] Movimentações de estoque por produto, numa aba ao lado do "Histórico de entradas", com os tipos EP (entrada de pedido), SV (saída por venda), EV (estorno de venda cancelada ou excluída), ED (entrada por devolução), EM/SM (ajuste manual) e EC/SC (contagem), registradas a partir da atualização; o estoque deixa de ser editado livremente no cadastro e passa a ser ajustado com quantidade e motivo. A condicional não gera movimentação (só reserva).
- [ ] Preço promocional (preço 2) no produto, com data de início e fim opcionais (sem data, vale até ser removido) e podendo ficar abaixo do markup mínimo; na venda, o preço normal vem selecionado e o usuário pode escolher o promocional; condicional e relatórios mostram só o valor praticado.
- [ ] Até 5 fotos por produto, reduzidas e guardadas em `dados\fotos\`, vistas em carrossel no cadastro do produto; o backup e a restauração passam a incluir as fotos.

Prioridade média:

- [ ] Painel enxuto com vendas por período e produtos mais vendidos, estoque baixo e recebíveis vencidos.

Prioridade posterior:

- [ ] Avaliar contas a pagar e despesas, com visão simples de compromissos e fluxo de caixa.

Evolução futura:

- [ ] Auditar alterações de vendas e preços, registrando quem alterou o quê e quando (as alterações de estoque ficam nas movimentações de estoque).
- [ ] Tela de inventário: digitar o estoque contado e lançar a diferença como movimentação EC/SC.
- [ ] Impressão de etiquetas com o código de barras (EAN).
- [ ] Rever onde mais mostrar as fotos do produto (busca, venda).

Se houver uso em mais de um PC:

- [ ] Reavaliar a persistência compartilhada. A decisão atual é manter SQLite para uso em um único PC; PostgreSQL não está planejado enquanto esse cenário atender.

**Pronto quando:** os recursos forem implementados conforme a prioridade e validados nos fluxos reais de operação.

## 5. Fase G: Futuro

**Objetivo:** manter ideias de evolução que não são necessárias para a operação atual.

- [ ] Frontend mais moderno: reavaliar só depois das fases anteriores. A decisão atual é seguir em Qt Widgets.

**Pronto quando:** cada item for reavaliado conforme a necessidade real do produto, antes de entrar em desenvolvimento.

## Fase F: Qualidade contínua (transversal)

**Objetivo:** reduzir gradualmente a dívida técnica sem criar uma fase de refatoração extensa que atrase as entregas. Estas tarefas avançam aos poucos, junto com as demais fases.

- [ ] Revisar os `except Exception` ao tocar em cada módulo, restringindo ou registrando (125 em `mainerp/` em 2026-12-06).
- [ ] Evitar que falhas em consultas de persistência sejam retornadas como listas vazias ou ausência de registro.
- [ ] Dividir arquivos grandes quando forem alterados (acima de 750 linhas em 2026-12-06: `styles`, `config_view`, `produto_view`, `database`, `cliente_view`, `pedido_view`, `restore_backup_dialog`, `duplicata` e `backup_dialog`).

---

## Concluído (resumo)

- **Fases 0 a 3:** higiene do código, logging central, testes, banco em camada própria, centavos inteiros, pacote `mainerp/` e listagens com configuração comum.
- **Fase 4:** versionamento semântico, releases assinadas (Ed25519, SHA-256), atualização online, GitHub Actions, tela Sobre e runtimes isolados por release.
- **Fase 4.1:** backup automático e manual verificados, restauração redesenhada e testada, travas do sistema operacional.
- **Fase 4.3:** tokens de tema claro e escuro, raio zero e estilos locais consolidados no tema central.
- **Fase A (proteção dos dados):** cópias verificadas após gravar, destino ausente tratado sem travar o sistema, backups automáticos validados antes da retenção, restauração da cópia externa validada em instalação isolada e rotina documentada em `docs/backup_recuperacao.md`.
- **Fase B (base técnica e estabilidade):** Ruff, pytest e Interface Windows obrigatórios na `main`; proteção da release `latest` e das tags; migração 4 (centavos como fonte única) com launcher compatível; regras e validações no modelo de pedidos, condicionais, vendas, crediário, recebimentos, devoluções e vale-troca; vencimentos a cada 30 dias; markup mínimo opcional para o preço de venda; opção "Permitir estoque negativo"; validações de clientes, fornecedores e empresa (CPF/CNPJ, contatos, inativação, logo); operações atômicas; remoção de helpers e opções sem efeito. Decisões detalhadas no DEVLOG.
- **Fase C1 a C3 (relatórios):** visualizador de PDF embutido, padrão visual dos relatórios (Source Sans 3, `docs/relatorios.md`), componentes em `mainerp/reports/padrao_pdf.py` e todos os relatórios e comprovantes separados entre dados e desenho.
- **Fase D (identidade visual):** telas validadas nos dois temas (100%, 125% e 150%), botões, tabelas e colunas padronizados (Código, Descrição, Cor, Tamanho), contraste e navegação por teclado conferidos, diálogos de venda, condicional e pedido redesenhados e relatórios com identidade própria para impressão.
- **Fase E (parte):** validação em Windows limpo, releases só de tags sobre a `main`, secret de assinatura restrito ao environment `release`, GitHub Actions fixadas por SHA e conferência automática do ZIP e do instalador antes de publicar.
- **Fase H (parte):** devoluções parciais de vendas à vista e no crediário (abatimento pelo saldo real), vale-troca (emissão, uso na venda, estorno e quadro no cadastro do cliente), relatório de devoluções e vendas com o valor devolvido.
- **Fase F (parte):** colunas de lucro e markup removidas da tela Produtos, por decisão do usuário.

## Decisões de planejamento

- Manter o sistema desktop em Qt Widgets, com SQLite e ReportLab.
- Relatórios: manter ReportLab. HTML/CSS com Jinja2, QtWebEngine e WeasyPrint foram descartados por peso e complexidade de instalação.
