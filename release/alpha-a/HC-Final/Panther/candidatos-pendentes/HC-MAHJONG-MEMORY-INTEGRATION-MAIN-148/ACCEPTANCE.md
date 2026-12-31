# CritÃ©rios de aceitaÃ§Ã£o OS148

Objetivo â€” medir a diferenÃ§a de memÃ³ria de processo entre controle e HC executando a mesma cena Mahjong.

- Executar oito lanÃ§amentos, incluindo trÃªs pares amostrados intercalados e uma linha de base de cada perfil. Cada execuÃ§Ã£o deve completar 900 quadros e 144 peÃ§as.
- Nos pares, registrar quatro amostras PSS nas janelas previstas, tempo de coleta, identidade do processo e progresso equivalente.
- Comparar as diferenÃ§as pareadas nas mesmas janelas. O ensaio caracteriza o consumo observado, sem meta mÃ­nima de reduÃ§Ã£o previamente definida.
- NÃ£o tratar PSS como tamanho em disco ou pico exato. Os lanÃ§amentos ocorreram em AVD, com cache de disco frio sem garantia.

As amostras e a anÃ¡lise estÃ£o em results/. NÃ£o hÃ¡ validaÃ§Ã£o em aparelho fÃ­sico.
