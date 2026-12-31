# Revisão de integração OS264 e OS265

## OS264

O JPEG original coincide com o insumo OS256. Os STEX dos APKs OS196 e
OS220 são idênticos entre si. Pillow difere do importado em 60/256 pixels,
com erro máximo 36 por canal. FFmpeg difere em 256/256, com máximo 40.
Os dois decodificadores diferem entre si em 255/256 pixels. O controle
PNG coincide integralmente. A divergência depende do decodificador.

O JPEG usa amostragem 4:2:0. Conversão de cor, reconstrução de crominância
e arredondamento são hipóteses. A causa no importador Godot não foi
comprovada. Para atribuí-la, seria necessário executar o importador exato
e capturar o intermediário com a configuração correspondente.

## OS265

O comparador valida hashes, ordem, cobertura alfa, RGBA e tempos dos pares.
Reexecutei os testes sintéticos de 32 quadros OS252 e 12 quadros OS256.
Os negativos previstos foram rejeitados. Os selos dos dois projetos
foram verificados independentemente. Os comandos e resultados estão em
verify.py e verification.json.

O comparador recebe recibos declarados. Os hashes verificam integridade
dos arquivos, mas não autenticam o dispositivo, o binário executado ou o
relógio. A correspondência de cena e perfil precisa ser validada na
integração. Capturas Android pareadas continuam **NÃO VERIFICADAS**.
RAM, CPU, GPU e fluidez sob carga permanecem sem medição neste trabalho.

## Revisão local

A Jewel apontou a necessidade de identidade, cobertura de conteúdo e
tolerâncias explícitas. O comparador já compara RGBA e alfa, valida ordem,
hashes e tolerâncias. A autenticidade da origem continua dependente de
evidência externa. Um bit isolado pode ficar abaixo da tolerância padrão
de 3, portanto o negativo usa uma diferença superior ao limiar.
A parada graciosa do worker foi confirmada.

## Reprodução

Execute python -B verify.py com os projetos selados presentes na mesma
pasta pai. A rotina atualiza apenas verification.json deste projeto.
Os testes são sintéticos e não iniciam Godot ou Android.
