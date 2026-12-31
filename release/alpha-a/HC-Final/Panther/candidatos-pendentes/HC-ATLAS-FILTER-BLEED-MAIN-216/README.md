# Filtragem de atlas no GLES2

O teste compara regiões de atlas com a mesma textura isolada no Godot 3.6 desktop, usando RGBA8 e tolerância de 3 por canal. São três padrões, cinco escalas, quatro fases e quatro configurações de atlas. A fixture OS138 e o gerador OS102 foram verificados por hash. Não localizei o gerador OS01 nos projetos locais examinados.

Houve divergência de borda em 57 de 60 casos lineares sem extrusão. A extrusão coincidiu com a referência em 60 de 60 casos. A opção region_filter_clip produziu os mesmos pixels do linear nesta configuração. Nearest apresentou diferenças em alguns casos fracionários, cuja causa exata permanece aberta. O interior não divergiu nos casos lineares. O teste não cobre Android, mipmaps nem mudanças de espaço de cor.

O arquivo results/captures.zip preserva os readbacks. Os índices e as métricas estão em results. Duas execuções produziram 360 readbacks idênticos. A medição independente de C confirmou 720 regiões.

Para verificar as evidências existentes, execute python -B analyze.py --verify e python -B crosscheck.py. Para repetir a execução, prepare um novo diretório .tempd com run.py --stage CAMINHO --prepare, crie o link render.gd pelo Colonel usando link_stage.ps1 e execute run.py --stage CAMINHO --repeat. O link aponta para render.gd deste projeto. Use compare_repeat.py para conferir a repetição. Para gerar um novo conjunto de resultados, execute analyze.py --stage CAMINHO em uma cópia de trabalho sem results.

O editor tentou salvar configurações durante a primeira preparação e registrou uma falha de salvamento seguro. A execução posterior dispensou o editor, pois o projeto usa recursos internos e script. O diagnóstico está em initial-editor-diagnostic.txt. Os dois estágios foram removidos pelo CleanUp Express via MCP.
