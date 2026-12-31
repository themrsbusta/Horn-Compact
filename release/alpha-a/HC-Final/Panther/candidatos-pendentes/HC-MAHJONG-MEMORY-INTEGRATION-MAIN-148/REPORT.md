# Resultado OS148

TrÃªs pares amostrados intercalados e um par de base sem coleta PSS foram executados no AVD API 28 x86 com traduÃ§Ã£o ARMv7. A carga foi Mahjong com 144 peÃ§as e 900 quadros por execuÃ§Ã£o, apÃ³s aquecimento. Os hashes dos APKs e bibliotecas nativas e os recursos comuns foram conferidos. Os APKs tÃªm bibliotecas nativas diferentes e o stock inclui sua dependÃªncia C++.

A memÃ³ria total informada pelo convidado foi 1.530.900 KiB. A diferenÃ§a pareada mediana v17 menos stock foi -82.610, -82.180, -81.816 e -82.142 KiB nos alvos 0, 5, 12 e 22 segundos apÃ³s observar HC_SERVICES. Em cada alvo, a dispersÃ£o consta de results/analysis-final.json. Os picos sÃ£o mÃ¡ximos das amostras, sem garantia de pico exato.

A coleta de cada snapshot levou 78â€“140 ms. A linha de base nÃ£o tem PSS e hÃ¡ apenas uma execuÃ§Ã£o por perfil sem coleta. O tempo de partida inclui o comando ADB e a observaÃ§Ã£o do marcador. Force-stop e reinstalaÃ§Ã£o nÃ£o garantem caches de arquivos frios. Os tempos de quadro ficam prÃ³ximos de 35 ms no p95. O limite de 30 FPS consta da documentaÃ§Ã£o OS100; a sonda nÃ£o expÃµe a configuraÃ§Ã£o do limite diretamente.

Os resultados nÃ£o isolam a contribuiÃ§Ã£o de um mÃ³dulo nativo e nÃ£o medem desempenho ou memÃ³ria de aparelho fÃ­sico. O verificador antigo de assinatura Android 27 nÃ£o leu atributos do APK. A verificaÃ§Ã£o com a ferramenta oficial 35 aprovou v1, v2 e v3 nos dois APKs.
