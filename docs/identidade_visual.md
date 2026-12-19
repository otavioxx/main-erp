# Identidade Visual — PLUMA

Este documento reúne princípios, comportamento da interface, paleta, implementação e
critérios de validação da identidade visual.

## 1. Direção visual

O PLUMA adota uma identidade visual inspirada em sistemas ERP corporativos, priorizando
sobriedade, legibilidade, consistência e densidade de informação. A direção foi definida
na Fase 4.3 (tokens, raio zero e estilos centralizados); a validação visual continua,
de forma incremental, na Fase D do `ROADMAP.md`.
As referências são de padrão de uso: não copiar logotipos, ícones, textos ou outros
ativos de terceiros.

Princípios:

- **Estrutura plana:** cantos com raio zero e bordas visíveis de 1 px; sem sombras
  nem gradientes decorativos. Um componente pode não ter borda quando sua separação
  permanecer clara. Exceções: as telas de abertura (splash e janela de atualização)
  usam fundo em gradiente, e o indicador da opção única (`QRadioButton`) é redondo,
  para não ser confundido com a caixa de marcação (seção 4).
- **Hierarquia:** azul-marinho na navegação, cinzas neutros nas superfícies e um azul
  de acento para ação primária, foco e links; não usar cor apenas como decoração.
- **Significado:** sucesso, atenção, perigo e informação representam estados ou ações
  reais. Não depender apenas de cor: combinar com texto ou outro indicador reconhecível.
- **Densidade com legibilidade:** controles, linhas e espaçamentos compactos, sem cortar
  textos ou dificultar a leitura, a seleção e o uso por teclado. As dimensões finais
  dependem da validação visual na escala atualmente priorizada de 100%.
- **Ícones e texto:** ícones monocromáticos de conjunto com licença verificada; textos
  curtos e sóbrios, mantendo nomes de ações claros e avisos compreensíveis.
- **Acessibilidade:** contraste mínimo de 4,5:1 para texto normal; foco visível, estados
  distinguíveis e navegação por teclado. Avaliar também textos desabilitados, bordas,
  ícones e seleção, sem supor que uma cor isolada garante contraste em todo contexto.
- **Temas:** claro como padrão para configurações novas e escuro como opção.

### Navegação e densidade

A navegação lateral tem no topo o símbolo e a marca Pluma e agrupa os itens em
seções: **Movimento** (Vendas, Condicionais, Pedidos, Recebimentos, Devoluções,
Estoque),
**Cadastros** (Clientes, Produtos, Fornecedores) e, no rodapé, **Sistema**
(Configurações, Sobre e a versão). Os nomes usam só a inicial maiúscula, com 12 px
entre o ícone e o texto. O item ativo tem fundo `nav_active`, faixa de 3 px em
`nav_indicator` e texto branco em negrito; o foco de teclado é um contorno contínuo
de 1 px em `nav_indicator`, diferente da seleção. A largura permanece em 220 unidades Qt para
acomodar os rótulos; a altura dos itens medida no Windows a 100% foi de 32 unidades.
O preenchimento vertical de botões, campos e listas suspensas foi reduzido. A fonte
base permanece Segoe UI 12 pt e as linhas das listagens permanecem em 22 unidades:
os estilos de tabela usam tamanhos em pixels, distintos dos pontos da fonte base.
Testes também verificam as métricas para fontes base de 12 e 14 pt. O trabalho visual
atual prioriza exclusivamente 100%; os registros anteriores de outras escalas são
históricos, não critérios para a etapa atual.

### Tela-modelo de listagem

Cada listagem mantém título, painel de filtros, barra de ações e grade com cabeçalho
destacado e linhas alternadas. O título é só o nome da tela, igual ao da barra lateral,
sem texto auxiliar que repita os filtros ou a contagem do rodapé; a grade não tem
subtítulo. Em Devoluções, uma dica no cabeçalho indica onde registrar a devolução.
Estoque tem as abas Movimentações, com os totais de entradas e saídas antes do Relatório, à direita,
e Inventário, uma lista curta sem filtros. A contagem abre maximizada, como os movimentos. Filtros e ações
ficam em duas barras simples (`criar_barra`), sem moldura titulada: a de cima para
encontrar, a de baixo para agir. "Limpar filtros" só fica ativo quando algum filtro
difere do estado de abertura (`EstadoFiltros`). O campo de busca procura só pelo nome
(do registro, do cliente ou do fornecedor), sem diferenciar acentos e maiúsculas. Buscas
exatas ficam em botões com atalho antes de "Limpar filtros" (`adicionar_busca_especifica`):
Código (F3) e CPF/CNPJ ou CNPJ (F4) em Clientes e Fornecedores; Código, EAN e Referência
(F3 a F5) e listas de Cor e Tamanho em Produtos; Código e EAN (F3 e F4) em Estoque; número (F3) em Vendas, Pedidos, Condicionais e Devoluções. A busca
por número limpa nome, status e período, para incluir registros de qualquer data. Nos
cadastros, a caixa "Mostrar inativos (F11)" fica na barra de filtros. Os diálogos
Selecionar Cliente, Fornecedor e Produto são versões compactas dessas telas: mesma barra
de filtros e buscas específicas (`criar_barra_filtros`), sem "Mostrar inativos", porque
só oferecem registros ativos para vendas, condicionais e pedidos. A caixa de
marcação mostra um visto branco (`check-indicador.svg`, traço igual a
`button_semantic_text`), diferente do indicador preenchido da opção única. Pesquisar leva o foco ao campo de filtro, que continua
aplicando a busca como antes. O rodapé mostra a quantidade de registros exibidos após
os filtros, não uma soma financeira.

A barra Ações é montada por `configurar_modelo` (`mainerp/ui/listagem_modelo.py`), sempre
na mesma ordem, com ícones Lucide e texto:

1. **Ação principal** (azul, `primary`): a primeira, em geral "Novo …". Só uma por tela.
2. **Ações do fluxo** (neutras, `secondary`): Editar, Receber, Converter, Devolver etc.
3. Separador e **ação destrutiva** (`danger`, vermelho leve): Excluir, Cancelar ou Inativar.
   Reativar volta a ser neutro.
4. Espaço e **saídas** (neutras): Imprimir (documento do registro selecionado, ícone
   de impressora) e Relatório (ícone de documento). A pesquisa fica no campo de busca
   (Ctrl+F), sem botão na barra.

Os nomes são curtos (Editar, Imprimir, Relatório); a dica do botão traz o nome completo e
o atalho. Amarelo e verde não são usados na barra. As ações que dependem de um registro
ficam desabilitadas sem registro selecionado ou quando a situação dele não as permite
(por exemplo, Editar só para pedido pendente). Com a grade sem seleção (ao filtrar ou
recarregar), a primeira linha é selecionada; ao abrir a tela pela barra lateral, a
seleção sempre vai para a primeira linha. Em cadastros, Inativar e Reativar são um único
botão: Inativar (vermelho) para registro ativo e Reativar (neutro) para inativo. Os
handlers mantêm as próprias validações.

Os atalhos locais são Ctrl+F para pesquisa, Ctrl+N para inclusão, Ctrl+E para edição,
Ctrl+P para impressão do documento ou relatório principal e Delete para a ação
destrutiva, quando disponíveis. Delete só age com a grade em foco e enquanto o botão
está no modo destrutivo, para não reativar nem agir ao apagar texto nos filtros. Os
botões da barra recebem foco só pelo Tab (`TabFocus`): o clique não tira o foco da grade.
Os atalhos atuam somente na listagem ativa; F11 e os atalhos de busca específicos de
Produtos permanecem disponíveis.

Navegação por teclado: ao abrir uma listagem pela barra lateral, o foco vai para a grade
(a tela usa a grade como `focusProxy`), e os atalhos funcionam sem clicar nela. Enter e
duplo clique na grade acionam a ação padrão da tela (`acao_padrao` de
`configurar_modelo`), só com linha selecionada e o botão habilitado: Editar em Clientes,
Fornecedores, Produtos, Pedidos e Condicionais, e Receber em Recebimentos; Vendas e
Devoluções e Movimentações não têm ação padrão. Em todas as tabelas
com seleção, a roda do mouse muda a linha selecionada, uma a uma, e a lista só rola
quando a seleção passa da última linha visível: `configurar_interacao_listagem` já liga
isso, e as demais tabelas chamam `rolar_por_linha` (`mainerp/ui/tabela.py`). As setas movem a seleção e o Tab sai da grade para o
próximo controle (`setTabKeyNavigation(False)`), também nas grades de itens de venda,
condicional e pedido e nos diálogos de seleção. Nos campos de Observação (cadastros e
diálogo de observação), o Tab passa ao próximo campo em vez de inserir tabulação
(`setTabChangesFocus(True)`). Nos diálogos Selecionar Cliente, Fornecedor e Produto,
Ctrl+N e F1 abrem o cadastro, Enter seleciona e Esc fecha. A barra de status mostra empresa, a assinatura
"© OTC Technology - Pluma" e a situação do backup; a versão fica na barra lateral, abaixo
de Sobre. O nome da empresa é atualizado ao salvar as configurações.

Nos formulários de Cliente, Fornecedor, Produto, Recebimento, Venda, Pedido e
Condicional, confirmar ou salvar é primário e cancelar é secundário. Ações destrutivas
continuam identificadas como perigo. Grupos usam o tema central de bordas retas.
Capturas do conteúdo dessas sete telas e formulários foram inspecionadas nos dois
temas em Windows a 100%, com banco isolado e linhas ilustrativas. Isso não substitui
uma revisão detalhada de interações e dados representativos.

## 2. Paleta oficial de cores

### Superfícies e estrutura

| Token | Claro | Escuro | Aplicação |
|---|---|---|---|
| `background_window` | `#EEF1F5` | `#1B1F24` | Fundo da janela |
| `surface` | `#FFFFFF` | `#232930` | Grades, formulários e campos |
| `surface_alt` | `#F5F7FA` | `#2A313A` | Linhas zebradas |
| `table_header` | `#E1E7EE` | `#2F3842` | Cabeçalhos de grades |
| `border` | `#C3CCD7` | `#3A444F` | Divisores e linhas |
| `border_input` | `#8795A3` | `#6B7785` | Contorno dos campos |

### Textos

| Token | Claro | Escuro | Aplicação |
|---|---|---|---|
| `text_primary` | `#1F2933` | `#E1E6EB` | Texto principal |
| `text_secondary` | `#4B5A6A` | `#AEB8C2` | Rótulos e textos auxiliares |
| `text_muted` | `#5C6875` | `#A0AFBE` | Dicas e metadados |
| `text_disabled` | `#5C6875` | `#A0AFBE` | Texto de botão desabilitado |
| `surface_disabled` | `#F5F7FA` | `#2A313A` | Fundo de botão desabilitado |

### Navegação institucional

| Token | Claro | Escuro | Aplicação |
|---|---|---|---|
| `nav_bg` | `#0B2A4A` | `#121A23` | Barra lateral |
| `nav_hover` | `#14406E` | `#1C2A3A` | Item ativo ou sob o mouse |
| `nav_text` | `#DCE6F0` | `#C9D3DD` | Texto da navegação |
| `nav_active` | `#1A4A7A` | `#1F3A57` | Fundo do item ativo |
| `nav_indicator` | `#87BDF5` | `#87BDF5` | Faixa do item ativo, foco e símbolo |
| `nav_section` | `#9DB2C8` | `#9DB2C8` | Rótulos de seção e versão |

### Cor de acento

| Token | Claro | Escuro | Aplicação |
|---|---|---|---|
| `accent` | `#1565A8` | `#2B6CB0` | Botões primários |
| `accent_hover` | `#0F5290` | `#2F78C4` | Hover de ações primárias |
| `accent_text` | `#1565A8` | `#87BDF5` | Texto destacado e links |
| `focus` | `#1565A8` | `#87BDF5` | Borda de foco |

### Seleção e interação

| Token | Claro | Escuro | Aplicação |
|---|---|---|---|
| `selection_bg` | `#CFE3F6` | `#1F4E79` | Fundo da linha selecionada |
| `selection_text` | `#0B2A4A` | `#FFFFFF` | Texto da linha selecionada |
| `hover_bg` | `#E8F0F8` | `#2D3640` | Linha sob o mouse |

### Estados semânticos

Cada estado possui três cores: texto, fundo e borda.

| Estado | Token | Claro | Escuro |
|---|---|---|---|
| Sucesso | `success_text` | `#1E6B30` | `#6FCF86` |
| Sucesso | `success_bg` | `#E3F4E7` | `#1F3A28` |
| Sucesso | `success_border` | `#8CCB9A` | `#2F6B43` |
| Atenção | `warning_text` | `#8A5300` | `#E8B04A` |
| Atenção | `warning_bg` | `#FFF3D6` | `#3B2F17` |
| Atenção | `warning_border` | `#F0C36D` | `#7A5C1F` |
| Perigo | `danger_text` | `#A82019` | `#F28B85` |
| Perigo | `danger_bg` | `#FDE7E5` | `#3F2220` |
| Perigo | `danger_border` | `#E8A09B` | `#8A3A36` |
| Informação | `info_text` | `#0F5290` | `#6DB6F2` |
| Informação | `info_bg` | `#E3F0FA` | `#1B3248` |
| Informação | `info_border` | `#9CC6EA` | `#2F5F8F` |

### Botões de ação semântica

Os tokens de botões sólidos têm a mesma cor nos dois temas:

| Token | Cor | Aplicação |
|---|---|---|
| `button_danger_bg` | `#B3261E` | Sem uso nos botões desde que `danger` passou a ser leve (abaixo) |
| `button_semantic_text` | `#FFFFFF` | Texto e ícone dos botões `primary`, traço do visto das caixas de marcação e ponto da opção única |

Essas cores são específicas para botões sólidos e não substituem os tokens semânticos de texto, fundo e borda.

### Telas de abertura

Splash e janela de atualização usam `ABERTURA` (`CoresAbertura`), igual nos dois temas:

| Token | Cor | Aplicação |
|---|---|---|
| `fundo_inicio` | `#0A121B` | Gradiente do fundo: canto inferior esquerdo |
| `fundo_meio` | `#122A44` | Gradiente do fundo: parada a 55% |
| `fundo_fim` | `#1F4E79` | Gradiente do fundo: canto superior direito |
| `simbolo_inicio`, `simbolo_meio`, `simbolo_fim` | `#87BDF5`, `#4E93DA`, `#1565A8` | Gradiente do símbolo |
| `marca` | `#FFFFFF` | Nome "Pluma" |
| `trilho` | `#22364C` | Parte não concluída da barra |
| `barra_inicio`, `barra_fim` | `#1565A8`, `#87BDF5` | Gradiente da parte concluída da barra |
| `texto` | `#9DB2C8` | Etapa atual ou "Atualizando" |
| `percentual` | `#DCE6F0` | Percentual concluído |
| `versao` | `#8DA3BA` | Versão no rodapé da splash |

Botões neutros (padrão e `secondary`) usam fundo `info_bg`, borda `info_border` e texto `text_primary`, com `selection_bg` sob o mouse, para não parecerem desabilitados. O botão desabilitado é plano (`surface_disabled`, borda `border`, texto `text_disabled`). Botões de perigo (`danger`) não são sólidos: fundo `danger_bg`, borda `danger_border`, texto e ícone `danger_text`; `button_danger_bg` deixou de ser usado nos botões. Botões só com ícone (navegação e zoom do visualizador de PDF) usam a classe `icone`: as cores do botão neutro, quadrados com a altura dos botões com texto e o nome da ação na dica.

Não há botão verde nem amarelo: as antigas classes `success` e `warning` de botão e o token `button_success_bg` foram removidos (2026-12-05); o verde e o amarelo ficam para mensagens e estados (`success_*`, `warning_*`), como a faixa de aviso e o aviso de alterações não salvas.

## 3. Regras de utilização

1. Não utilizar cores hexadecimais diretamente nos componentes da interface.
2. Toda cor deve ser referenciada por um token de `CoresPaleta`.
3. O azul de acento não deve ser utilizado indiscriminadamente como decoração.
4. Cores semânticas devem representar estados reais do sistema.
5. `danger` só em ações que apagam, cancelam, inativam ou substituem dados: Excluir,
   Cancelar pedido, Inativar e "Restaurar este backup". Um botão que só abre uma janela
   é neutro, mesmo que a ação final seja perigosa ("Restaurar…" em Configurações), e
   ações reversíveis na hora também ("Remover" o logotipo).
6. Botões dos diálogos (padrão aprovado em 2026-12-05):
   - o confirmar usa `primary` (azul) em todos os diálogos, inclusive Finalizar Venda e
     Receber; ações destrutivas mantêm `danger`;
   - Cancelar usa `secondary` e fica à direita do confirmar, como no Windows
     ("Salvar | Cancelar"), os dois alinhados à direita do rodapé;
   - o confirmar tem o verbo da ação, não "OK": Salvar (cadastros), Selecionar
     (seleções), Confirmar (pagamento, observação), Receber, Buscar, Aplicar, Gerar
     Relatório, Registrar devolução;
   - ações do fluxo (como F10 - Aplicar Desconto) são neutras (`secondary`);
   - diálogos com `QDialogButtonBox` usam `configurar_botoes_formulario`
     (`mainerp/ui/formulario.py`), que aplica as classes e os textos; um teste
     (`tests/test_botoes_dialogos.py`) confere o padrão.
7. Estados desabilitados devem preservar legibilidade e contraste. Botões, campos e
   listas desativados usam `surface_disabled`, texto `text_disabled` e borda `border`
   (o fundo comum dos campos já é da mesma cor: a diferença está no texto e na borda).
8. A linha selecionada deve manter contraste adequado entre fundo e texto, e se
   distinguir das linhas vizinhas: além do fundo `selection_bg`, tem borda de 1 px em
   `focus` em cima e embaixo.
   Estados validados nos dois temas (2026-12-05; `test_contraste_dos_estados_que_nao_sao_texto`
   e `tests/test_estados_visuais.py`):
   - **Foco:** campos com borda `focus`; botões com anel de 2 px em `focus` (no
     primário, em `text_primary`), com o preenchimento reduzido em 1 px para não mudar
     de tamanho; caixas e opções com borda de 2 px (marcadas, em `text_primary`), com o
     miolo de 14 px. O Qt não distingue foco de teclado e de mouse; por isso os botões
     da barra de ações não pegam foco no clique.
   - **Marcação e aba ativa:** borda da caixa marcada e borda superior da aba ativa em
     `focus` (no escuro, `accent` tinha 2,71:1 sobre o fundo).
   - **Abas em ficha:** a aba ativa tem o fundo do conteúdo (`surface`), texto
     `text_primary` em semibold e se liga ao quadro sem linha entre os dois; as
     inativas ficam atrás, em `surface_alt` com texto `text_secondary` e a borda do
     quadro embaixo. A barra e as páginas são transparentes, para seguir o fundo de
     quem contém as abas (quadro do cadastro de cliente ou janela Sobre).
   - **Indicadores que não são texto** (foco, seleção, marcação): pelo menos 3:1 contra
     o que os cerca; textos, 4,5:1.
   - **Sob o mouse:** destaque sutil (`hover_bg`, cerca de 1,2:1), aceito porque não
     carrega informação.
9. O tema claro deve ser utilizado por padrão em novas instalações.
10. A preferência de tema deve ser persistida nas configurações.

## 4. Implementação e evolução

`mainerp/ui/theme_tokens.py` define cores e dimensões dos dois temas;
`CoresPaleta` adapta esses tokens aos seletores existentes em `styles.py`, e
`ConstrutorEstilos` gera o QSS. A inicialização aplica o tema à paleta Qt e ao QSS.
As cores de estados usadas pelas listagens e diálogos são obtidas do tema ativo.
O QSS é centralizado em `styles.py`: propriedades dos widgets identificam os
estilos e os estados dinâmicos são reaplicados quando mudam. As tabelas de vendas
e produtos usam o seletor de linhas compactas; a altura das seções continua
configurada pelas próprias listagens.

O Qt Fusion é usado como estilo-base dos widgets, com raio zero no QSS para os
controles da aplicação. As bordas externas e a barra de título de janelas nativas,
assim como diálogos nativos do Windows para arquivos, continuam sob controle do
sistema operacional e podem manter cantos arredondados. O Fusion reduz diferenças
entre estilos nativos, mas não garante aparência idêntica entre versões e escalas
do Windows; elas ainda exigem inspeção visual.

Os ícones de navegação e ações são SVGs locais do Lucide 0.468.0, renderizados com
tokens do tema e variantes para seleção e desativação. O conjunto usa licença ISC;
alguns ícones derivam do Feather, sob licença MIT. Os textos integrais das licenças
acompanham os SVGs em `mainerp/ui/icons/` e são incluídos nas releases e no instalador.
Mensagens de estado usam texto explícito e os avisos nativos, sem depender de emoji.

### Padrões confirmados na validação visual

A validação das telas nos dois temas, em Windows a 100% (2026-12-05), fixou:

- **Nome:** nos textos da interface, o aplicativo é "Pluma" (título da janela, Sobre,
  mensagens). `APP_NAME`, pastas, os PDFs e o launcher mantêm os nomes atuais.
- **Valores em reais:** `formatar_moeda` mostra separador de milhar (R$ 1.234,56), como
  nos PDFs. Colunas de valor nas grades ficam alinhadas à direita.
- **Listas suspensas:** a seta é um SVG próprio (`seta-lista-claro.svg` e
  `seta-lista-escuro.svg`), com o traço em `text_secondary` de cada tema, no lugar do
  relevo do Fusion. O QSS não recolore imagens: ao mudar o token, atualizar o SVG
  (um teste confere a cor).
- **Opção única:** indicador redondo (raio de 8 px, a única exceção ao raio zero no QSS),
  com ponto central em `button_semantic_text` sobre o acento quando marcado.
- **Títulos:** o título grande à esquerda só aparece em janelas grandes (listagens,
  Configurações, Restaurar backup), na cor `text_primary`. Diálogos pequenos, como os
  filtros dos relatórios, e os diálogos de movimento usam só o título da janela.
- **Diálogos de movimento** (Venda, Condicional, Pedido; `movimento_comum.py` e
  `entrada_rapida.py`), aprovados em 2026-12-05:
  - Abrem maximizados (mínimo de 700 × 500 ao restaurar), com o foco no código do
    cliente (fornecedor no pedido).
  - Linha do cliente ou fornecedor: código (Enter seleciona), lupa quadrada (F2) logo
    depois, nome em negrito e CPF/CNPJ em `muted`; código inválido, inexistente ou
    inativo mostra o aviso em `warning` no lugar do documento e mantém a seleção. Na
    condicional, "Devolução prevista" fica à direita da mesma linha.
  - Entrada rápida: "Código ou EAN" (8 dígitos ou mais é EAN), Qtde e, só no
    pedido, Custo unit.; ao lado, só a descrição do produto em `muted`, ou o aviso em
    `warning`. Na venda e na condicional, o preço é o do cadastro; com promoção no dia,
    a janela "Escolher preço" mostra o normal (selecionado) e o promocional em tabela.
  - Barra dos itens: Adicionar (F3), Alterar qtde (Enter ou duplo clique), Remover
    (Delete, `danger`) e, à direita, Observação (F4), com ✓ quando preenchida.
  - Rodapé numa linha: F10 e "Modificações não salvas" à esquerda; contagem de itens e
    peças, Subtotal, Desconto (e Frete), Total (`valor-total`), F5 e Cancelar à
    direita.
  - Condicional: alternador Incluir | Retirar (F6), botões `segmento`; no Retirar, o
    segmento ativo usa `danger_bg`/`danger_text` e a linha de entrada ganha a borda
    `danger_border`.
- **Margens:** Configurações usa a mesma margem de 12 px das listagens.
- **Coluna principal das grades:** ocupa o espaço livre com largura mínima
  (`ajustar_coluna_principal` em `tabela.py`); nas listas de produtos, Cor e Fornecedor
  encolhem até 120 px antes de a Descrição ficar abaixo de 240 px. Em 150% no Windows
  a área útil cai para 1280 × 672 lógicos: telas novas devem caber nessa área.
- **Visualizador de PDF:** o fundo em volta das páginas usa o token `border` do tema,
  cinza no claro e escuro no escuro. Os botões só com ícone (classe `icone`) são
  quadrados com a altura dos campos e botões da barra.
- **Situação do cadastro:** cliente e fornecedor são inativados ou reativados só pelo
  botão da listagem; os formulários não têm caixa de situação, e salvar mantém a
  situação gravada. A Observação ocupa o espaço livre do quadro.
- **Tabelas sem cores indicativas** (2026-12-05): status, atraso e valores aparecem
  como texto, sem cor nem negrito. O atraso entra no status: "Vencido" em Recebimentos
  (duplicata aberta com vencimento passado) e "Vencida" na coluna Status de Condicionais
  (ativa com devolução prevista passada). A única exceção são os cadastros inativos
  (clientes, fornecedores e produtos, com "Mostrar inativos"), que seguem em vermelho
  (`danger_text`; em clientes e fornecedores, com fundo `danger_bg`).
- **Colunas das tabelas** (2026-12-05), nas telas e nos PDFs:
  - Cabeçalhos com maiúscula só na primeira palavra ("Preço de venda", "Devolução
    prevista", "E-mail").
  - Identificador: "Código" nos cadastros (produtos, clientes, fornecedores) e "Nº" nos
    movimentos (vendas, condicionais, pedidos, devoluções, parcelas).
  - Situação do registro: "Situação" (não "Status"), também nos filtros.
  - Produtos: Código, Descrição, Cor e Tamanho são as primeiras colunas, nessa ordem,
    em toda tabela que lista produtos; as demais vêm depois.
  - Itens de venda, condicional, pedido e devolução: depois de Tamanho, Referência (onde
    existe), Qtde, Preço unit. (no pedido, Custo unit.) e Total; "Subtotal" fica só
    para a soma do rodapé. Valores alinhados à direita.
  - Listagens de movimentos: Nº, Data (em Recebimentos, Vencimento) e Cliente ou
    Fornecedor primeiro; o PDF de recebimentos, que não tem Nº, começa por Vencimento e
    Cliente.
  - Nomes fixos: Qtde, Preço de custo, Preço de venda, Custo unit., Preço unit., Total,
    Desconto, Recebido em, Devolução prevista.

**Marca e ícone** (2026-12-06): o kit de identidade fica em `marca/` (guia em
`marca/README.md`), criado por `marca/gerar_marca.py` a partir dos tokens `ABERTURA` e
`CLARO` e do desenho da pluma de `splash_pluma.py`. O ícone do aplicativo é a pluma clara
sobre o ladrilho azul-escuro em gradiente, de cantos retos (opção escolhida pelo usuário
entre seis propostas); o `icon.ico` da raiz é cópia de `marca/icone/icon.ico`, com 16 a
256 px. O nome nos logotipos usa Source Sans 3 Bold convertida em contorno; nas telas, a
fonte continua sendo a Segoe UI.

As telas de abertura (splash e janela de atualização) são a exceção à estrutura plana,
aprovada em 2026-12-05: fundo em gradiente diagonal, do quase preto (canto inferior
esquerdo) ao azul (canto superior direito); símbolo em gradiente azul ao lado do nome
"Pluma", centralizados juntos; barra de 2 px com trilho sólido e parte concluída em
gradiente; abaixo da barra, a etapa à esquerda e o percentual à direita. São iguais nos
dois temas e usam os tokens de `ABERTURA`. Os textos ficam na metade escura do
gradiente, onde o contraste é de pelo menos 4,5:1.

A splash de inicialização (`mainerp/ui/splash_pluma.py`, 450 × 300) mostra também a
versão no rodapé. O símbolo é o SVG da identidade Pluma, embutido no módulo. A barra
mostra somente progresso real: o percentual corresponde às etapas de inicialização já
concluídas, sem avanço simulado, e a mensagem é a da etapa em execução. Seu tamanho
lógico é preservado e a imagem é desenhada na escala da tela principal.

A janela de atualização do launcher (`instalador/launcher.pyw`, 320 × 180) tem o mesmo
desenho, com "Atualizando" no lugar da etapa. O launcher usa só a biblioteca padrão
(tkinter) e não importa o aplicativo: o gradiente é calculado pixel a pixel, o símbolo
é um PNG embutido gerado do mesmo SVG e as cores são constantes `COR_ABERTURA_*`
copiadas de `ABERTURA`. Um teste (`tests/test_launcher_progresso.py`) confere que elas
continuam iguais aos tokens.

Em **Configurações > Aparência**, selecione Claro ou Escuro e clique em **Salvar tema**;
a escolha entra em vigor na próxima abertura. Sem arquivo de configuração, o padrão é
claro; arquivos existentes sem preferência ou com preferência inválida usam escuro.
Um valor inválido gera aviso no log e não é sobrescrito automaticamente. Se o arquivo
de configuração não puder ser lido ou a gravação falhar, a alteração é recusada e
uma mensagem é exibida. A preferência antiga explícita `dark` permanece escura, mas
usa a nova paleta, não a aparência antiga.

A fonte continua com base Segoe UI 12 pt; `appearance.font_size` não é usada para
defini-la. Há tamanhos em pixels no QSS. Os testes de contraste cobrem combinações
previstas; não substituem a avaliação dos widgets, de todos os estados ou das escalas
do Windows.

### Caminho incremental

Cada etapa deve ser pequena e preservar o funcionamento anterior até ser validada:

1. **Linha de base:** registrar capturas da listagem e do diálogo de Clientes, com dados
   fictícios e estados de foco, seleção, desativação e aviso; anotar resolução e escala.
   Inventariar os estilos locais e regras funcionais dessas telas antes de alterá-las.
2. **Contraste:** medir os pares texto/fundo realmente usados nos dois temas, incluindo
   estados de interação e seleção; revisar valores que não atendam à meta antes de
   adotar a paleta. Uma amostra de pares não valida a paleta inteira.
3. **Fundação e preferência:** tokens, aplicação e persistência foram implementados;
   ampliar a validação visual, em especial nas telas e nos estados menos frequentes.
   Preservar as classes semânticas e a compatibilidade dos chamadores.
4. **Protótipo limitado:** aplicar o padrão a Clientes e seu diálogo e comparar com a
   linha de base. Preservar filtros, ordenação, seleção, atalhos, cadastro e validações.
   Depois de validado, expandir em lotes pequenos para outras telas e navegação.
5. **Consolidação:** migrar estilos locais gradualmente, inclusive backup e restauração.
   Introduzir verificações automatizadas por componentes já migrados; uma proibição
   global de cores ou raios antes da migração faria o projeto atual falhar.
6. **Ícones e relatórios:** escolher ícones e conferir licença e inclusão na release.
   O gerador inclui somente os SVGs listados em `ICONES` (`instalador/criar_release.py`);
   um ícone novo precisa entrar nessa lista. Os PDFs têm padrão próprio (seção 6).

Antes de mudar dimensões, conferir `mainerp/ui/tabela.py`: a listagem padrão fixa linhas
em 22 unidades Qt. Validar o resultado com fonte e escala reais no Windows em vez de
assumir equivalência entre pixels do QSS, pontos da fonte e pixels físicos. Avaliar
`Fusion` em protótipo, pois uma mudança global de estilo pode afetar telas não migradas.

## 5. Validação

Em cada lote, usar uma instalação ou dados de teste isolados e:

- Medir contraste de combinações efetivamente exibidas e conferir foco, estados ativos,
  desabilitados, seleção, mensagens e legibilidade sem depender apenas de cor.
- Conferir os temas em 100% no Windows, a escala priorizada, incluindo textos longos,
  redimensionamento, cortes e acesso aos controles. Capturas offscreen ajudam na
  regressão, mas não substituem a conferência visual. Em 125% e 150%, o teste de
  interface Windows do CI (`tests/test_dialogos_tela_windows.py`) confere que diálogos
  e botões ficam dentro da área útil da tela.
- Comparar as telas migradas com a linha de base e verificar navegação por teclado,
  filtros, ordenação, seleção, ações e comportamento dos diálogos.
- Executar testes Qt relevantes para os dois temas e os fluxos afetados; ao alterar
  empacotamento, conferir o conteúdo da release e uma instalação isolada.
- Impedir novos estilos fora do padrão nos componentes já migrados e ampliar a
  verificação conforme os demais forem convertidos.

## 6. Relação com os relatórios

Os relatórios PDF devem seguir a mesma identidade visual do aplicativo.

Os relatórios usam ReportLab. O padrão dos PDFs foi definido na Fase C2 do ROADMAP e está
descrito em [relatorios.md](relatorios.md#padrão-visual-fase-c2): documentos pensados para
papel e impressora a toner, com texto preto, linhas cinza e um único fundo claro nos
títulos. Eles não seguem o tema escuro nem usam o azul da interface. A fonte é a
Source Sans 3, livre e embutida no PDF, em vez da Segoe UI das telas, que não pode ser
distribuída.
