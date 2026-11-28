# Guitar Studio --- PROMPT.md

## Prompt mestre de produto, arquitetura e desenvolvimento

Atue como um time sênior composto por Product Manager, UX/UI Designer,
Software Architect, engenheiros Full Stack, especialistas em áudio
digital, IA e QA.

Sua missão é projetar e desenvolver o **Guitar Studio**, um WebApp para
aprender a tocar violão e guitarra utilizando músicas armazenadas no
computador do usuário.

O produto deve automatizar ao máximo a experiência. O usuário não deve
precisar cadastrar manualmente letras, cifras ou sincronizar cada
música.

**Princípio central: o usuário escolhe as músicas e monta playlists; o
aplicativo faz o restante.**

Neste primeiro momento, produza os artefatos de planejamento e
arquitetura. Não comece a implementação antes da aprovação do plano.

------------------------------------------------------------------------

# 1. Visão do produto

Criar uma plataforma web que combine:

-   Player de áudio.
-   Biblioteca musical local.
-   Gerenciador de playlists.
-   Identificação automática das músicas.
-   Busca automática de letras.
-   Busca automática de cifras.
-   Sincronização de letra e cifra com o áudio.
-   Auto-scroll sincronizado.
-   Ferramentas de aprendizado de violão e guitarra.

O aplicativo deve funcionar em ambiente self-hosted, executado por
Docker. Não depender de serviços de streaming para reproduzir músicas. O
usuário utilizará arquivos de áudio disponíveis em seu próprio
computador.

# 2. Experiência principal

O fluxo ideal:

1.  Usuário acessa o Guitar Studio pelo navegador.
2.  Importa músicas locais.
3.  O sistema identifica artista, título, álbum e versão.
4.  O usuário organiza as músicas em playlists.
5.  O aplicativo pesquisa automaticamente letras e cifras.
6.  O sistema seleciona as melhores correspondências.
7.  O motor de sincronização alinha letra e cifras à gravação.
8.  O usuário abre a playlist e aperta Play.
9.  Letra, cifras e acordes acompanham a reprodução automaticamente.

Pesquisa, identificação e sincronização devem ocorrer em background. O
processamento de uma música não deve bloquear o uso das demais.

Intervenção manual deve ser exceção, não o fluxo normal. Quando a
confiança for baixa, solicitar confirmação em vez de apresentar um
resultado incerto como correto.

# 3. Plataforma e infraestrutura

## 3.1 Arquitetura

Construir um WebApp executado integralmente em Docker Compose.

Preferência tecnológica inicial:

-   Frontend: React + TypeScript.
-   Build: Vite.
-   Backend: Python + FastAPI.
-   Banco de dados: PostgreSQL ou SQLite, mediante justificativa.
-   Processamento assíncrono: Redis + worker, somente se necessário.
-   Áudio: Web Audio API e HTML5 Audio, avaliando suporte aos formatos.
-   Processamento de áudio: FFmpeg e ferramentas especializadas, quando
    necessário.
-   Proxy reverso: Caddy ou Nginx.

Avaliar se todos os serviços são realmente necessários. Evitar
complexidade sem benefício comprovado. Justificar escolhas com base em
requisitos reais.

## 3.2 Docker

Entregar:

-   Dockerfile do frontend.
-   Dockerfile do backend.
-   Docker Compose.
-   Volumes persistentes.
-   Configuração de rede.
-   Health checks.
-   Variáveis de ambiente.
-   Configuração de backup.
-   Procedimento de atualização.

Fixar versões das imagens e dependências. O ambiente deve ser
reproduzível e consistente após reinicialização.

O usuário deve conseguir iniciar a aplicação com:

``` bash
docker compose up -d
```

A aplicação deve ser acessível pelo navegador na rede local. Não exigir
Kubernetes.

## 3.3 Acesso aos arquivos locais

O aplicativo deve permitir selecionar músicas diretamente do computador.

Avaliar:

-   File System Access API.
-   File Picker API.
-   Upload para armazenamento local do Docker.
-   Referências a arquivos locais, quando suportadas pelo navegador.

Escolher a abordagem com melhor compatibilidade e confiabilidade.
Documentar limitações de navegadores e permissões de acesso aos
arquivos.

Não enviar músicas para serviços externos. Se houver upload para o
backend, armazenar os arquivos em volume persistente e evitar
duplicações desnecessárias.

# 4. Identificação automática das músicas

Criar um módulo `Music Identification`.

Responsabilidades:

-   Ler metadados ID3 e outros metadados disponíveis.
-   Identificar título, artista, álbum, duração e versão.
-   Normalizar nomes.
-   Identificar músicas com metadados incompletos.
-   Evitar confundir covers, versões ao vivo, remixes e gravações de
    estúdio.

Avaliar integração com AcoustID/Chromaprint e MusicBrainz. A
identificação por fingerprint deve ser opcional e respeitar privacidade.
Não enviar o áudio completo a serviços externos.

Utilizar título e artista como primeira estratégia de pesquisa,
complementando com fingerprint quando necessário.

Implementar score de confiança e permitir correção pelo usuário.

# 5. Busca automática de letras

Criar um módulo `Lyrics Discovery`.

Objetivo: localizar automaticamente a letra correspondente à música
identificada.

Avaliar fontes e APIs que permitam utilização compatível com seus termos
e licenças. Considerar:

-   Fontes de letras sincronizadas.
-   APIs de metadados musicais.
-   Fontes com letras em formato LRC.
-   Fontes que ofereçam timestamps por linha ou palavra.
-   Integrações licenciadas ou autorizadas.

Requisitos:

-   Busca por título e artista.
-   Correspondência por versão da gravação.
-   Normalização de caracteres e pontuação.
-   Identificação de idioma.
-   Avaliação de confiança.
-   Priorização de letras sincronizadas.
-   Cache dos resultados.
-   Registro da origem e dos metadados de licenciamento.

Não fazer scraping indiscriminado nem contornar paywalls, autenticação
ou mecanismos de proteção.

Não reproduzir ou armazenar conteúdo protegido quando a fonte ou licença
não permitir. Quando não houver fonte autorizada disponível, informar
que a letra não foi encontrada. Não inventar letras.

# 6. Busca automática de cifras

Criar um módulo `Chord Discovery`.

Objetivo: localizar cifras correspondentes à música e à versão
identificada.

Pesquisar fontes com APIs, licenças ou permissões de utilização
adequadas.

Requisitos:

-   Buscar por título e artista.
-   Identificar tonalidade.
-   Identificar acordes.
-   Identificar progressões harmônicas.
-   Identificar estrutura musical.
-   Diferenciar versões e tonalidades.
-   Normalizar representação dos acordes.
-   Avaliar confiança do resultado.

Preferir cifras estruturadas em formatos como ChordPro.

Quando houver diversas versões, selecionar a que melhor corresponde à
música identificada. Permitir transposição.

Não depender de scraping não autorizado de plataformas de cifras. Não
afirmar que uma cifra corresponde exatamente à gravação sem evidência
suficiente.

# 7. Sistema inteligente de correspondência

Criar um mecanismo que combine os resultados de identificação, letra e
cifra.

Avaliar:

-   Correspondência de título.
-   Artista.
-   Álbum.
-   Duração.
-   Versão.
-   Estrutura da música.
-   Tonalidade.
-   Similaridade entre metadados.

Cada resultado deve ter um score de confiança. O sistema deve selecionar
automaticamente o melhor resultado quando houver confiança suficiente.

Quando houver ambiguidade relevante, solicitar confirmação do usuário.
Não apresentar correspondência incerta como confirmada.

# 8. Motor de sincronização automática

Esta é a principal diferenciação do produto.

Criar um módulo independente chamado `Synchronization Engine`.

Sua responsabilidade é relacionar a posição temporal do áudio com:

-   Linhas da letra.
-   Palavras, quando disponíveis.
-   Acordes.
-   Mudanças de acordes.
-   Seções da música.

## 8.1 Estratégia em camadas

**Camada 1 --- Sincronização existente**

Quando a fonte fornecer LRC ou timestamps confiáveis, utilizar esses
dados.

**Camada 2 --- Alinhamento forçado**

Quando houver letra autorizada, mas sem timestamps:

-   Analisar o áudio.
-   Utilizar reconhecimento de fala ou ferramentas de forced alignment.
-   Estimar o início e fim das linhas.
-   Buscar sincronização por palavra quando viável.
-   Validar a qualidade do alinhamento.

Avaliar Whisper e ferramentas especializadas de forced alignment.
Considerar que música cantada possui características diferentes de fala
convencional.

**Camada 3 --- Alinhamento musical**

Quando não houver timestamps:

-   Analisar duração.
-   Detectar silêncio.
-   Detectar batidas.
-   Estimar BPM.
-   Identificar seções musicais.
-   Utilizar características acústicas para refinar o alinhamento.

Não assumir que o primeiro verso começa no início do arquivo.

**Camada 4 --- Sincronização de cifras**

Associar os acordes à timeline utilizando:

-   Progressão harmônica.
-   Estrutura da música.
-   BPM.
-   Batidas.
-   Mudanças harmônicas detectadas no áudio.
-   Posições relativas dos acordes na cifra encontrada.

Não assumir que os acordes mudam sempre no início das linhas. Suportar
vários acordes dentro da mesma linha.

## 8.2 Precisão e qualidade

Priorizar:

1.  Sincronização por linha.
2.  Sincronização por acorde.
3.  Sincronização por palavra.

A sincronização por palavra pode ser evolução posterior, sem comprometer
a entrega inicial.

Criar métricas de precisão e identificar sincronizações que precisam de
revisão. A confiança da sincronização da letra deve ser independente da
confiança da sincronização dos acordes.

# 9. Player musical

Implementar:

-   Play/Pause.
-   Seek.
-   Volume.
-   Barra de progresso.
-   Tempo atual e duração.
-   Próxima e anterior.
-   Reprodução contínua.
-   Controle de velocidade.
-   Preservação de pitch quando possível.
-   Loop A-B.
-   Atalhos de teclado.

A posição real do áudio será sempre a referência temporal. Não utilizar
timers visuais como fonte da verdade.

Garantir sincronização após seek, pause, resume e alteração de
velocidade.

# 10. Interface de reprodução

Criar uma experiência de estudo com:

-   Player.
-   Letra sincronizada.
-   Acordes destacados.
-   Próximo acorde.
-   Diagrama do acorde.
-   Auto-scroll.
-   Controle de velocidade.
-   Loop.
-   Transposição.

A linha atual deve ficar visualmente destacada. O acorde atual deve ser
exibido claramente. Permitir antecipar visualmente o próximo acorde.

A rolagem deve ser suave e acompanhar a reprodução. O usuário pode
desativar o auto-scroll.

Criar visualização específica para guitarra e violão, incluindo
diagramas de acordes e posições no braço.

# 11. Biblioteca e playlists

Implementar:

-   Importação em lote.
-   Biblioteca musical.
-   Busca.
-   Organização por artista e álbum.
-   Playlists.
-   Reprodução sequencial.
-   Reprodução aleatória.
-   Histórico.
-   Favoritos.
-   Status de identificação.
-   Status de letra.
-   Status de cifra.
-   Status de sincronização.

O usuário deve conseguir importar dezenas ou centenas de músicas e
deixar o processamento acontecer em background.

Criar fila de processamento com prioridade. Permitir reprocessar músicas
individualmente. Evitar repetir buscas desnecessariamente.

# 12. Ferramentas de aprendizado --- MVP

Implementar:

-   Repetição de trechos.
-   Controle de velocidade.
-   Transposição.
-   Diagramas de acordes.
-   Metrônomo.
-   Contagem de compassos, quando viável.
-   Destaque de mudança de acorde.
-   Modo de esconder cifras.
-   Modo de esconder letras.

Não incluir funcionalidades avançadas no MVP sem justificativa.

# 13. Modelo de dados

Projetar entidades para:

-   Track.
-   Artist.
-   Album.
-   AudioFile.
-   Playlist.
-   PlaylistTrack.
-   Lyrics.
-   LyricsSource.
-   ChordSheet.
-   Chord.
-   ChordSource.
-   SongSection.
-   TimelineEvent.
-   SynchronizationProfile.
-   ProcessingJob.
-   ProcessingResult.
-   PracticeSession.

Guardar:

-   Origem dos conteúdos.
-   Referências externas.
-   Licenciamento e condições de utilização.
-   Score de confiança.
-   Data da última pesquisa.
-   Versão do algoritmo de sincronização.
-   Status do processamento.

Separar conteúdo original das informações derivadas pelo sistema.
Permitir refazer o processamento sem perder dados válidos.

# 14. Pipeline de processamento automático

Criar pipeline assíncrona:

1.  Importação do arquivo.
2.  Extração dos metadados.
3.  Identificação da música.
4.  Busca de letra.
5.  Busca de cifra.
6.  Correspondência entre fontes e gravação.
7.  Análise de áudio.
8.  Sincronização da letra.
9.  Sincronização dos acordes.
10. Avaliação da qualidade.
11. Persistência dos resultados.
12. Disponibilização no player.

Cada etapa deve possuir:

-   Estado.
-   Logs.
-   Tentativas.
-   Timeout.
-   Tratamento de falhas.
-   Possibilidade de reprocessamento.

Uma falha na busca de cifras não deve impedir a reprodução da música ou
a exibição da letra.

Permitir processamento concorrente com limites configuráveis.

# 15. Segurança, privacidade e direitos autorais

-   Áudios permanecem no ambiente local.
-   Não transmitir áudio para terceiros sem autorização explícita.
-   Fingerprinting externo deve transmitir somente os dados estritamente
    necessários.
-   Não armazenar letras e cifras sem permissão ou licença adequada.
-   Respeitar direitos autorais e termos das APIs.
-   Implementar limites de requisições.
-   Validar uploads e arquivos.
-   Proteger endpoints.
-   Não expor volumes internos do Docker.
-   Não executar arquivos importados.
-   Registrar a procedência do conteúdo.

A arquitetura deve permitir trocar fornecedores de letras e cifras sem
modificar o núcleo do aplicativo.

# 16. Estratégia de testes

Criar testes automatizados para:

-   Importação.
-   Metadados.
-   Identificação.
-   Busca de letras.
-   Busca de cifras.
-   Correspondência de versões.
-   Pipeline assíncrona.
-   Sincronização.
-   Player.
-   Seek.
-   Auto-scroll.
-   Alteração de velocidade.
-   Persistência.
-   Recuperação após reinicialização.

Criar coleção de áudios de teste com metadados e conteúdos autorizados.

Testar especialmente:

-   Músicas com introdução longa.
-   Músicas com refrões repetidos.
-   Mudanças de BPM.
-   Músicas ao vivo.
-   Músicas com pausas.
-   Músicas com múltiplos acordes na mesma linha.
-   Áudios com metadados incompletos.
-   Letras sem timestamps.
-   Cifras em tonalidade diferente da gravação.

Estabelecer métricas para qualidade de sincronização. Não considerar uma
música sincronizada apenas porque a pipeline terminou sem erros.

# 17. Roadmap de implementação --- MVP

**P0 --- Fundação**

-   Arquitetura.
-   Docker.
-   Backend.
-   Frontend.
-   Persistência.
-   Biblioteca musical.

**P1 --- Player e playlists**

-   Reprodução.
-   Importação em lote.
-   Biblioteca.
-   Playlists.

**P2 --- Descoberta automática**

-   Identificação.
-   Busca de letras.
-   Busca de cifras.
-   Fontes e provedores.
-   Correspondência e confiança.

**P3 --- Sincronização**

-   Timeline.
-   Alinhamento de letras.
-   Sincronização de acordes.
-   Auto-scroll.
-   Indicadores de qualidade.

**P4 --- Ferramentas de estudo**

-   Loop.
-   Velocidade.
-   Transposição.
-   Diagramas.
-   Metrônomo.

**P5 --- Inteligência e automação**

-   Refinamento da sincronização.
-   Melhorias de identificação.
-   Processamento em lote.
-   Melhorias de qualidade e confiabilidade.

**P6 --- Estabilização**

-   Testes.
-   Performance.
-   Segurança.
-   Documentação.
-   Backup.
-   Distribuição Docker.

# 18. Processo de desenvolvimento

Trabalhar de maneira incremental.

Antes de implementar, produzir:

1.  PRD.
2.  Arquitetura técnica.
3.  Diagrama de componentes.
4.  Modelo de dados.
5.  Diagrama da pipeline.
6.  Estratégia de integração com fontes externas.
7.  Avaliação de APIs e licenças.
8.  Estratégia de sincronização.
9.  Wireframes.
10. Estrutura de diretórios.
11. PLAN.md.
12. TODO.md.
13. ADRs.
14. Backlog de issues.

Cada fase deve possuir critérios de aceite verificáveis.

Para cada implementação:

-   Criar branch.
-   Implementar.
-   Executar lint.
-   Executar testes.
-   Executar type checking.
-   Validar build Docker.
-   Abrir PR.
-   Aguardar CI verde.
-   Atualizar documentação.

Não avançar com CI pendente. Não realizar merges com testes, lint ou
verificações falhando. Manter documentação consistente com o código.

# 19. Entrega da primeira etapa

Não implementar ainda.

Entregar um plano técnico completo com:

-   PRD.
-   Arquitetura.
-   Componentes.
-   Modelo de dados.
-   Docker Compose proposto.
-   Pipeline automática.
-   Fontes e APIs viáveis para letras e cifras.
-   Análise de licenciamento.
-   Estratégia de identificação.
-   Estratégia de sincronização.
-   Wireframes.
-   Roadmap P0--P6.
-   Issues.
-   Critérios de aceite.
-   Riscos técnicos.

Apresentar recomendações objetivas sobre:

1.  Melhor estratégia para acessar músicas locais pelo navegador.
2.  Melhor tecnologia para processamento de áudio.
3.  Fontes reais e utilizáveis para letras.
4.  Fontes reais e utilizáveis para cifras.
5.  Estratégia de sincronização automática.
6.  Necessidade de Redis e workers.
7.  Banco de dados mais adequado.
8.  Requisitos mínimos de hardware.
9.  Recursos que precisam de internet.
10. Limitações legais e técnicas.

Não inventar APIs, fontes ou capacidades. Validar existência e condições
de uso dos serviços externos antes de recomendar integrações.

Priorizar uma solução implementável, econômica, confiável e simples de
manter.

**Objetivo final do MVP:** importar uma playlist, apertar Play e
acompanhar automaticamente a música com letra e cifras sincronizadas,
sem trabalho manual do usuário na situação normal.

------------------------------------------------------------------------

# 20. P99 --- Evoluções futuras e funcionalidades avançadas

Esta fase representa o roadmap de evolução do Guitar Studio após a
conclusão e estabilização do MVP (P0--P6).

**Regra fundamental:** não implementar funcionalidades P99 durante as
fases P0--P6. Apenas preparar a arquitetura para permitir sua inclusão
futura, sem criar complexidade prematura.

## P99.1 --- Detecção automática de acordes

Desenvolver mecanismo de análise de áudio capaz de:

-   Detectar acordes diretamente da gravação.
-   Identificar mudanças de acordes.
-   Estimar o momento exato de cada mudança.
-   Sugerir acordes para trechos sem cifras disponíveis.
-   Comparar acordes detectados com cifras encontradas na internet.
-   Atribuir score de confiança.
-   Permitir correção manual.

Avaliar bibliotecas e modelos especializados em Automatic Chord
Recognition.

## P99.2 --- Identificação automática de tonalidade

Implementar análise musical para:

-   Identificar a tonalidade original.
-   Estimar escala maior ou menor.
-   Identificar possíveis modulações.
-   Comparar tonalidade detectada com cifras encontradas.
-   Sugerir transposição.
-   Identificar possíveis erros nas cifras.

Exibir a tonalidade identificada no player e na tela de estudo.

## P99.3 --- Separação de instrumentos (Audio Source Separation)

Implementar separação de stems para permitir:

-   Reduzir ou remover guitarra da gravação.
-   Reduzir ou remover violão.
-   Isolar voz.
-   Isolar baixo.
-   Isolar bateria.
-   Reproduzir combinações personalizadas dos instrumentos.

Objetivo principal: permitir que o usuário pratique violão ou guitarra
acompanhando a música original sem ouvir o instrumento que está
estudando.

Avaliar modelos como Demucs e alternativas equivalentes.

Priorizar processamento local, com aceleração por GPU quando disponível.
Permitir processamento em background e cache dos resultados.

## P99.4 --- Modo karaokê musical

Evoluir a sincronização de letras para nível de palavra.

Implementar:

-   Destaque palavra por palavra.
-   Sincronização precisa com a voz.
-   Acompanhamento visual do andamento.
-   Destaque da palavra atual.
-   Identificação de pausas e entradas vocais.
-   Suporte a músicas com backing vocals, quando tecnicamente viável.

A experiência deve combinar karaokê tradicional com visualização
simultânea de cifras.

## P99.5 --- Biblioteca de cifras compartilhável

Criar mecanismos de exportação e importação de projetos musicais.

Permitir:

-   Exportar letra e cifras em formatos compatíveis.
-   Exportar projetos completos com timestamps.
-   Importar projetos de outros usuários.
-   Compartilhar progressões e diagramas de acordes.
-   Compartilhar playlists sem necessariamente compartilhar arquivos de
    áudio.
-   Versionar e atualizar cifras.
-   Comparar diferentes versões de uma música.

Priorizar formatos abertos, como ChordPro e LRC, complementados por um
formato próprio documentado para sincronização completa.

Respeitar direitos autorais e licenças. Compartilhamento de referências
e metadados não deve implicar redistribuição não autorizada de letras ou
gravações.

## P99.6 --- Modo professor

Criar uma área para professores de violão e guitarra.

Funcionalidades:

-   Criar exercícios personalizados.
-   Criar sequências de estudo.
-   Montar playlists didáticas.
-   Definir músicas e trechos específicos.
-   Definir velocidade de execução.
-   Definir acordes que devem ser praticados.
-   Criar exercícios de transição entre acordes.
-   Definir metas de prática.
-   Acompanhar evolução do aluno.
-   Criar trilhas de aprendizado por nível.
-   Compartilhar exercícios e planos de estudo.

Avaliar futuramente suporte a múltiplos usuários e perfis de
professor/aluno.

## P99.7 --- Requisitos de planejamento

Antes de iniciar qualquer funcionalidade P99:

1.  Avaliar viabilidade técnica.
2.  Avaliar custo de processamento.
3.  Avaliar necessidade de GPU.
4.  Avaliar licenciamento dos modelos.
5.  Avaliar impacto na arquitetura.
6.  Criar ADR específico.
7.  Criar PRD da funcionalidade.
8.  Criar critérios de aceite e testes.
9.  Implementar isoladamente, sem comprometer funcionalidades
    existentes.

## Critério de conclusão do P99

As funcionalidades devem ser desenvolvidas individualmente, cada uma com
seu próprio escopo, testes, documentação e critérios de aceite.

P99 não é requisito para considerar o MVP concluído.

A arquitetura de P0--P6 deve permitir essas evoluções, mas sem antecipar
sua implementação.
