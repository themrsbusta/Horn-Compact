# OS331

Revisão estática do candidato de drenagem OpenSL. A base OS306 deve permanecer no diretório irmão. O patch e os relatórios de origem estão em evidence/.

    python -B -m unittest -v test_review
    python -B review.py
    python -B review.py --archive

O último comando confere o ZIP original pelo SSH autorizado ao Argos. A saída pode ser gravada com --output em um arquivo novo. Os cenários adicionais são modelos condicionais e não executam a engine. Consulte REPORT.md.
