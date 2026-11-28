# Guitar Studio — Plano técnico (etapa 1)

Status: **proposta, aguardando aprovação**. Nada implementado.
Data: 2026-11-28.

Este documento reúne PRD, arquitetura, componentes, modelo de dados, Docker Compose,
pipeline, fontes, licenciamento, identificação, sincronização, wireframes, roadmap,
critérios de aceite e riscos. Backlog em [`../TODO.md`](../TODO.md). Decisões em [`adr/`](adr/).

---

## 0. Onde este plano diverge do PROMPT.md (decisões para aprovar)

| # | PROMPT.md pede | Proposta | Motivo |
|---|---|---|---|
| D1 | Busca automática de cifras em fontes autorizadas | **Detecção de acordes a partir do áudio no MVP** (antecipa P99.1) + importação manual de ChordPro | Não foi encontrada nenhuma fonte pública de cifras com API ou licença de uso. Ultimate Guitar e Cifra Club não oferecem API pública; integrações existentes são scrapers. Sem isso, o objetivo do MVP ("cifras sincronizadas sem trabalho manual") é inatingível de forma legítima. Bônus: acordes detectados já nascem com timestamp, eliminando a "Camada 4" como problema separado. |
| D2 | Frontend, backend, proxy, Redis, Postgres | **Uma imagem**, dois processos: `app` (FastAPI servindo a SPA buildada) e `worker` (mesma imagem). SQLite. Sem Redis, sem Caddy. | App de um usuário em LAN. Fila em tabela SQLite basta para centenas de músicas. Proxy só agrega TLS, desnecessário em LAN. |
| D3 | File System Access API / upload / referências locais | **Pasta de músicas montada read-only no container** (bind mount) e varrida pelo backend. Upload pelo navegador fica como fallback (P5). | Zero duplicação, funciona em qualquer navegador, sem permissões por sessão. File System Access API só existe em Chromium e o backend precisa do arquivo para análise de qualquer forma. |
| D4 | 17 entidades | **7 tabelas** (seção 5). Artista/álbum como colunas; fontes e licença como colunas de `content`. | Single-user; agrupar por artista/álbum é `GROUP BY`. Tabelas extras não trazem regra de negócio própria. |
| D5 | 14 artefatos separados | Este arquivo + `TODO.md` + ADRs. Diagramas em Mermaid inline. | Mesmo conteúdo, um lugar para manter consistente. |
| D6 | Camada 3 (alinhamento só por BPM/silêncio/seções) | **Fora do MVP.** Se não houver LRC e o forced alignment falhar o limiar, mostrar letra sem sync com aviso "precisa revisão". | Estimar linhas só por estrutura acústica não atinge precisão útil; gera resultado incerto apresentado como certo, o que o próprio PROMPT proíbe. |
| D7 | Histórico, PracticeSession, contagem de compassos, sync por palavra | **Fora do MVP** (P5/P99). Favoritos e shuffle ficam (triviais). | Não servem ao objetivo final do MVP. |
| D8 | Separação de vozes só em P99.3 | **Demucs usado internamente no MVP** apenas para isolar a voz antes do alinhamento. Sem UI de stems. | Alinhamento forçado sobre música mixada é muito menos confiável; isolar voz é a prática padrão. |
| D9 | Fingerprint AcoustID | Opcional, **desligado por padrão**, requer chave do usuário. | AcoustID é gratuito só para uso não comercial e exige registro de aplicação. |

Se D1 for rejeitada, o MVP entrega cifras apenas por importação manual de ChordPro.

---

## 1. PRD

**Problema.** Estudar violão com músicas próprias exige achar letra, achar cifra, e
rolar a tela manualmente enquanto toca.

**Usuário.** Uma pessoa (ou família) com uma pasta de MP3/FLAC num PC/NAS na LAN.

**Objetivo do MVP.** Abrir uma playlist, apertar Play e ver letra e acordes
acompanhando o áudio, sem cadastro manual na situação normal.

**Escopo MVP.**
- Biblioteca a partir de pasta montada; varredura automática e reescaneamento.
- Identificação por tags + MusicBrainz; AcoustID opcional.
- Letra: LRCLIB (sincronizada quando houver); senão alinhamento forçado local.
- Acordes: detecção local a partir do áudio; ChordPro importado tem prioridade.
- Player: play/pause, seek, volume, anterior/próxima, contínuo, shuffle, velocidade com pitch preservado, loop A-B, atalhos.
- Tela de estudo: linha atual, acorde atual e próximo, diagrama, auto-scroll desligável, transposição, esconder letra/acordes, metrônomo.
- Playlists e favoritos. Status por música: identificação / letra / acordes / sync.
- Fila em background com prioridade, retentativa e reprocessamento individual.

**Fora do escopo MVP.** Multiusuário, autenticação além de token simples, sync por
palavra, stems na UI, modo professor, compartilhamento, upload pelo navegador,
histórico de prática.

**Métricas de sucesso.**
- ≥ 80% das faixas do conjunto de teste com letra sincronizada e erro médio de linha ≤ 0,5 s.
- ≥ 70% de acordes corretos (comparação por segmento, vocabulário maj/min) no conjunto de teste.
- Nenhuma faixa marcada "sincronizada" abaixo do limiar de confiança.

---

## 2. Recomendações objetivas

1. **Acesso às músicas locais:** home do usuário montada read-only em `/host` (ou `MUSIC_ROOT`); pastas de música escolhidas na interface; varredura por mtime+tamanho e hash para deduplicar. Browser não toca no sistema de arquivos. Limitação: a música precisa estar na máquina que roda o Docker (ou num share montado nela).
2. **Processamento de áudio:** FFmpeg (decodificação/normalização para WAV 16 kHz mono para análise; streaming do original para o player) + Python: `mutagen` (tags), Demucs (voz), WhisperX ou stable-ts (alinhamento), librosa (beats), biblioteca de ACR (escolhida em spike, seção 7.3). No navegador: `<audio>` com `playbackRate` e `preservesPitch` (pitch preservado é nativo nos navegadores atuais).
3. **Letras:** **LRCLIB** (gratuito, sem chave, retorna letra sincronizada e simples, busca por título/artista/álbum/duração). Musixmatch é a alternativa licenciada, porém comercial (plano gratuito retorna letra truncada) — interface de provedor permite plugá-lo depois. Genius não entrega letra via API (apenas metadados).
4. **Cifras:** **não há fonte pública utilizável.** Recomendação: detecção local (D1) + importação de ChordPro do usuário.
5. **Sincronização:** LRC do LRCLIB → senão Demucs (voz) + forced alignment → senão "sem sync". Acordes têm timestamps nativos da detecção, ajustados às batidas. Detalhe na seção 7.
6. **Redis e workers:** worker sim (processo separado, mesma imagem). Redis não: fila em SQLite com `UPDATE ... RETURNING` para claim atômico.
7. **Banco:** SQLite (WAL). Um usuário, um nó, backup = copiar um arquivo. Postgres só se houver multiusuário real (P99.6).
8. **Hardware mínimo (estimativa, a medir no spike P0):** 4 núcleos x86-64, 8 GB RAM, 15 GB de disco para imagem + modelos, além do cache de análise. Só CPU: processamento de minutos por música (Demucs + Whisper dominam). GPU NVIDIA opcional via perfil de compose acelera várias vezes.
9. **Precisa de internet:** MusicBrainz, LRCLIB, AcoustID (opcional) e o download dos modelos no primeiro build. Reprodução, alinhamento e detecção de acordes rodam offline.
10. **Limitações legais e técnicas:** seção 9 e seção 11.

---

## 3. Arquitetura

```mermaid
flowchart LR
  B[Navegador<br/>React SPA] -- HTTP/JSON + áudio Range --> A
  subgraph Docker host
    A[app: FastAPI<br/>API + SPA estática + stream de áudio]
    W[worker: mesma imagem<br/>pipeline de processamento]
    DB[(SQLite<br/>/data/db.sqlite)]
    C[/data/cache<br/>WAV, stems, resultados/]
    M[/host read-only/]
    A --- DB
    W --- DB
    W --- C
    A --- M
    W --- M
  end
  W -- metadados --> MB[MusicBrainz]
  W -- opcional --> AC[AcoustID]
  W -- letras --> LR[LRCLIB]
```

**Componentes (módulos Python, não serviços):**

| Módulo | Responsabilidade |
|---|---|
| `library` | Varredura da pasta, hash, tags (`mutagen`), duração (`ffprobe`). |
| `identify` | Normalização, MusicBrainz, AcoustID opcional, score de confiança. |
| `providers/` | Interface `LyricsProvider`/`ChordProvider` com `search(track) -> [Candidate]`. Implementações: `lrclib`, `chordpro_file` (importado), `chord_detect` (local). Trocar fornecedor = novo arquivo, núcleo intacto. |
| `match` | Pontua candidatos (título, artista, álbum, duração, versão). |
| `sync` | Synchronization Engine: LRC parse, forced alignment, snapping de acordes, métricas. |
| `jobs` | Fila SQLite, claim, retentativa, timeout, logs. |
| `api` | REST + streaming com HTTP Range. |
| `web/` | SPA: biblioteca, playlists, player, tela de estudo. |

**Fonte da verdade temporal:** `audio.currentTime`, lido em `requestAnimationFrame`.
Busca do evento atual por busca binária na timeline. Nenhum timer acumula tempo, então
seek/pause/velocidade funcionam sem tratamento especial.

---

## 4. Docker Compose proposto

Uma imagem multi-stage (node build → python runtime). FFmpeg entra no P1 e o serviço `worker` no P2, quando houver o que processar; o compose atual na raiz só tem `app`. Versões exatas
serão fixadas no P0 (tags + digest) e dependências via `uv.lock` / `package-lock.json`.

```yaml
# docker-compose.yml (proposta)
services:
  app:
    image: guitar-studio:${GS_VERSION:-local}
    build: .
    command: ["gs", "serve"]
    ports: ["${GS_PORT:-8080}:8080"]
    environment: &env
      GS_TOKEN: ${GS_TOKEN:?defina GS_TOKEN no .env}
      GS_ACOUSTID_KEY: ${GS_ACOUSTID_KEY:-}
      GS_WORKERS: ${GS_WORKERS:-1}
    volumes: &vols
      - ${MUSIC_ROOT:-${HOME}}:/host:ro   # pastas de música escolhidas na interface
      - gs-data:/data
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request;urllib.request.urlopen('http://localhost:8080/healthz')"]
      interval: 30s
      timeout: 5s
      retries: 3
    restart: unless-stopped

  worker:
    image: guitar-studio:${GS_VERSION:-local}
    command: ["gs", "worker"]
    environment: *env
    volumes: *vols
    healthcheck:
      test: ["CMD", "gs", "worker-health"]   # heartbeat recente na tabela jobs
      interval: 60s
    restart: unless-stopped
    # GPU opcional: docker compose --profile gpu up -d (override com deploy.resources.reservations.devices)

volumes:
  gs-data:
```

- **Rede:** rede default do compose; apenas `app:8080` publicado. `/data` e `/host` nunca expostos via HTTP fora da rota de stream, que só serve caminhos registrados no banco.
- **Backup:** `docker compose exec app gs backup` → `sqlite3 .backup` para `/data/backups/`. O cache é regenerável e não entra no backup.
- **Atualização:** `git pull && docker compose build && docker compose up -d`; migrações (lista append-only em `backend/gs/db.py`, versão em `PRAGMA user_version`, cada uma atômica) rodam no start do `app`, com backup automático antes.

---

## 5. Modelo de dados

Conteúdo **original** (de fontes) e **derivado** (calculado) ficam separados:
`content` guarda o que veio de fora ou foi importado; `timeline` guarda o que o sistema calculou,
versionado por algoritmo. Reprocessar cria nova `timeline` sem apagar a anterior válida.

```mermaid
erDiagram
  track ||--o{ content : has
  track ||--o{ timeline : has
  track ||--o{ job : has
  playlist ||--o{ playlist_track : contains
  track ||--o{ playlist_track : in
  content ||--o{ timeline : "derived from"
```

| Tabela | Colunas principais |
|---|---|
| `track` | id, path (único), file_hash, size, mtime, duration_s, format, title, artist, album, version_tag (live/remix/cover/studio), mbid_recording, id_confidence, id_status, favorite, created_at |
| `content` | id, track_id, kind (`lyrics`/`chords`), provider, external_id, url, license_note, body (LRC/texto/ChordPro), is_synced, language, match_score, fetched_at, selected |
| `timeline` | id, track_id, content_id (nullable para acordes detectados), kind (`lyrics_line`/`chord`/`section`/`beat`), events (JSON `[{t, end, value, line_idx?, conf}]`), algorithm, algorithm_version, confidence, needs_review, created_at, active |
| `playlist` | id, name, created_at |
| `playlist_track` | playlist_id, track_id, position |
| `job` | id, track_id, step, priority, status, attempts, max_attempts, run_after, started_at, heartbeat_at, finished_at, error, log |
| `setting` | key, value (preferências do usuário: transposição por faixa, auto-scroll etc.) |

Confiança de letra e de acordes são independentes (timelines distintas).
Eventos em JSON: lidos sempre inteiros pelo player, nunca consultados individualmente.

---

## 6. Pipeline

```mermaid
flowchart TD
  S[scan: novo/alterado] --> T[tags + duração]
  T --> I[identify]
  I -->|conf >= 0.8| L[lyrics fetch]
  I -->|conf < 0.8| R1[needs_review: confirmar identificação]
  I --> P[prepare audio: WAV 16k mono + beats]
  P --> CH[chords: ChordPro importado? senão detectar]
  L -->|LRC sincronizado| LS[parse LRC + validar duração]
  L -->|só texto| V[demucs vocals]
  V --> FA[forced alignment]
  L -->|nada| NL[lyrics: not_found]
  LS --> Q[quality gate]
  FA --> Q
  CH --> CS[snap acordes às batidas]
  CS --> Q
  Q --> READY[timeline ativa / needs_review]
```

- Cada etapa é um `job` com status (`queued/running/done/failed/skipped`), tentativas (padrão 3, backoff exponencial), timeout por etapa (ex.: identify 30 s, alignment 15 min), log e erro.
- Ramos de letra e acordes são independentes: falha em um não bloqueia o outro nem a reprodução (a faixa toca assim que `tags` termina).
- Prioridade: faixa aberta no player > playlist aberta > resto da biblioteca.
- Concorrência: `GS_WORKERS` processos; etapas pesadas (Demucs/Whisper) limitadas a 1 por padrão.
- Idempotência: chave de cache = `file_hash + step + algorithm_version`. Buscas externas guardam `fetched_at`; não repetir em menos de 30 dias, salvo reprocessamento manual.
- Recuperação após reinício: jobs `running` com heartbeat vencido voltam a `queued`.

---

## 7. Estratégias

### 7.1 Identificação
1. Tags (`mutagen`): título, artista, álbum, duração; fallback para nome do arquivo (`Artista - Título`).
2. Normalização: NFKC, minúsculas, remoção de acentos para comparação, remoção de sufixos (`(Remastered 2011)`, `feat.`) guardados em `version_tag`.
3. MusicBrainz `recording` search por título+artista, filtrando por duração ±3 s. Rate limit: 1 req/s com User-Agent identificando a aplicação (sem dados pessoais).
4. AcoustID opcional (chave do usuário): envia só o fingerprint Chromaprint (`fpcalc`) + duração, nunca o áudio.
5. Score = média ponderada (título 0,35, artista 0,35, duração 0,2, álbum 0,1), com penalidade se `live/remix/cover` divergir. ≥ 0,8 aceita; senão pede confirmação.

### 7.2 Letras
- LRCLIB `GET /api/get` (título, artista, álbum, duração); fallback `/api/search`. Preferir `syncedLyrics`.
- Validar LRC: último timestamp < duração; monotonicidade; se a duração do LRCLIB divergir > 2 s da faixa, rebaixar confiança (provavelmente outra versão).
- Idioma: `langdetect` ou similar sobre o texto (usado para escolher o modelo de alinhamento).
- Não encontrado → `not_found`. Nunca gerar letra.

### 7.3 Acordes (D1)
- Prioridade: ChordPro importado pelo usuário > detecção local.
- **Spike obrigatório no P0** comparando candidatos no conjunto de teste, verificando LICENSE de código **e de modelos**: `autochord` (MIT), `pyace` (BSD-3), `madmom` (código BSD; modelos com licença não comercial — aceitável para uso pessoal, verificar), Chordino/NNLS-Chroma (GPL). Critério: acurácia maj/min, tempo de CPU, licença.
- Pós-processamento: suavização (duração mínima de acorde), snap às batidas (librosa `beat_track`), normalização de nomes (`chordparser` ou tabela própria).
- Transposição: no cliente, por semitons, sobre nomes normalizados. Tonalidade estimada pelo histograma de acordes (barato; exibida como "estimada").
- Acordes **não** são presos a linhas: são eventos com tempo próprio; a UI os posiciona sobre a linha de letra ativa naquele instante, permitindo vários por linha.

### 7.4 Sincronização de letra
1. **Camada 1:** LRC válido do LRCLIB → usar.
2. **Camada 2:** Demucs `htdemucs` isola a voz → WhisperX ou stable-ts alinha o texto conhecido (spike P0 decide; ambos aceitam texto de referência). Saída: início/fim por linha (palavras guardadas para P99.4, sem UI).
3. Senão: letra sem sync, `needs_review`.

**Métricas de qualidade:**
- Letra: % de palavras alinhadas com probabilidade ≥ limiar; linhas com duração impossível (< 0,3 s ou > 20 s); desvio entre alinhamento e LRC quando ambos existem (permite medir erro real no conjunto de teste).
- Acordes: confiança média do modelo; % de mudanças coincidentes com batidas.
- `needs_review` se qualquer métrica ficar abaixo do limiar. Pipeline concluída ≠ sincronizada.

---

## 8. Wireframes

**Biblioteca**
```
+--------------------------------------------------------------+
| Guitar Studio   [Biblioteca] [Playlists]       [buscar.....] |
+--------------------------------------------------------------+
| Artista v | Álbum v | Status: [todos v]          [Reescanear] |
|--------------------------------------------------------------|
| * Título            Artista       ID   Letra  Acordes  Sync  |
|   Wonderwall        Oasis         ok   LRC    det.     ok    |
|   Asa Branca        L. Gonzaga    ?    ...    ...      ...   |  ? = confirmar
|   Live Track        X             ok   none   det.     -     |
+--------------------------------------------------------------+
| Fila: 12 pendentes, 1 processando (alinhamento: Asa Branca)  |
+--------------------------------------------------------------+
```

**Estudo / Player**
```
+--------------------------------------------------------------+
| < Playlist: Estudo semana 1        Wonderwall - Oasis        |
+-----------------------------------------+--------------------+
|    Em7         G                        |  Atual:   Em7      |
|  Today is gonna be the day              |  [diagrama]        |
|  > Dsus4        A7sus4            <     |  Próximo: G        |
|  > That they're gonna throw it back <   |  [diagrama menor]  |
|    Em7      G                           |                    |
|  By now you should've somehow           |  Tom est.: F#m     |
|                                         |  Transpor [-] 0 [+]|
+-----------------------------------------+--------------------+
| |< [>||] >|  01:12 ======o-------- 04:18   Vol ===o          |
| Vel [0.75x v]  A-B [A][B][x]  Metrônomo [ ] Auto-scroll [x]  |
| Esconder: [ ] letra [ ] acordes          Sync: ok (0.91)     |
+--------------------------------------------------------------+
```
Atalhos: Espaço play/pause, ←/→ ±5 s, ↑/↓ volume, `[`/`]` velocidade, `A`/`B` loop, `N`/`P` próxima/anterior.

---

## 9. Fontes externas e licenciamento

| Fonte | Uso | Condições verificadas | Decisão |
|---|---|---|---|
| MusicBrainz API | Identificação | Dados centrais CC0; limite 1 req/s; User-Agent obrigatório | Usar |
| AcoustID | Fingerprint | Gratuito para uso não comercial, exige registro de aplicação; comercial via AcoustID OÜ | Opcional, desligado |
| LRCLIB | Letras (sincronizadas) | API gratuita, sem chave; conteúdo enviado pela comunidade; servidor open source e self-hostável | Usar; cache só local |
| Musixmatch | Letras licenciadas | Comercial; plano gratuito com letra truncada | Não no MVP; provedor plugável |
| Genius | Letras | API não retorna letra | Não usar |
| Ultimate Guitar / Cifra Club | Cifras | Nenhuma API pública encontrada; só scrapers não oficiais | **Não usar** |
| Demucs, WhisperX/stable-ts, librosa, ACR | Processamento local | Verificar LICENSE de código e pesos no spike | Usar após verificação |

**Riscos legais:**
- Letras são protegidas por direito autoral independentemente da fonte. O LRCLIB não concede licença das letras. Mitigação: uso pessoal, cache apenas no volume local, nenhuma exportação/compartilhamento de letra no MVP, origem registrada em `content.provider/url`. A decisão de usar fica documentada no ADR-0004 e cabe ao usuário.
- Acordes detectados do próprio áudio do usuário são análise derivada local, sem redistribuição.
- P99.5 (compartilhamento) deve compartilhar só referências e timelines, nunca letra.

---

## 10. Roadmap e critérios de aceite

Toda fase: branch → lint (ruff, eslint) → type check (mypy/pyright, tsc) → testes → build Docker → PR → CI verde → docs atualizadas.

| Fase | Entrega | Critério de aceite verificável |
|---|---|---|
| **P0 Fundação** | Repo, Dockerfile, compose, FastAPI + SPA vazia, SQLite + Alembic, CI; spikes de ACR e alinhamento com relatório | `docker compose up -d` em máquina limpa → `/healthz` 200 em < 60 s; CI verde; relatório do spike com acurácia/tempo/licença por ferramenta |
| **P1 Biblioteca e player** | Varredura, tags, streaming Range, player completo, playlists, favoritos, shuffle | 500 arquivos escaneados sem duplicata; reescaneamento só processa alterados; seek em FLAC/MP3 funciona; reinício mantém playlists |
| **P2 Descoberta** | identify, LRCLIB, match, UI de confirmação, fila com prioridade | ≥ 90% de identificação correta no conjunto de teste; abaixo do limiar sempre vai para confirmação; nenhuma chamada externa repetida em < 30 dias |
| **P3 Sincronização** | Parse LRC, Demucs+alinhamento, detecção de acordes, timeline, auto-scroll, métricas | Métricas do PRD atingidas no conjunto de teste; após seek/pause/0,5x a linha destacada corresponde ao áudio (teste E2E); faixas abaixo do limiar exibem `needs_review` |
| **P4 Estudo** | Loop A-B, velocidade, transposição, diagramas, metrônomo, esconder letra/acordes | Transposição ±12 correta para todo o vocabulário; loop A-B com erro ≤ 50 ms; metrônomo usa BPM detectado |
| **P5 Automação** | Ajustes de limiares, reprocessamento em lote, ajuste manual de offset, upload pelo navegador, histórico | Reprocessar não apaga timeline válida anterior; fila sobrevive a `docker compose restart` |
| **P6 Estabilização** | Hardening, backup/restore, docs de instalação/atualização, release com versões fixadas | Restore de backup reproduz biblioteca e playlists; teste de upgrade de versão N-1 → N passa |

Conjunto de teste (P0-5): não existe base livre de músicas completas com gabarito de acordes. Usamos **JamendoLyrics** (79 músicas CC em 4 idiomas, letra alinhada por palavra; licença por faixa) para letra/alinhamento e **GuitarSet** v1.1.0 (CC BY 4.0, trechos de ~30 s de violão com acordes anotados em JAMS) para acordes. Baixados das fontes oficiais por `backend/tools/corpus.py` para `testdata/` (fora do git e da imagem), removíveis com `remove`. Casos não cobertos (ao vivo, cifra em outro tom) ficam como lacuna conhecida.

---

## 11. Riscos técnicos

| Risco | Impacto | Mitigação |
|---|---|---|
| Acurácia de ACR em gravações reais (~60–80% em literatura para maj/min) | Acordes errados | Spike P0; `needs_review`; ChordPro importado sobrepõe; exibir "detectado" |
| Alinhamento forçado falha em canto com efeitos/backing vocals | Letra fora de sync | Demucs; quality gate; fallback sem sync honesto |
| Custo de CPU (Demucs + Whisper) | Fila lenta em biblioteca grande | Prioridade pela faixa aberta; cache por hash; perfil GPU |
| Tamanho da imagem (PyTorch + modelos ~ vários GB) | Build lento | Modelos em volume, baixados no primeiro uso; imagem CPU-only por padrão |
| Cobertura do LRCLIB para música brasileira/nicho | Mais alinhamento forçado | Medir no conjunto de teste; Musixmatch plugável |
| Disponibilidade do LRCLIB (serviço comunitário) | Sem letras novas | Cache local; LRCLIB é self-hostável se necessário |
| Licença de pesos de modelos (não comercial) | Restrição de distribuição | Verificar no spike; uso pessoal aceito; documentar em ADR |
| Direito autoral de letras | Legal | Seção 9 |
