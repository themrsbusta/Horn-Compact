# Horn Compact — OS144

Sonda de ciclo de vida de áudio para Godot 3.6, executada em control e HC v17.

- app/ contém a sonda e sinais autorais.
- results/verified-apks/ contém os APKs efetivamente instalados.
- results/android/ contém casos JSON, recibos, eventos e logs.
- results/preliminary-apks/ e preliminary-build-logs/ documentam a tentativa anterior com transporte por logcat. Seus APKs não são os utilizados na validação final.
- build_android.py e tools/collect_android.py reproduzem o build e a coleta. O coletor exige um AVD isolado com identidade verificada e porta 5039. Consulte --help.
- python -B -m unittest -v test_offline executa os testes locais.
- python -B analyze_integration.py --control <control> --lean <lean> --output <diretorio-novo> analisa as capturas.

O template APK e os binários nativos são identificados por hash em build_android.py. Os avisos do Godot estão em licenses/. A assinatura é de teste e a chave não integra a entrega.
