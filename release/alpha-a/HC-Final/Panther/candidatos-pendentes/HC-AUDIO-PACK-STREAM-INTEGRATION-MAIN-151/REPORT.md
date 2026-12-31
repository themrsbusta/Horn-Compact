# Resultado OS151

Em AVD Android API 28 x86 com tradução ARMv7, controle e HC montaram o PCK de quatro streams WAV/Ogg autorais, com SHA-256 conferido no arquivo montado. Cada perfil executou duas cargas por stream. As oito linhas por perfil verificaram duração, posição, seek, voltas, stop e liberação por weakref. O recurso ausente foi detectado. results/android/ preserva os relatórios brutos e as análises.

O controle registrou 24 voltas e o HC 21 segundo o detector de transições. As contagens dependem da cadência de amostragem e não representam contagem exata de voltas do mixer. Os testes verificam estado e posição do motor, sem captura acústica. Não houve aparelho físico. O erro esperado ao procurar o recurso ausente pode aparecer no log.

Os APKs têm assinatura temporária de teste, e os avisos do Godot estão em licenses/.
