# Marca Pluma

Kit de identidade visual do Pluma: ícone, símbolo, logotipos, banners e papelaria
digital. Esta pasta não entra no pacote de instalação; o aplicativo usa só o
`icon.ico` da raiz do projeto, que é uma cópia de `icone/icon.ico`.

Todos os arquivos são criados pelo gerador. Para refazer o kit depois de mudar cores,
textos ou o desenho da pluma, rode na raiz do projeto:

```powershell
python marca/gerar_marca.py
```

Se o ícone mudar, copie de novo `marca/icone/icon.ico` para a raiz.

## Elementos

| Elemento | Descrição |
| --- | --- |
| Símbolo | A pluma, o mesmo desenho da tela de abertura (`mainerp/ui/splash_pluma.py`). |
| Nome | "Pluma", com maiúscula só no P, em Source Sans 3 Bold. |
| Lema | "Gestão simples para lojas e pequenos comércios" (o mesmo da janela Sobre). |
| Empresa | OTC Technology. |

A fonte da marca é a **Source Sans 3** (licença SIL OFL, em `mainerp/reports/fontes/`),
a mesma dos relatórios em PDF. Nos SVGs, o nome já vem convertido em contorno e não
depende de fonte instalada. Nas telas do aplicativo, a fonte continua sendo a Segoe UI.

## Cores

| Uso | Hex |
| --- | --- |
| Fundo da marca, gradiente (canto inferior esquerdo → superior direito) | `#0A121B` → `#122A44` → `#1F4E79` |
| Pluma em cores, gradiente | `#87BDF5` → `#4E93DA` → `#1565A8` |
| Azul de acento (botões, links) | `#1565A8` |
| Texto sobre fundo claro | `#1F2933` (principal), `#4B5A6A` (secundário) |
| Texto sobre fundo escuro | `#FFFFFF` (principal), `#9DB2C8` (secundário) |

As cores vêm dos tokens do aplicativo (`ABERTURA` e `CLARO` em
`mainerp/ui/theme_tokens.py`); o gerador lê os tokens, então as duas coisas não se
desencontram.

## Arquivos

### `icone/`

- `icon.ico`: ícone do Windows com 16, 20, 24, 32, 40, 48, 64, 128 e 256 px, cada
  tamanho desenhado no próprio tamanho, para ficar nítido na barra de tarefas.
- `icone.svg` e `icone-16.png` a `icone-1024.png`: o ladrilho azul-escuro com a pluma
  clara, cantos retos. Use onde se espera um ícone de aplicativo (atalhos, lojas,
  favicon).

### `simbolo/`

- `simbolo-cores`: pluma em gradiente azul, fundo transparente. Para fundos claros.
- `simbolo-branco`: pluma clara. Para fundos escuros ou fotos.
- `simbolo-mono-escuro` e `simbolo-mono-branco`: uma cor só, para impressão em uma cor,
  carimbo ou gravação.

Cada um em SVG (vetorial, para qualquer tamanho) e em PNG de 512 px.

### `logotipo/`

- `logotipo-horizontal-claro` e `logotipo-vertical-claro`: para fundos claros (nome
  escuro, pluma em cores).
- `logotipo-horizontal-escuro` e `logotipo-vertical-escuro`: para fundos escuros (nome
  branco, pluma clara).
- `logotipo-horizontal-mono-escuro` e `logotipo-horizontal-mono-branco`: uma cor só.

Em SVG e em PNG com 240 px de altura. Prefira o horizontal; o vertical é para espaços
quadrados ou estreitos.

### `banners/`

| Arquivo | Onde usar |
| --- | --- |
| `github-social-1280x640.png` | Imagem de compartilhamento do repositório (GitHub > Settings > Social preview). |
| `readme-cabecalho-1280x320.png` | Topo do README ou de páginas de apresentação. |
| `instalador-topo-640x120.png` | Topo de janelas de instalação ou de apresentação (ainda não usado pelo instalador). |
| `redes-perfil-400x400.png` | Foto de perfil das redes sociais. |
| `redes-post-1080x1080.png` | Publicação quadrada de apresentação. |
| `redes-capa-1584x396.png` | Capa de perfil (LinkedIn e semelhantes). |

### `papelaria/`

Modelos com campos entre colchetes (`[Seu nome]`, `[Cargo]`, `[telefone]`) para
preencher. O e-mail é o de suporte que já aparece no aplicativo.

| Arquivo | Uso |
| --- | --- |
| `assinatura-email-600x150.png` | Assinatura de e-mail como imagem. |
| `assinatura-email.html` | Assinatura de e-mail em HTML (texto selecionável). A imagem do logotipo precisa estar publicada para aparecer no e-mail; ajuste o `src`. |
| `documento-cabecalho-a4-2480x354.png` e `documento-rodape-a4-2480x120.png` | Cabeçalho e rodapé de documentos e propostas em A4 (300 dpi). |
| `cartao-frente-1050x600.png` e `cartao-verso-1050x600.png` | Cartão de visita digital (proporção 3,5 × 2 pol., 300 dpi). |

Para trocar os campos de vez, edite as funções de `gerar_papelaria` em
`gerar_marca.py` e rode o gerador; ou edite os PNGs em qualquer editor de imagem.

## Regras de uso

- **Área de proteção:** deixe em volta do logotipo um espaço livre de pelo menos a
  altura da letra "u" do nome.
- **Tamanho mínimo:** logotipo horizontal com 24 px de altura na tela ou 8 mm impresso;
  abaixo disso, use só o símbolo ou o ícone.
- **Fundo:** versão "claro" em fundo claro e "escuro" em fundo escuro; sobre foto, use
  o símbolo branco ou a versão mono.
- **Não:** distorcer as proporções, mudar as cores fora desta tabela, girar a pluma,
  aplicar sombra ou contorno, trocar a fonte do nome ou escrever "PLUMA" em caixa alta
  no logotipo.
