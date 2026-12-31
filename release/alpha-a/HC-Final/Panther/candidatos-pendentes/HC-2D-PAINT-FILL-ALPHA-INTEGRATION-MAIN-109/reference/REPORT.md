# OS109 — Relatório CPU

A fixture e as imagens foram geradas com aritmética inteira determinística. Foram verificados os quatro passos de paint e as oito composições de visualização. Os buffers binários, as caixas e os hashes constam em fixture.json e verification.json.

Os testes verificam conectividade, acúmulo, arredondamento half-up, composição straight, transparência, escala nearest, dimensões e sementes inválidas. O negativo ignora o label no BFS e alcança regiões vizinhas. A verificação confirma o vazamento e registra sua caixa e o hash do paint incorreto.

A referência é exclusivamente CPU. Não executei Godot, GPU ou AVD. Nenhum outro projeto foi modificado.
