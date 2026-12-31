# Revisão visual OS327

Leia [REPORT.md](REPORT.md) e [results/comparison.png](results/comparison.png).

Requer Python, Pillow, PySide6 e o projeto irmão HC-MAHJONG-LOWRES-B327. Execute na raiz.

```text
python -B -m unittest -v test_visual
python -B visual.py --verify --archives
```

A segunda operação lê os dois arquivos de origem no Argos por SSH. Sem --archives, a verificação usa a identidade local já registrada. O modo --create exige um diretório results inexistente e origens disponíveis.
