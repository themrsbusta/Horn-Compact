# OS247 — auditoria raster PNG/JPEG

Os resultados estão em visual-results/metrics.json, comparison.png e scale.png.
Os APKs OS196 e OS220 e o JPEG original foram lidos do ZIP OS239 por SSH.
Apenas pequenos payloads base64 passaram à memória local. Os hashes foram
verificados antes da decodificação com Pillow 9.5.0. Nenhum APK foi salvo.

## Resultados

Os recursos importados PNG e JPEG são idênticos entre perfis, inclusive após
decodificação e escala 2x no Pillow. Todos os pixels observados têm alfa 255.
A comparação do JPEG original decodificado pelo Pillow com o PNG do STEX
registrou 60 de 256 pixels diferentes, erro máximo 36 e erro médio por canal
RGBA de 1,4892578125. Isso não determina a causa da diferença entre decodificadores.

O PNG original da OS231 não foi encontrado na busca local por SHA-256.
A comparação original/importado desse PNG permanece indeterminada.
O filtro de bordas usa limiar 32 em qualquer canal RGBA entre vizinhos.
As escalas nearest e bilinear são diagnósticos do Pillow, sem execução Godot.

## Reprodução

Com Python, Pillow JPEG/zlib, OpenSSH e acesso autorizado ao Argos

~~~powershell
python -B remote_audit.py
~~~

O comando recusa sobrescrever resultados. Para atualizar apenas as três saídas
geradas em visual-results, use --replace. A busca por PNG original percorre
arquivos e entradas PNG/BIN de ZIP/APK locais em G:/Horn-Compact.

## Procedência e licença

O ZIP OS239 é HC-GC-MEDIA-PROBE-APK-239-37e5a063494676b7-8435d3ad.zip.
O SHA-256 completo e os hashes dos payloads constam em metrics.json e evidence.json.
A fixture é identificada por inputs.json da OS239. Os avisos originais permanecem
no LICENSE.txt da fixture e em assets/hc-licenses e assets/licenses do pacote.
Não redistribuo os arquivos originais. A execução Android permanece não verificada.
