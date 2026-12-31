# Importação Godot de Mahjong · G03

Leia [REPORT.md](REPORT.md) e [a folha](results/run02/comparison.png). Os arquivos em results/run02/stex são os contêineres importados reais. Os PNGs são decodificações para inspeção.

Verificação sem abrir Godot

    python -B -m unittest -v test_import
    python -B analyze.py --verify
    python -B verify_sources.py

O último comando lê as fontes fixadas no Argos via SSH. Para reproduzir a importação em uma cópia de trabalho sem results/run02, use o Godot 3.6 já instalado na pasta irmã Toolchain-Godot-3.6 e execute

    python -B run.py --stage work-02.tempd
    python -B analyze.py --write

O script cria um staging isolado, com configurações de usuário e temporários locais. A remoção deve seguir cleanup.yaml pelo CleanUp Express via MCP. O editor inicializa contexto GLES2 mesmo com renderização desativada. Os resultados iniciais na raiz de results documentam uma tentativa inválida. probe.gd é o diagnóstico da tentativa interrompida e não é um ponto de entrada.

## Terceira via

A importação sem compressão e sem correção de borda usa o mesmo rasterizador Godot. Para reproduzir depois de run.py, em uma cópia sem os resultados nativos

    python -B run_native.py
    python -B analyze_native.py --write

Para conferir os dados já preservados

    python -B analyze_native.py --verify
    python -B -m unittest -v test_native

O parâmetro --resume é reservado para recuperar o staging próprio após uma tentativa interrompida. Antes de usá-lo, confira a propriedade e a ausência de processos ativos.
