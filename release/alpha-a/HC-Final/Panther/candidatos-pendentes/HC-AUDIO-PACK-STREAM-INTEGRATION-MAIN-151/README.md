# Horn Compact — OS151

Sonda Godot para carregar WAV/Ogg brutos de um PCK adicional e observar reprodução, seek, loop e descarte. A aplicação não altera o PCK original.

- app/ contém a sonda e o PCK autoral.
- source/ preserva a proveniência da preparação por Panther C.
- results/android/ contém relatórios, logs e recibos do controle e HC.
- results/verified-apks/ contém os APKs efetivamente instalados.
- python -B analysis_core.py --report <report.json> --output <arquivo-novo> reanalisa um relatório.
- python -B -m unittest -v test_analysis executa testes locais sobre a entrega.

build_android.py e tools/collect_audio_pack.py reproduzem o fluxo com o AVD isolado. A chave de teste é temporária e não integra a entrega.
