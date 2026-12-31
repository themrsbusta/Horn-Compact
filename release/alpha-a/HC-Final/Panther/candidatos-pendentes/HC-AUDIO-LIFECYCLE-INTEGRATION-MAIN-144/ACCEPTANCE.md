# CritÃ©rios de aceitaÃ§Ã£o OS144

Objetivo funcional â€” preservar reproduÃ§Ã£o, pausa, retomada e liberaÃ§Ã£o de Ã¡udio no perfil HC em comparaÃ§Ã£o com o controle.

- Em cada perfil, 144 nÃ³s ativos, trÃªs ciclos reais de pausa/retomada no mesmo processo e sinal observado nas janelas 21â€“29, 50â€“59, 95â€“104 e 140â€“149.
- O controle negativo deve ficar silencioso (nÃ­vel â‰¤ âˆ’100 dB) e a contagem de nÃ³s liberados deve chegar a zero.
- O analisador admite atÃ© dois quadros de transiÃ§Ã£o apÃ³s stop. A parada imediata estrita do Ogg falhou no transitÃ³rio em ambos os perfis. NÃ£o se conclui equivalÃªncia de latÃªncia de parada.
- A evidÃªncia Ã© do AVD e do sinal do bus. NÃ£o houve captura acÃºstica nem contagem exata de vozes do mixer.

Resultados brutos e anÃ¡lise em results/android/. O teste confirma o comportamento observado neste cenÃ¡rio.
