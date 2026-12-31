# CritÃ©rios de aceitaÃ§Ã£o OS151

Objetivo funcional â€” preservar leitura e reproduÃ§Ã£o de streams WAV/Ogg autorais montados de um PCK em ambos os perfis.

- Executar oito casos por perfil, duas cargas de cada um dos quatro streams, com SHA-256 do PCK montado conferido.
- Aceitar diferenÃ§a de duraÃ§Ã£o atÃ© 0,005 s para WAV e 0,03 s para Ogg. Conferir posiÃ§Ã£o e seek com tolerÃ¢ncia de 0,15 s na janela de 20â€“130 ms apÃ³s seek.
- Exigir ao menos uma volta observada nos streams em loop, stop com playing falso e liberaÃ§Ã£o confirmada por weakref.
- O recurso ausente deve ser detectado. Registrar o erro esperado como controle negativo.
- A cadÃªncia de amostragem limita a contagem de voltas. Sem captura acÃºstica ou aparelho fÃ­sico.

Resultados e APKs em results/. A validaÃ§Ã£o se limita aos cenÃ¡rios executados.
