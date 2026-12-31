# Horn Compact — OS145

Verificação de atlas SVG importado em GLES2. A sonda em app/ usa AtlasTexture, regiões adjacentes, escala 2x e composição sobre fundos claros e escuros. O oráculo CPU independente está em model/.

- results/verified-apks/ contém os APKs instalados.
- results/android-verified/ contém RGBA brutos, prévias PNG de alfa direto, recibos, logs e verification.json.
- python -B model/oracle.py --verify verifica as referências.
- python -B -m unittest -v model/test_oracle.py executa os testes locais.
- python -B verify_atlas.py --capture <captura> --output <diretorio-novo> compara os arquivos.
- build_android.py e tools/collect_android.py documentam o build e a coleta no AVD isolado.

results/preliminary-apks/ e preliminary-build-logs/ são tentativas anteriores. results/android-analysis/ é diagnóstico inicial e contém PNGs dos bytes premultiplicados sem conversão. Use as prévias de android-verified/ para visualização. A chave de teste foi excluída da entrega. Avisos do Godot em licenses/.
