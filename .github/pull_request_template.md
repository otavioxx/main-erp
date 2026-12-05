## O que muda

<!-- Resumo da alteração e motivo. -->

## Verificação

- [ ] `python -m ruff check .`
- [ ] `python -m pytest` (a suíte usa uma pasta de dados temporária própria)
- [ ] Testado no aplicativo, quando houver mudança de interface

## Documentação

- [ ] `docs/DEVLOG.md` atualizado
- [ ] `CHANGELOG.md` (`[Unreleased]`) atualizado, se a mudança é visível ao usuário
- [ ] `ROADMAP.md` marcado, se conclui um item

## Banco e distribuição

- [ ] Não altera o banco, o launcher, o instalador, a atualização, as assinaturas ou o licenciamento
- [ ] Se altera, a migração é aditiva e foi testada em banco isolado
