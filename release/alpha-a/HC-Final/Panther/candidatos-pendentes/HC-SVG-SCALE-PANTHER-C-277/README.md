# OS277 — preparação SVG para rasterização

## Interface

Importe scale_svg de scale.py e chame scale_svg(data: bytes, factor) -> bytes. O fator deve ser positivo e finito. O resultado altera width e height do elemento raiz e mantém o conteúdo. Quando não há viewBox, uma escala diferente de 1 adiciona o sistema de coordenadas correspondente ao viewport original. O fator 1 retorna os bytes originais.

A função aceita dimensões explícitas numéricas ou em px e viewBox válido. Rejeita porcentagens, CSS de viewport, animação declarativa, DTD e entradas fora dos limites documentados no código. Destina-se aos SVGs estáticos autorais verificados. Não é um sanitizador de SVG arbitrário.

## Entrega

scales contém badge, floor e color nas escalas 0,5, 1 e 2. assets.json registra caminho e SHA-256 do original, hashes dos derivados, dimensões, viewBox, bytes de arquivo e payload lógico RGBA8. A escala native é uma cópia byte a byte do original para uso no importador. Nenhum original foi alterado.

Para verificar os arquivos locais sem rede, execute python -B test_scale.py -v. Para reconstruir e comparar com os insumos selados por SSH, execute python -B prepare.py --check. Sem --check, prepare.py cria arquivos exclusivamente e recusa sobrescrever existentes.

## Medição pelo integrador

Importe cada SVG em configuração idêntica no Godot 3.6. Registre versão e hash do motor, escala, dimensões reais importadas, tempos, memória do processo e pixels RGBA com orientação e fundo conhecidos. Compare a imagem e a cobertura alfa por regiões, incluindo um controle alterado. Registre separadamente o tamanho do SVG e o payload lógico 4 × largura × altura. O último valor não mede residência efetiva, overhead ou memória de GPU.

Não executei rasterização, Godot, GPU, ADB ou AVD. Os testes verificam estrutura, conteúdo, hashes e dimensões. A equivalência de pixels, o tempo e a memória de rasterização continuam NÃO VERIFICADOS. Não há inferência de consumo energético Android.

## Proveniência

Os três SVGs vieram do bundle OS256 autorizado no Argos, conferido por SHA-256 e pelo manifesto interno. A lousa OS276/277 foi lida por SSH e seu SHA-256 foi conferido. Os ativos mantêm os termos e a autoria do pacote original. Não foi criada licença de redistribuição adicional.
