# HC-BC1-2D-REGRESSION-01

**Bloqueada por ausência de fixture identificada nos APKs OS230.** Os dois APKs
foram localizados no arquivo privado e seus SHA-256 conferidos. A inspeção estática
dos assets não encontrou nomes ou literais BC1/DXT1/S3TC. Os seis arquivos .stex
de cada APK têm os mesmos hashes. O inventário não prova que todo recurso de
textura está livre de BC1. Falta identificar uma fixture dirigida comum e seu uso
pela cena 2D para autorizar a comparação.

Não compilei APKs e não executei AVD ou teste de regressão. A ausência da extensão
S3TC no dispositivo e o caminho de fallback permanecem não verificados. O contrato
2D de BC1 depende do esclarecimento do GC.

`bc1-inventory.json` contém os hashes e o inventário. Para repetir apenas a
inspeção estática, execute `python -B inspect_bc1_pair.py` com o acesso SSH já
configurado ao Argos. O script lê o arquivo remoto e imprime o resultado.
