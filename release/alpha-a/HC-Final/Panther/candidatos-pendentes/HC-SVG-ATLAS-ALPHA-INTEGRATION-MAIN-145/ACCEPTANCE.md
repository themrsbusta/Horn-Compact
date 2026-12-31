# CritÃ©rios de aceitaÃ§Ã£o OS145

Objetivo funcional â€” preservar seleÃ§Ã£o de regiÃµes de atlas SVG, escala e composiÃ§Ã£o com transparÃªncia nos perfis controle e HC.

- Executar 14 casos por perfil no AVD, incluindo fundos claros/escuros, escalas e controles negativos de regiÃ£o e alfa.
- Comparar a leitura com o orÃ¡culo independente em alfa prÃ©-multiplicado. Aceitar diferenÃ§a de atÃ© 3 por canal e zero pixels divergentes acima desse limite.
- Os negativos devem produzir as regiÃµes esperadas, incluindo 560 pixels com caixa [4,4,32,24] e 280 com caixa [32,4,46,24].
- Conferir equivalÃªncia dos perfis e preservar os dados RGBA brutos. A prÃ©via PNG usa alfa direto.

A anÃ¡lise e os APKs efetivamente instalados estÃ£o em results/. NÃ£o houve validaÃ§Ã£o em aparelho fÃ­sico.
