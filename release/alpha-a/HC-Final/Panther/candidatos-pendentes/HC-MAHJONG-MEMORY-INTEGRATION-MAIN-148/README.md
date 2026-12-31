# Horn Compact â€” OS148

ReutilizaÃ§Ã£o dos APKs stock e v17 da OS100, com identidades nativas e carga iguais verificadas pelo analisador.

- inputs/ contÃ©m os APKs originais, metadados e recibos.
- tools/collect_timeline.py executa somente no AVD isolado com identidade de processos verificada.
- results/android/ preserva logs, quadros, snapshots PSS e tempos monotÃ´nicos.
- results/analysis-final.json contÃ©m a anÃ¡lise dos trÃªs pares e da linha de base.
- python -B analyze.py --capture results/android --inputs inputs --output <arquivo-novo> reproduz a anÃ¡lise.
- python -B -m unittest -v test_offline executa os testes locais.

O AVD usa o ambiente identificado em results/android/device.json e guest-meminfo.txt. NÃ£o hÃ¡ mediÃ§Ã£o de aparelho fÃ­sico.
