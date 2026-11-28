# TODO — Backlog de issues

Plano: [`docs/PLAN.md`](docs/PLAN.md). Cada item vira uma issue; critério de aceite entre parênteses.
Plano aprovado em 2026-11-28 (início da implementação).

## P0 Fundação
- [x] P0-1 Estrutura do repo (`backend/`, `web/`, `docs/`), ruff, mypy, eslint, tsc (comandos rodam limpos)
- [x] P0-2 Dockerfile multi-stage + `docker-compose.yml` + `.env.example` (`docker compose up -d` → `/healthz` 200)
- [x] P0-3 SQLite WAL + migrações (`gs/db.py`, `PRAGMA user_version`) + tabelas da seção 5 (migração atômica e idempotente em teste; rollback = restaurar backup)
- [x] P0-4 CI GitHub Actions: lint, types, testes, build da imagem (PR verde obrigatório)
- [x] P0-5 Corpus de teste: JamendoLyrics (79 músicas, letra alinhada por palavra) + GuitarSet (trechos `comp`, acordes) via `backend/tools/corpus.py` (fetch/remove/status; licença por faixa em `testdata/manifest.json`)
- [x] P0-6 Spike ACR → **Chordino** (majmin 0,740, ~6 s CPU por música). Relatório: `docs/spikes/P0-6-chords.md`
- [ ] P0-7 Spike alinhamento: Demucs + WhisperX vs stable-ts (relatório: erro médio de linha, tempo CPU)
- [x] P0-8 Senha criada no primeiro acesso (scrypt, em `setting`), sessão por cookie httponly; `/api/*` exige sessão exceto `/api/auth*` (sem sessão → 401). Reset: `docker compose exec app python -m gs.cli reset-password`
- [x] P0-9 Instalação sem `.env`: `docker compose up -d` → criar senha → "Usar ~/Músicas" (sugestão por XDG_MUSIC_DIR e nomes comuns)

## P1 Biblioteca e player
- [ ] P1-1 Varredura das pastas escolhidas na interface (`setting.music_folders`, sob `/host`) com hash e detecção de alterados (500 arquivos sem duplicata)
- [ ] P1-2 Tags via mutagen + duração via ffprobe; validação de tipo por conteúdo, não extensão
- [ ] P1-3 Streaming com HTTP Range, só para paths registrados (path traversal → 404)
- [ ] P1-4 Player: play/pause, seek, volume, anterior/próxima, contínuo, shuffle, atalhos
- [ ] P1-5 Velocidade com `preservesPitch` (0,5x–1,5x)
- [ ] P1-6 Playlists CRUD + ordenação + favoritos (persistem após restart)
- [ ] P1-7 Biblioteca: busca, filtro por artista/álbum, colunas de status
- [ ] P1-8 Faixas demo: subconjunto CC BY/BY-SA do JamendoLyrics baixado na 1ª inicialização (opt-out por env), marcadas `demo` na biblioteca, removíveis pela UI individualmente ou todas (arquivo apagado do volume; não volta a ser baixado)

## P2 Descoberta
- [ ] P2-1 Fila de jobs SQLite: claim atômico, prioridade, retentativa, timeout, heartbeat, recuperação
- [ ] P2-2 Identify: normalização + MusicBrainz (1 req/s) + score
- [ ] P2-3 AcoustID opcional com chave do usuário (só fingerprint enviado)
- [ ] P2-4 Interface de provedores + provedor LRCLIB (get + search, cache 30 dias)
- [ ] P2-5 Importação de ChordPro por faixa
- [ ] P2-6 Match de candidatos (versão/duração) + UI de confirmação para baixa confiança

## P3 Sincronização
- [ ] P3-1 Parser/validador LRC
- [ ] P3-2 Preparação de áudio (WAV 16 kHz, beats) com cache por hash
- [ ] P3-3 Demucs vocals + forced alignment (ferramenta escolhida no P0-7)
- [ ] P3-4 Detecção de acordes com Chordino (plugin NNLS-Chroma compilado do fonte na imagem; host `vamp`) + normalização Harte + snap a batidas; trechos de baixa confiança → `needs_review`
- [ ] P3-5 Quality gate e `needs_review` (métricas da seção 7.4)
- [ ] P3-6 Tela de estudo: linha atual, acorde atual/próximo, auto-scroll suave desligável
- [ ] P3-7 E2E: após seek/pause/resume/0,5x a linha ativa bate com `currentTime`

## P4 Estudo
- [ ] P4-1 Loop A-B (erro ≤ 50 ms)
- [ ] P4-2 Transposição + normalização de nomes de acorde (±12, todo o vocabulário)
- [ ] P4-3 Diagramas de acorde (SVG, posições comuns violão/guitarra)
- [ ] P4-4 Metrônomo Web Audio com BPM detectado
- [ ] P4-5 Esconder letra / esconder acordes

## P5 Automação
- [ ] P5-1 Reprocessamento individual e em lote sem perder timeline válida
- [ ] P5-2 Ajuste manual de offset global por faixa
- [ ] P5-3 Upload pelo navegador como alternativa ao bind mount
- [ ] P5-4 Histórico de reprodução

## P6 Estabilização
- [ ] P6-1 `gs backup` / restore documentados e testados
- [ ] P6-2 Procedimento de atualização com backup automático pré-migração
- [ ] P6-3 Versões fixadas (imagens por digest, lockfiles) + release
- [ ] P6-4 README de instalação, hardware, recursos que usam internet, limitações legais
