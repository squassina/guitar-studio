# ADRs

Formato: Contexto / Decisão / Consequências. Status: **Proposto** até aprovação do plano.

## ADR-0001 — Uma imagem, SQLite, sem Redis nem proxy
**Contexto.** Self-hosted, um usuário, LAN, centenas de faixas.
**Decisão.** Imagem única com dois processos (`app`, `worker`). SQLite em WAL. Fila em tabela. Sem Caddy/Nginx.
**Consequências.** Backup de um arquivo, menos peças para atualizar. Multiusuário real ou TLS exigirão revisão (Postgres, proxy).

## ADR-0002 — Músicas por bind mount read-only
**Contexto.** O backend precisa dos arquivos para análise; File System Access API só existe em Chromium e as permissões expiram.
**Decisão.** A home do usuário (ou `MUSIC_ROOT`, se definido) é montada em `/host:ro`. O usuário escolhe as pastas de música pela interface, que lista apenas diretórios não ocultos; a escolha é salva em `setting.music_folders` e varrida pelo backend. Upload pelo navegador fica para P5.
**Consequências.** Sem duplicação, sem `.env` para música e funciona em qualquer navegador. As músicas precisam estar acessíveis à máquina que roda o Docker. O container tem leitura de toda a home (mesmo uid), por isso a API nunca serve arquivos fora das pastas escolhidas; quem quiser isolamento define `MUSIC_ROOT`.

## ADR-0003 — Acordes por detecção local (antecipa P99.1)
**Contexto.** Nenhuma fonte de cifras com API ou licença pública foi encontrada.
**Decisão.** No MVP, os acordes vêm de ChordPro importado ou de detecção a partir do áudio com **Chordino** (escolhido no spike P0-6, `docs/spikes/P0-6-chords.md`).
**Consequências.** Acordes já vêm com timestamps. A acurácia é limitada e a UI marca o resultado como "detectado". A sincronização de cifras externas deixa de ser necessária.

## ADR-0004 — Letras via LRCLIB, cache somente local
**Contexto.** Musixmatch é comercial. Genius não entrega letras. LRCLIB é gratuito, sem chave e com letras sincronizadas enviadas pela comunidade, sem licença das letras em si.
**Decisão.** LRCLIB atrás da interface `LyricsProvider`. As letras ficam só no volume local e o MVP não as exporta. A origem é registrada.
**Consequências.** Fica restrito a uso pessoal. Um provedor licenciado pode substituir o LRCLIB sem mudar o núcleo.

## ADR-0005 — Alinhamento: Demucs (voz) + forced alignment
**Contexto.** Quando o LRC não existe, só há o texto. Alinhar sobre a mixagem completa é pouco confiável.
**Decisão.** Isolar a voz com Demucs e alinhar com WhisperX ou stable-ts (decisão no spike P0-7). Abaixo do limiar, a letra aparece sem sincronização e marcada `needs_review`.
**Consequências.** Alto custo de CPU, mitigado por cache e prioridade. A "Camada 3" (alinhamento só estrutural) fica fora do MVP.

## ADR-0006 — Senha no primeiro acesso, sem `.env`
**Contexto.** O objetivo é a instalação mais simples possível: `docker compose up -d` e abrir o navegador. Um token em `.env` era um passo manual a mais.
**Decisão.** Na primeira visita, o usuário cria uma senha. Ela é guardada com hash scrypt na tabela `setting`, e a sessão usa um cookie httponly derivado de um segredo aleatório. O reset é feito com `python -m gs.cli reset-password` dentro do container e invalida todas as sessões.
**Consequências.** Nenhuma configuração obrigatória. Na rede local, quem abrir o app primeiro define a senha, o mesmo modelo de apps self-hosted como o Jellyfin. Não há limite de tentativas de login; o custo do scrypt torna a força bruta lenta, mas não a impede.
