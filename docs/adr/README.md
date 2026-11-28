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
**Decisão.** No MVP, os acordes vêm de ChordPro importado ou de detecção a partir do áudio, com ferramenta escolhida no spike P0-6.
**Consequências.** Acordes já vêm com timestamps. A acurácia é limitada e a UI marca o resultado como "detectado". A sincronização de cifras externas deixa de ser necessária.

## ADR-0004 — Letras via LRCLIB, cache somente local
**Contexto.** Musixmatch é comercial. Genius não entrega letras. LRCLIB é gratuito, sem chave e com letras sincronizadas enviadas pela comunidade, sem licença das letras em si.
**Decisão.** LRCLIB atrás da interface `LyricsProvider`. As letras ficam só no volume local e o MVP não as exporta. A origem é registrada.
**Consequências.** Fica restrito a uso pessoal. Um provedor licenciado pode substituir o LRCLIB sem mudar o núcleo.

## ADR-0005 — Alinhamento: Demucs (voz) + forced alignment
**Contexto.** Quando o LRC não existe, só há o texto. Alinhar sobre a mixagem completa é pouco confiável.
**Decisão.** Isolar a voz com Demucs e alinhar com WhisperX ou stable-ts (decisão no spike P0-7). Abaixo do limiar, a letra aparece sem sincronização e marcada `needs_review`.
**Consequências.** Alto custo de CPU, mitigado por cache e prioridade. A "Camada 3" (alinhamento só estrutural) fica fora do MVP.
