# Banco de dados, backups e restauração

Funcionamento técnico do banco SQLite, dos backups e da restauração do PLUMA. Para o guia
prático de cópia externa e teste de restauração em ambiente isolado, veja
[backup_recuperacao.md](backup_recuperacao.md). Para criar migrações, veja
[desenvolvimento.md](desenvolvimento.md).

## Esquema e migrações

O esquema é versionado por `PRAGMA user_version`. A migração 4 remove as colunas
monetárias `REAL` e seus gatilhos, preservando os valores em centavos existentes.
Versões anteriores não são compatíveis com o banco migrado. A migração 5
adiciona as tabelas de devoluções e vales-troca sem alterar os dados existentes;
backups de esquemas anteriores continuam válidos e recebem essas tabelas ao
serem migrados. A migração 6 adiciona à tabela `empresa` as partes do endereço
(`logradouro`, `numero`, `complemento`, `bairro`, `cidade`, `uf` e `cep`);
`empresa.endereco` é mantido e passa a guardar o endereço montado a partir das
partes, que é o que os PDFs usam. A migração 7 não altera a estrutura: corrige
vendas antigas no crediário em que entrada + recebido + parcelas em aberto difere
do total. Diferenças de até 5 centavos vão para a última parcela em aberto; numa
venda sem parcelas em aberto, o recebido acima do total é retirado do valor
recebido acima do original de cada parcela. Vendas canceladas, com devolução,
com parcelas em estado legado ou fora dessas regras não são alteradas. Cada
ajuste é registrado no log do aplicativo. A migração 8 adiciona as tabelas
`cores` e `tamanhos`, as listas do cadastro de produtos, preenchidas com as cores
e os tamanhos já usados nos produtos; os produtos continuam guardando o texto e
não são alterados. A migração 10 adiciona as colunas `grupo`, `subgrupo` e
`colecao` aos produtos, em branco, e as listas `grupos`, `subgrupos` e `colecoes`.
A migração 11 cria a tabela `movimentacoes_estoque`, vazia; o estoque não muda.
A migração 12 adiciona aos produtos, em branco, as colunas
`preco_promocional_centavos`, `promocao_inicio` e `promocao_fim`. A migração 13 cria
as tabelas `inventarios` e `inventario_itens`, vazias; o estoque não muda.
A migração 14 adiciona a coluna `recebido_por` a `duplicatas_pagas`, em branco nos
pagamentos existentes.

Antes de migrar um banco existente com tabelas, é criado um backup em
`dados\backups\pre_migracao_*.db`.

Objetos `date` e `datetime` são gravados como texto ISO 8601 por adaptadores
explícitos. O SQLite continua retornando texto nas consultas; dados existentes
não precisam de conversão.

## Backup automático

- **Quando:** o sistema verifica os backups automáticos ao abrir e a cada hora enquanto estiver
  aberto. Se não houver um arquivo recente, ou se o último tiver ao menos 24 horas, tenta criar
  um snapshot SQLite.
- **Verificação:** um arquivo recente é verificado em segundo plano; se estiver inválido ou
  inacessível, inclusive por esquema ou referências inconsistentes, o sistema avisa e tenta
  criar outro. A cópia nova também é validada; a retenção só ocorre após validação bem-sucedida.
- **Relógio:** arquivos com data mais de um minuto no futuro provocam um alerta para conferir o
  relógio: não contam como recentes e suspendem a retenção, mas não impedem novos backups. Sem
  uma fonte de tempo confiável, não é possível detectar todas as alterações incorretas do
  relógio.
- **Retenção:** após uma criação bem-sucedida, normalmente aplica retenção de 30 dias aos
  backups automáticos.
- **Gravação:** a publicação exige suporte a hard links no volume de backups e não sobrescreve
  arquivos anteriores. Falhas são exibidas e a tentativa é repetida.
- **Aplicativo fechado:** se o aplicativo ficar fechado por mais de um dia, a tentativa ocorre
  na próxima inicialização; não há execução enquanto estiver fechado.
- **Barra de status:** mostra a idade do backup elegível mais recente e o resultado da sessão;
  alertas persistentes podem ser consultados ao passar o mouse sobre o indicador.

A verificação SQLite não garante a validade de todas as regras de negócio nem substitui testes
de restauração.

## Backup manual

Um backup manual pode ser iniciado em **Configurações > Criar Backup**.

- **Ao fechar:** o sistema solicita um backup manual se não houver data registrada ou se ela
  tiver pelo menos um dia; o backup automático não substitui essa exigência.
- **Destino:** o diálogo usa a última pasta salva ou, se não houver uma, a Área de Trabalho.
  Se a pasta estiver indisponível, o sistema avisa sem trocar o destino nem registrar um
  novo backup. Reconecte a unidade, escolha outra pasta ou volte ao sistema para tentar
  mais tarde. A próxima tentativa de encerrar o PLUMA continua exigindo um backup válido.
- **Dispensa de backup recente:** antes de dispensar um backup recente, o sistema verifica se o
  ZIP está acessível e íntegro e confere o hash quando disponível; se a verificação falhar,
  avisa e solicita um novo backup. Isso não substitui um teste de restauração.

O ZIP manual contém um snapshot SQLite verificado, inclusive dados confirmados em WAL, um
`README.txt` e, se presente no diretório de trabalho, `config.ini`. Não é uma cópia completa de
`dados\`: a restauração aplica o banco, não configurações ou relatórios.

Os backups automáticos ficam no mesmo computador que o banco; mantenha cópias manuais externas,
com acesso protegido, e teste periodicamente sua recuperação em uma instalação isolada. Os
backups não são criptografados pelo aplicativo.

## Restauração

Uma restauração é preparada enquanto o sistema está aberto e aplicada na próxima inicialização,
antes de abrir o banco; um snapshot anterior é mantido em `dados\backups`.

- **Trava:** durante a aplicação, uma trava SQLite exclusiva impede gravações de outros
  processos até a validação; feche os demais programas que usam o banco antes de restaurar. Se a
  trava não puder ser adquirida, o sistema bloqueia a abertura e preserva a restauração
  pendente.
- **Pendência:** a publicação da pendência exige suporte a hard links no volume de dados; se não
  houver suporte, a preparação falha sem substituir uma pendência.
- **Launcher:** o launcher precisa ser atualizado pelo instalador para usar esse fluxo. Em
  esquema 4, a aplicação exige o launcher compatível também para aplicar a restauração.
- **Falha:** se ocorrer falha na restauração, o sistema não abre e o estado do banco pode ter
  sido alterado; não se presume que houve reversão. Preserve o banco, o backup anterior e os
  arquivos pendentes e procure suporte antes de tentar novamente.

## Validação de um backup

A validação verifica integridade, tabelas, nomes de colunas, valores inteiros em centavos e
referências estrangeiras declaradas, após migrar uma cópia temporária. Backups automáticos
recentes e novos passam por essas verificações; se a cópia nova falhar, a retenção não é
aplicada. Backups com referências órfãs ou valores inválidos em centavos são recusados;
preserve o original para diagnóstico.

A validação não garante a correção de todos os dados, tipos, restrições ou regras de negócio,
nem detecta relacionamentos não declarados no esquema.
