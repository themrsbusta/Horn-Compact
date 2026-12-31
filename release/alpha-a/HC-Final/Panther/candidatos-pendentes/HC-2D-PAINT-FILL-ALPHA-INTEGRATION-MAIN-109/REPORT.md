# OS109 — Pintura por preenchimento e composição alfa

A fixture original de 64 × 48 contém três regiões adjacentes, contornos antialias e áreas transparentes. A referência Python independente usa BFS por quatro vizinhos e composição RGBA straight com arredondamento inteiro. O Godot 3.6 executou seu próprio preenchimento e composição.

Foram verificados quatro estados e duas escalas. Os quatro buffers de pintura coincidiram byte a byte com a referência. As oito capturas de cada backend tiveram erro máximo de 1 por canal, dentro da tolerância de 2 para quantização da composição de 8 bits. O controle negativo que ignora o label produziu 21.840 pixels divergentes acima da tolerância nas oito capturas.

No GLES3, as três atualizações parciais enviaram retângulos de 3.200, 3.840 e 3.200 bytes. O GLES2 do Godot 3.6 retornou erro de operação não implementada para texture_set_data_partial. O caminho de fallback usa atualização completa de 12.288 bytes e passou nas mesmas verificações. A evidência da tentativa consta em gles2-partial-error.log. Uma execução intermediária também revelou a necessidade de inicializar explicitamente o PoolByteArray de preenchimento. A cena final inicializa cada byte.

Os tempos cpu_us medem o preenchimento e a composição no processo. upload_call_us mede a duração da chamada de envio e pode incluir enfileiramento. static_bytes é a memória estática reportada pelo motor, incluindo outros recursos. Os valores variam por execução e não medem latência de GPU ou memória exclusiva da textura. A composição CPU recalcula a imagem inteira em cada passo.

Os testes foram executados em desktop com RX 6600. Android, hardware móvel físico e runtime reduzido da HC permanecem não verificados.

## Reprodução

Use uma cópia sem os resultados gerados e um diretório .tempd novo. O executável é conferido pelo SHA-256 antes do uso.

```powershell
python -B reference/generate.py --check
python -B reference/test_reference.py
python -B run_paint.py --stage G:/Horn-Compact/HC-2D-PAINT-FILL-ALPHA-INTEGRATION-MAIN-109-RUN.tempd --engine G:/Horn-Compact/Toolchain-Godot-3.6/Godot_v3.6-stable_win64.exe
```

O comparador render_diff.py verifica os buffers de pintura, as capturas e as caixas de atualização. O ZIP contém capturas positivas, negativas e logs. A referência foi preparada por Panther C e verificada pelos hashes de reference/SHA256SUMS.

## Referência técnica

- GLES2 do Godot 3.6: https://raw.githubusercontent.com/godotengine/godot/3.6-stable/drivers/gles2/rasterizer_storage_gles2.cpp
- GLES3 do Godot 3.6: https://raw.githubusercontent.com/godotengine/godot/3.6-stable/drivers/gles3/rasterizer_storage_gles3.cpp
