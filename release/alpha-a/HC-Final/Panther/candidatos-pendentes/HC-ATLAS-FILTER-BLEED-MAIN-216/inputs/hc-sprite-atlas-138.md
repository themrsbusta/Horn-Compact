# HC-SPRITE-ATLAS-138 — Regiões e modulação de Sprite

A sonda cria um atlas sintético de 8 × 4 pixels com uma máscara de alfa conhecida. Compara `Sprite.get_rect()` e `Sprite.is_pixel_opaque()` com um oráculo independente para a região selecionada, dois quadros e espelhamento horizontal. Verifica também os valores de `modulate` e `self_modulate` e pontos fora do retângulo. Um controle negativo usa deliberadamente a origem errada no oráculo e deve detectar divergência.

O Godot 3.6 oficial para Windows, GLES2, passou nas 10 verificações. O ensaio inicial falhou porque o oráculo aplicava `%` a números de ponto flutuante. A segunda execução converteu as coordenadas para inteiros e passou sem erros de script. O resultado e log iniciais foram preservados em `hc-sprite-atlas-138-desktop.*`, e os finais em `hc-sprite-atlas-138-retry.*`.

Para repetir em um diretório novo, execute

```powershell
python -B tools/test-hc-sprite-atlas-138.py --work .cleanup/HC-SPRITE-ATLAS-138-REPRO/work --output docs/hc-sprite-atlas-138-repro.json
```

O executor registra a área temporária no manifesto da tarefa e preserva os relatórios existentes. A verificação de modulação cobre valores das propriedades. A sonda não compara pixels renderizados, não mede desempenho e não valida filtragem, sangramento entre regiões, propagação de cor ou Android no runtime HC reduzido.
