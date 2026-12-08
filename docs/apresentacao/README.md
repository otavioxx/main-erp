# Telas do Pluma

Todos os dados são fictícios. As imagens são da versão em desenvolvimento e podem mostrar
recursos que ainda não foram publicados.

## Vendas

![Vendas](telas/vendas.png)

## Vendas no tema escuro

![Vendas no tema escuro](telas/vendas-escuro.png)

## Nova venda

![Nova venda](telas/nova-venda.png)

## Condicionais

![Condicionais](telas/condicionais.png)

## Pedidos de compra

![Pedidos de compra](telas/pedidos.png)

## Recebimentos

![Recebimentos](telas/recebimentos.png)

## Devoluções

![Devoluções](telas/devolucoes.png)

## Clientes

![Clientes](telas/clientes.png)

## Produtos

![Produtos](telas/produtos.png)

## Cadastro de produto

![Cadastro de produto](telas/produto.png)

## Movimentações de estoque

![Movimentações de estoque](telas/produto-movimentacoes.png)

## Fornecedores

![Fornecedores](telas/fornecedores.png)

## Relatório em PDF

![Relatório em PDF](telas/relatorio-pdf.png)

## Configurações

![Configurações](telas/configuracoes.png)

## Refazer as imagens

Na raiz do projeto, com o ambiente de desenvolvimento:

```powershell
python docs/apresentacao/gerar_banco_demo.py
python docs/apresentacao/capturar_telas.py
```

O primeiro comando cria o banco em `dist/demo` (fora do Git) e não altera um banco
existente: para refazê-lo, apague essa pasta. O segundo só aceita o banco da demonstração,
para dados reais não irem parar nas imagens. Para usar o Pluma com esses dados:

```powershell
$env:MAINERP_DATA = "$PWD\dist\demo"; $env:MAINERP_SCHEMA_PROTOCOL = "1"
python main.py
```

Feche o terminal depois, para as variáveis não continuarem valendo. Os CPFs e CNPJs são
inválidos de propósito; para salvar um cadastro da demonstração, apague o documento.
