# Relatórios em PDF

Situação dos documentos PDF do PLUMA, levantada em 2026-12-03 para a Fase C do
`ROADMAP.md` (visualizador, aparência e estrutura). Serve de referência para as etapas
C1 a C3; atualize a tabela quando um relatório for migrado.

## Inventário

Os módulos ficam em `mainerp/reports/`. Todos usam ReportLab com `SimpleDocTemplate`.

| # | Documento | Módulo | Onde é aberto | Página | Logo | Totais |
|---|---|---|---|---|---|---|
| 1 | Comprovante de venda | `print_venda` | Vendas › Imprimir (Ctrl+P) | A4 retrato | 60×60 | Subtotal, desconto, total da venda e total a pagar; parcelas do crediário |
| 2 | Comprovante de pedido | `print_pedido` | Pedidos › Imprimir (Ctrl+P) | A4 retrato | 60×60 | Subtotal, desconto (vermelho), frete (azul) e total geral |
| 3 | Comprovante de condicional | `print_condicional` | Condicionais › Imprimir (Ctrl+P) | A4 retrato | 60×60 | Total |
| 4 | Comprovante de devolução | `print_devolucao` | Devoluções › Imprimir (Ctrl+P) e Vendas, logo após registrar a devolução | A4 retrato | 60×60 | Devolvido, abatido, ressarcido e vale; linha de assinatura |
| 5 | Comprovante de recebimento | `print_comprovante_recebimento` | Recebimentos, só logo após receber, se o usuário confirmar | A4 retrato | 60×60 | Valor recebido |
| 6 | Relatório de vendas | `print_relat_venda` | Vendas › Relatório (diálogo de filtros) | A4 paisagem | 40×40 | Linha TOTAL e resumo |
| 7 | Relatório de pedidos | `print_relat_pedido` | Pedidos › Relatório | A4 paisagem | 40×40 | Linha TOTAIS e resumo em duas linhas |
| 8 | Relatório de condicionais | `print_relat_condicional` | Condicionais › Relatório (diálogo de filtros) | A4 paisagem | 35×35 | Linha TOTAL e resumo |
| 9 | Relatório de recebimentos | `print_relat_recebimento` | Recebimentos › Relatório (Ctrl+P), com os filtros da tela | A4 paisagem | 40×40 | Só o resumo (em aberto, recebido e geral) |
| 10 | Relatório de produtos | `print_produto` | Produtos › Relatório (Ctrl+P, diálogo de filtros) | A4 paisagem | 30×30 | Linha TOTAL do valor em estoque e resumo |

Ctrl+P é Imprimir em Vendas, Pedidos, Condicionais e Devoluções e Relatório em Produtos e
Recebimentos; os relatórios de Vendas, Pedidos e Condicionais não têm atalho.

## Características comuns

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
- Nomes: `VENDA_<cliente>_<dd-mm-aaaa>.pdf` e `CONDICIONAL_<cliente>_<dd-mm-aaaa>.pdf`; os
  demais usam número e/ou data e hora (`relatorio_vendas_<aaaammdd_hhmmss>.pdf`).
- Abertura por `ExportUtils.abrir_arquivo` (`os.startfile`); Produtos usa uma cópia própria,
  `ProdutoView._abrir_arquivo`. Se a abertura falhar, a tela informa onde o arquivo foi
  salvo. Impressão e "salvar como" dependem do leitor externo.

## Visualizador embutido (QPdfView)

O PyQt6 instalado (6.12) não inclui `QtPdf` nem `QtPdfWidgets`. Eles vêm em pacotes
separados: `PyQt6-Pdf` (bindings, cerca de 120 KB) e `PyQt6-Pdf-Qt6` (`Qt6Pdf.dll`,
`Qt6PdfWidgets.dll` e `Qt6PdfQuick.dll`; cerca de 2,8 MB baixados e 5 MB instalados).
Licenças: GPL-3.0 e LGPL-3, as mesmas do PyQt6. O WebEngine não é necessário. Em
2026-12-03 o PyPI oferecia só as versões 6.140.x desses pacotes.

### Protótipo (2026-12-03)

Diálogo independente, fora do repositório, com o tema e os ícones do aplicativo, testado
em ambientes virtuais limpos com PyQt6 6.12.0 e `PyQt6-Pdf` 6.140.1, em Python 3.15 e 3.10.

- Funcionou nos 10 PDFs: abertura, renderização, várias páginas, navegação, zoom (largura,
  página inteira e 50% a 300%), busca sem diferenciar maiúsculas com destaque dos
  resultados, temas claro e escuro (a página continua branca).
- Ajustes necessários no Qt 6.12:
  - `QPdfPageNavigator.jump` não rola até um ponto da página atual. O protótipo calcula
    a rolagem pela altura do conteúdo (`_rolar_para`).
  - `QSpinBox` com o QSS do aplicativo deixa a área de texto com 1 px. Use `QLineEdit`
    com `QIntValidator`.
  - O `min-width` do QSS dos botões impede botões compactos. Na integração, é preciso uma
    classe própria em `styles.py`.
- Impressão: `QPrintDialog` com intervalo de páginas e orientação pela primeira página.
  O QtPdf imprime imagem, não vetor: a 1200 dpi, 2 páginas geraram 13 MB; com a
  renderização limitada a 300 dpi, 1,4 MB, com texto nítido. Validado só pela saída em
  PDF do Qt; falta impressora real (Fase C4).
- Salvar cópia (`QFileDialog` + cópia do arquivo) e abrir no leitor externo
  (`os.startfile`) foram implementados, mas não exercitados pelos testes automatizados.

Pendências antes da integração:

- Uso interativo pelo usuário, incluindo os diálogos de salvar e imprimir.
- Instalação limpa do Windows: os testes usaram ambientes virtuais novos, não uma máquina
  nova.
- Incluir `PyQt6-Pdf` em `requirements.txt` afeta o instalador e a criação dos runtimes
  nas atualizações. É uma alteração de distribuição e exige aprovação. Fixar a versão
  junto com a do PyQt6.
- Ícones Lucide para anterior/próxima, zoom, salvar e abrir externamente (licença e
  `ICONES` em `criar_release.py`).
- Plano de contingência: se `QtPdf` não puder ser importado, abrir no leitor externo
  como hoje.

## Problemas encontrados

Observados nos PDFs gerados com dados fictícios em banco isolado; nenhum foi corrigido.

1. **Moeda:** venda, pedido, condicional, produtos e relatório de vendas mostram ponto
   decimal ("R$ 3000.00"); os resumos de vendas e produtos usam formato americano
   ("R$ 4,234.56"); o relatório de vendas mistura "R$ 0,00" e "R$ 10.00" na mesma coluna.
   `formatar_moeda` (`mainerp/domain/utils/helpers.py`) não usa separador de milhar. Só a
   devolução formata corretamente ("R$ 297,59").
2. **Logo distorcido:** largura e altura fixas e iguais; um logo retangular fica esticado.
3. **Desconto da condicional:** o comprovante ignora `desconto_centavos`; o relatório o
   aplica. A mesma condicional aparece com totais diferentes.
4. **Nome de arquivo repetido:** duas vendas (ou condicionais) do mesmo cliente no mesmo
   dia geram o mesmo nome; a segunda sobrescreve a primeira ou falha se o PDF estiver aberto.
5. **Comprovante de recebimento:** não há reimpressão; só é gerado no momento do recebimento.
6. **Falha de geração:** vários módulos devolvem `None`, e a tela mostra
   "Arquivo salvo em: None".
7. **Textos e colunas:** a venda repete "TOTAL DA VENDA" e "TOTAL A PAGAR" e mostra
   "CONCLUIDA" sem acento; a coluna ID do relatório de recebimentos mistura ids de
   `duplicatas` e `duplicatas_pagas`; o relatório de recebimentos não tem linha de total.
8. **Código sem uso:** `PrintVenda.gerar_relatorio_vendas_periodo`,
   `RecebimentoView.imprimir_comprovante` (montaria o comprovante sem CPF e endereço), o
   padrão `pasta_destino="imprecoes"` e a cópia `ProdutoView._abrir_arquivo`.
9. **Devoluções:** o relatório de vendas mostra o total original da venda, sem considerar
   devoluções. Decisão pendente, ligada à etapa 5 do módulo de devoluções.

Os itens 1, 3, 4 e 6 mudam o comportamento visível e dependem de aprovação.
