# Resultado OS144

AVD Android API 28 x86 com tradução ARMv7, GLES2 por SwiftShader, áudio do host desativado. Foram executados control e HC v17, com 144 players e quatro casos por perfil, WAV/Ogg ativos e negativos sem reprodução. O host verificou a identidade do processo e três ciclos reais de pausa/retomada com o mesmo PID por perfil, durante WAV ativo. Os eventos e snapshots estão nos recibos e nos casos.

Após cada retomada, o bus voltou a apresentar sinal nas janelas registradas. As pausas adicionais e o caso Ogg são controlados pela sonda. Os negativos permaneceram em aproximadamente -200 dB no medidor. Os nós foram liberados ao final. O critério de parada estrita mostrou Ogg control 4, 6, 0 nós nos primeiros três quadros e HC 3, 0. O analisador admite dois quadros de transição e não demonstra parada imediata.

A análise detalhada, as séries e os tempos de quadro estão em results/android/. O medidor do motor não mede saída acústica ou a quantidade de vozes do mixer. Não houve aparelho físico nem captura de áudio. Os tempos são observações do AVD, sem inferência sobre desempenho físico.

O primeiro transporte por logcat perdeu ou truncou linhas. A coleta final gravou os arquivos na área externa específica do aplicativo e os trouxe por ADB, conferindo os APKs instalados por SHA-256. Os artefatos preliminares estão identificados separadamente.
