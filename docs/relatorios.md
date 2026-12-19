# Relatórios em PDF

Situação dos documentos PDF do PLUMA, levantada em 2026-12-03 para a Fase C do
`ROADMAP.md` (visualizador, aparência e estrutura). Serve de referência para as etapas
C1 a C3; atualize a tabela quando um relatório for migrado.

## Inventário

Os módulos ficam em `mainerp/reports/`. Todos usam ReportLab pelo `ModeloPdf` de
`padrao_pdf.py` (`BaseDocTemplate`).

| # | Documento | Módulo | Onde é aberto | Página | Logo | Totais |
|---|---|---|---|---|---|---|
| 1 | Comprovante de venda | `print_venda` | Vendas › Imprimir (Ctrl+P) | A4 retrato, no padrão (C3) | Proporcional | Linha de total dos itens; parcelas criadas na venda; Totais (subtotal, desconto, total, vale, entrada e financiado); Devoluções |
| 2 | Comprovante de pedido | `print_pedido` | Pedidos › Imprimir (Ctrl+P) | A4 retrato, no padrão (C3) | Proporcional | Linha de total dos itens; Observações; Totais (produtos, desconto, frete e total) |
| 3 | Comprovante de condicional | `print_condicional` | Condicionais › Imprimir (Ctrl+P) | A4 retrato, no padrão (C3) | Proporcional | Linha de total dos itens; Observações; Totais (peças, subtotal, desconto e total) |
| 4 | Comprovante de devolução | `print_devolucao` | Devoluções › Imprimir (Ctrl+P) e Vendas, logo após registrar a devolução | A4 retrato, no padrão (C3) | Proporcional | Linha de total dos itens; parcelas ajustadas; Ressarcimento (devolvido, abatido, forma, vale e ressarcido); linha de assinatura |
| 5 | Comprovante de recebimento | `print_comprovante_recebimento` | Recebimentos, só logo após receber, se o usuário confirmar | A4 retrato, no padrão (C3) | Proporcional | Valores (parcela, recebido e saldo em aberto da venda) |
| 6 | Relatório de vendas | `print_relat_venda` | Vendas › Relatório (diálogo de filtros) | A4 retrato, no padrão (C3) | Proporcional | Linha de total (desconto, total e devolvido) e seção Totais com devoluções e total líquido |
| 7 | Relatório de pedidos | `print_relat_pedido` | Pedidos › Relatório | A4 retrato, no padrão (C3) | Proporcional | Linha de total, seção Totais e Observações |
| 8 | Relatório de condicionais | `print_relat_condicional` | Condicionais › Relatório (diálogo de filtros) | A4 retrato, no padrão (C3) | Proporcional | Linha de total e seção Totais |
| 9 | Relatório de recebimentos | `print_relat_recebimento` | Recebimentos › Relatório (Ctrl+P), com os filtros da tela | A4 retrato, no padrão (C3) | Proporcional | Linha de total e seção Totais |
| 10 | Relatório de produtos | `print_produto` | Produtos › Relatório (Ctrl+P, diálogo de filtros) | A4 paisagem, no padrão (C3) | Proporcional | Linha de total e seção Totais |
| 11 | Relatório de devoluções | `print_relat_devolucao` | Devoluções › Relatório, com os filtros da tela (ou o número buscado com F3) | A4 retrato, no padrão | Proporcional | Linha de total (devolvido, abatido e ressarcido) e Totais com o ressarcido por forma; a parte em vale-troca de um ressarcimento misto entra em Vale-troca |
| 12 | Movimentações de estoque | `print_estoque` | Estoque › Movimentações › Relatório, com o que a tela mostra | A4 retrato, no padrão | Proporcional | Totais (movimentações, entradas, saídas e saldo do período) |
| 13 | Folha de contagem | `print_estoque` | Estoque › Inventário › Folha de contagem (Ctrl+P), com o inventário aberto | A4 retrato, no padrão | Proporcional | Sem totais; não mostra o estoque do sistema, para não influenciar quem conta |
| 14 | Diferenças do inventário | `print_estoque` | Estoque › Inventário › Diferenças | A4 retrato, no padrão | Proporcional | Totais (contados, não contados, sobras, faltas e produtos com diferença) |

Ctrl+P é Imprimir em Vendas, Pedidos, Condicionais e Devoluções e Relatório em Produtos e
Recebimentos; os relatórios de Vendas, Pedidos, Condicionais, Devoluções e Estoque não têm atalho.

## Padrão visual (Fase C2)

Aprovado em 2026-12-03 e implementado em `mainerp/reports/padrao_pdf.py`. Os documentos
passam a usá-lo um a um na migração da Fase C3; até lá, valem as características atuais
(seção seguinte).

- **Página:** A4 em retrato sempre que o conteúdo couber; paisagem (`paisagem=True`) só
  quando a tabela não ficar legível em retrato. Margens de 10 mm.
- **Fonte:** Source Sans 3, normal e negrito, embutida no PDF (`mainerp/reports/fontes/`,
  licença SIL OFL 1.1 em `LICENSE-SOURCE-SANS.txt`). Algarismos de largura igual, o que
  alinha valores nas colunas. Sem os arquivos, os PDFs saem em Helvetica e o log registra.
- **Cabeçalho, em todas as páginas:** duas caixas. À esquerda, o logo com a proporção
  mantida (até 24 × 14 mm), nome, CNPJ, endereço e contato da empresa; à direita, o título
  do documento e, abaixo, o número ou o período. Textos longos diminuem ou são cortados.
- **Seções:** barra de título em maiúsculas com fundo cinza-claro (`#E6E9ED`) e conteúdo
  emoldurado logo abaixo:
  - `campos`: grade de rótulo e valor (em negrito), com dois pares por linha;
  - `tabela`: grade completa; o título da seção e o cabeçalho das colunas se repetem em
    cada página; valores numéricos à direita; linha de total em negrito; "Nenhum
    registro." quando vazia;
  - `totais`: rótulo e valor em negrito, dois pares por linha, com o último maior;
  - `texto`: texto livre, como observações.
- **Cores:** texto preto, contornos `#1F2933`, linhas internas `#8795A3`. O único fundo é o
  das barras de título e do cabeçalho das colunas; sem faixas coloridas nem linhas
  zebradas, para economizar toner e manter a leitura em impressão monocromática.
- **Rodapé:** "Emitido em dd/mm/aaaa, hh:mm" à esquerda, "Página X de Y" no centro e
  "PLUMA" à direita.
- **Moeda:** formato brasileiro em todos os PDFs, com separador de milhar
  ("R$ 1.234,56"; negativos "-R$ 25,00"): `moeda` e `moeda_centavos`.

## Estrutura dos relatórios migrados (Fase C3)

Cada módulo migrado separa dados e desenho:

- uma função `buscar_dados_...` consulta pelos repositórios e modelos existentes (sem SQL
  no módulo do relatório), calcula em centavos e devolve uma `dataclass` imutável com os
  textos já prontos para exibir (datas dd/mm/aaaa, rótulos como "Crediário");
- uma função `desenhar_...` recebe esses dados e só monta o PDF com `ModeloPdf`;
- a classe `Print...` mantém a assinatura usada pela tela e devolve o caminho do arquivo ou
  `None` em caso de erro, registrado no log.

O relatório de devoluções (`print_relat_devolucao`) já nasceu nesse formato; a consulta
fica em `Devolucao.listar_para_relatorio`.

Migrados: relatórios de vendas (`print_relat_venda`), de pedidos (`print_relat_pedido`), de
condicionais (`print_relat_condicional`), de recebimentos (`print_relat_recebimento`) e de
produtos (`print_produto`, em paisagem: dez colunas com nome e fornecedor longos) e o
comprovante de venda (`print_venda`), o de pedido (`print_pedido`), o de condicional
(`print_condicional`), o de devolução (`print_devolucao`, que continua lançando `ErroERP`
em caso de falha, como as telas esperam) e o de recebimento
(`print_comprovante_recebimento`, também com `ErroERP`; o número é o do registro em
`duplicatas_pagas` e o valor recebido é o informado, mesmo quando o excedente quita outras
parcelas). O de venda mostra a venda como foi registrada: as
parcelas são refeitas pela regra de `Duplicata.criar_parcelas` a partir do valor financiado
(recebimentos parciais e devoluções mudam os valores guardados depois), com os vencimentos
guardados, e as devoluções aparecem com os valores da própria devolução.
A comparação de cada migração usa o banco fictício: o mesmo PDF antes e depois e a mesma
seleção de registros em todas as combinações de filtros.

## Características anteriores à C2 e à C3

Formato antigo, registrado para comparação; nenhum documento o usa mais.

- Fonte Helvetica (padrão do ReportLab).
- Cabeçalho: logo, nome, CNPJ e endereço da empresa, seguidos de uma faixa azul sólida
  `#366092`, cor que não pertence à paleta de `identidade_visual.md`.
- Tabelas com cabeçalho `#366092` e texto branco, linhas alternadas `#F8F8F8` e grade cinza.
- Rodapé "Emitido em" ou "Relatório gerado em", sem numeração de páginas. Em relatórios de
  várias páginas, só o cabeçalho das colunas se repete.
- Cada módulo define seus próprios estilos, cabeçalho e rodapé; não há componentes
  compartilhados. Os relatórios por período fazem as consultas SQL no próprio módulo.

## Saída e abertura

- As telas passam a pasta relativa `"relatorios"`; ela aponta para
  `dados\relatorios\` porque `preparar_ambiente` (`mainerp/core/paths.py`) torna a pasta
  de dados o diretório de trabalho.
- `limpar_pasta_relatorios` (`mainerp/app.py`) apaga os arquivos dessa pasta a cada
  inicialização: os PDFs são temporários.
- Nomes: `venda_<número>_<cliente>.pdf` e `condicional_<número>_<cliente>.pdf`;
  `pedido_<número>_<data e hora>.pdf`, `comprovante_devolucao_<número>_<data e hora>.pdf` e
  `comprovante_recebimento_<número do pagamento>_<data e hora>.pdf`; os relatórios usam a
  data e hora (`relatorio_vendas_<aaaammdd_hhmmss>.pdf`, `produtos_filtrados_<...>.pdf`).
- Abertura por `mostrar_pdf` (`mainerp/ui/dialogs/visualizador_pdf.py`), usada por todas
  as telas: mostra o PDF no visualizador do sistema; se o `QtPdf` não estiver disponível
  ou o arquivo não carregar, abre no leitor padrão do Windows (`ExportUtils.abrir_arquivo`).
  Sem arquivo gerado, avisa a falha; se nada abrir, informa onde o arquivo foi salvo.

## Visualizador (QPdfView)

`VisualizadorPdf` abre maximizado, com o título do documento (por exemplo, "Comprovante de
venda"), e bloqueia o restante do sistema até ser fechado (modal para o aplicativo). Pode
ser minimizado: como, no Windows, uma janela com dona minimizada vira uma faixa no canto da
tela, minimizar o visualizador minimiza o sistema inteiro, e restaurar o sistema traz o
visualizador de volta, maximizado e à frente. Oferece navegação entre páginas, zoom (largura da
página, página inteira e 50% a 300%), busca sem diferenciar maiúsculas com destaque dos
resultados, salvar cópia, abrir no leitor externo e impressão. Documentos em retrato
abrem com a página inteira; em paisagem (relatório de produtos), pela largura. Os botões de
zoom, Ctrl++/Ctrl+- e Ctrl + roda do mouse avançam pelos mesmos passos, a partir do zoom que
aparece na tela, e o seletor mostra a porcentagem.

Atalhos: Ctrl+F (busca), Enter e Shift+Enter (próximo e anterior resultado), Ctrl+P
(imprimir), Ctrl+S (salvar cópia), Ctrl++, Ctrl+- e Ctrl + roda (zoom), Ctrl+0 (largura da
página), Esc (fechar).

Dependência: `QtPdf` e `QtPdfWidgets` não vêm no PyQt6. Estão em `PyQt6-Pdf` (bindings,
cerca de 120 KB) e `PyQt6-Pdf-Qt6` (`Qt6Pdf.dll`, `Qt6PdfWidgets.dll` e
`Qt6PdfQuick.dll`; cerca de 2,8 MB baixados e 5 MB instalados), com licenças GPL-3.0 e
LGPL-3, as mesmas do PyQt6, sem WebEngine. `requirements.txt` fixa
`PyQt6-Pdf>=6.140,<6.141`, a versão testada; a numeração desses pacotes não acompanha a
do Qt. O PyQt6 fica em `<6.13`, a série testada com esse `PyQt6-Pdf` (6.12), para que um
runtime novo não combine um PyQt6 mais recente com os binários do QtPdf atuais. A instalação e cada atualização instalam o pacote no runtime pelo `pip`.

Particularidades do Qt 6.12:

- O Ctrl + roda do `QPdfView` só muda o fator de zoom, sem efeito em "Largura da página" e
  "Página inteira", e não avisa o seletor. O visualizador trata o Ctrl + roda
  (`_zoom_pela_roda`) e calcula o zoom efetivo dos modos de ajuste (`_zoom_atual`).
- `QPdfPageNavigator.jump` não rola até um ponto da página atual. A rolagem até o
  resultado da busca é calculada pela altura do conteúdo (`_rolar_para`).
- `QSpinBox` com o QSS do aplicativo deixa a área de texto com 1 px; o número da página
  usa `QLineEdit` com `QIntValidator`.
- O `min-width` do QSS dos botões impede botões compactos; os botões só com ícone usam a
  classe `icone`.
- A impressão pelo QtPdf é rasterizada. A renderização é limitada a 300 dpi
  (`DPI_IMPRESSAO`): a 1200 dpi, 2 páginas geravam 13 MB; a 300 dpi, 1,4 MB, com texto
  nítido. Validada pela saída em PDF do Qt; impressoras reais ficam para a Fase C4.

## Problemas encontrados

Observados nos PDFs gerados com dados fictícios em banco isolado.

1. **Moeda:** venda, pedido, condicional, produtos e relatório de vendas mostram ponto
   decimal ("R$ 3000.00"); os resumos de vendas e produtos usam formato americano
   ("R$ 4,234.56"); o relatório de vendas mistura "R$ 0,00" e "R$ 10.00" na mesma coluna.
   `formatar_moeda` (`mainerp/domain/utils/helpers.py`) não usa separador de milhar. Só a
   devolução formata corretamente ("R$ 297,59"). (Corrigido na C2 e na C3: todos os
   documentos usam `moeda_centavos` de `padrao_pdf`, no formato "R$ 1.234,56".)
2. **Logo distorcido:** largura e altura fixas e iguais; um logo retangular fica esticado.
   (Corrigido na C2 e na C3: o cabeçalho de `padrao_pdf` reduz o logo na proporção
   original, em até 24 × 14 mm.)
3. **Desconto da condicional:** o comprovante ignora `desconto_centavos`; o relatório o
   aplica. A mesma condicional aparece com totais diferentes. (Corrigido na migração, com
   aprovação: o comprovante aplica o desconto.)
4. **Nome de arquivo repetido:** duas vendas (ou condicionais) do mesmo cliente no mesmo
   dia geram o mesmo nome; a segunda sobrescreve a primeira ou falha se o PDF estiver aberto.
   (Venda e condicional corrigidas na migração, com aprovação: o nome leva o número.)
5. **Comprovante de recebimento:** não há reimpressão; só é gerado no momento do recebimento.
   (Migrado sem reimpressão. O comprovante já é montado a partir do pagamento registrado,
   mas o saldo em aberto é o do momento da emissão: uma reimpressão futura precisa decidir
   como mostrá-lo.)
6. **Falha de geração** (corrigido com o visualizador): vários módulos devolvem `None`,
   e a tela mostrava "Arquivo salvo em: None"; `mostrar_pdf` passou a explicar a falha.
7. **Textos e colunas:** a venda repete "TOTAL DA VENDA" e "TOTAL A PAGAR" e mostra
   "CONCLUIDA" sem acento; a coluna ID do relatório de recebimentos mistura ids de
   `duplicatas` e `duplicatas_pagas`; o relatório de recebimentos não tem linha de total
   (relatório de recebimentos corrigido na migração: sem a coluna ID e com linha de total;
   comprovante de venda corrigido: um só total e situação acentuada).
8. **Código sem uso:** `PrintVenda.gerar_relatorio_vendas_periodo` e o padrão
   `pasta_destino="imprecoes"` (removidos de `print_venda` na migração). `RecebimentoView.imprimir_comprovante` e a cópia
   `ProdutoView._abrir_arquivo` foram removidos com o visualizador.
9. **Devoluções:** o relatório de vendas mostra o total original da venda, sem considerar
   devoluções. (Corrigido em 2026-12-05, com aprovação: coluna "Devolvido" com o total já
   devolvido de cada venda, em qualquer data, e, nos totais, "Devoluções" e "Total
   líquido", mantendo o total bruto e o ticket médio sobre ele.)
10. **Pedidos com observação** (corrigido na migração): o relatório de pedidos falhava
    quando algum pedido do período tinha observação, porque o estilo pedia a fonte
    `Helvetica-Italic`, que não existe no ReportLab (o nome é `Helvetica-Oblique`).
11. **Recebimentos diferente da tela** (corrigido na migração, com aprovação): o relatório
    ignorava o cliente digitado no filtro, mostrava na coluna Valor o recebido das parcelas
    pagas (a tela mostra o valor original) e, nas parcelas em aberto, a forma de pagamento
    da venda ("Crediario").

Os itens 1 e 2 estão resolvidos no padrão visual (moeda brasileira aprovada em 2026-12-03;
logo proporcional) e deixam de ocorrer em cada documento quando ele for migrado na C3. Os
itens 3 e 4 mudam o comportamento visível e dependem de aprovação.
