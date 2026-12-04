# Publicação do PLUMA

Ferramentas de quem publica releases. Esta pasta não acompanha o download de instalação: o
instalador (`.pyz`) e o ZIP de código-fonte não a incluem. O que o instalador executa está em
[`../instalador`](../instalador/README.md).

Procedimento completo: [publicar uma release](../docs/publicar_release.md).

| Arquivo | Função |
|---|---|
| `criar_instalador.py` | Gera o instalador autocontido `MainERP-Instalador-<versão>.pyz`, com os arquivos de `instalador/` e o código da release. Usa `criar_release.py` de `instalador/`. |
| `instalador_bootstrap.py` | Torna-se o `__main__.py` do `.pyz`: extrai o pacote em uma pasta temporária e executa `instalador/instalar.py`. |
| `assinar_release.py` | Assina os pacotes de release com Ed25519 (chave no secret `MAINERP_ED25519_PRIVATE_KEY` do environment `release`). |
| `verificar_release.py` | Compara a tag candidata com a release `latest` pela API do GitHub; é executado pelo workflow antes de empacotar e publicar. |
| `conferir_pacote.py` | Confere o conteúdo do ZIP, do instalador e do `version.json` gerados em `dist/`: arquivos obrigatórios e proibidos, sintaxe, importações, ícones e fontes, versão e o mesmo código nos dois pacotes. É executado em cada pull request e pelo workflow de release antes de assinar. |
| `conferir_release.py` | Confere a release `latest` publicada: maior versão estável, tag na `main`, artefatos, SHA-256, conteúdo dos pacotes e assinaturas Ed25519. É executado pelo workflow "Conferir release" todo dia e em publicações feitas por fora. |
| `gerar_chave_assinatura.py` | Gera o par de chaves Ed25519 de assinatura de releases (uso único). |
| `publicar_atualizacao.bat` | Gera o ZIP da versão configurada e o coloca em `sistema\atualizacoes\` do usuário atual. |
