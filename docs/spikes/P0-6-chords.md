# Spike P0-6 — Detecção de acordes

Data: 2026-11-28. Código: `spikes/chords/run.py`. Corpus: `tools/corpus.py` (GuitarSet).

## Decisão

**Chordino** (plugin Vamp NNLS-Chroma) é o detector do MVP. Ele teve a melhor acurácia e
leva cerca de 6 s de CPU para uma música de 4 min.

## Método

- 180 trechos `comp` do GuitarSet v1.1.0 (violão acompanhando, ~30 s cada, 91 min no total).
- A referência tem duas versões: **performed**, os acordes efetivamente tocados (anotação semiautomática revisada), e **instructed**, os do lead sheet.
- Métricas do `mir_eval.chord.evaluate`, ponderadas por duração:
  - `majmin`: acerto da tríade maior/menor (a métrica alvo);
  - `root`: acerto da fundamental;
  - `seg`: qualidade das fronteiras de mudança de acorde (importa para a sincronização).
- CPU medida com `time.process_time` em um Ryzen 5 2600, sem GPU.

## Resultados (média de 180 trechos)

| Método | majmin performed | mediana | p25 | trechos < 0,5 | majmin instructed | root | seg | CPU s / min de áudio |
|---|---|---|---|---|---|---|---|---|
| **Chordino** | **0,740** | 0,85 | 0,65 | 26 | 0,694 | 0,750 | 0,848 | 1,46 |
| autochord | 0,694 | 0,76 | 0,59 | 32 | 0,664 | 0,693 | 0,815 | 1,47 |
| baseline (librosa CQT + templates + Viterbi) | 0,643 | 0,75 | 0,42 | 54 | 0,627 | 0,689 | 0,833 | 0,43 |
| madmom (CNN + CRF) | — | | | | | | | > 12 |
| BTC | — | | | | | | | |

- **madmom:** a execução foi interrompida depois de mais de 18 min sem terminar. Isso dá mais de 12 s de CPU por minuto de áudio, em um único núcleo. No primeiro trecho, o único medido, marcou 0,73 majmin. Também foi descartado pela licença dos modelos (CC BY-NC-SA).
- **BTC** (MIT): roda com carregamento seguro (`weights_only=True`, allowlist restrita a tipos numpy). No primeiro trecho marcou 0,57 majmin. Não foi rodado no corpus inteiro, por decisão de seguir com o Chordino.
- **autochord:** usa o próprio NNLS-Chroma como entrada e ficou abaixo do Chordino puro. Ainda depende de TensorFlow e do Keras legado.

## Limitações

- O GuitarSet tem só violão solo. Em mixagens completas, com voz, bateria e baixo, a acurácia deve ser menor. Nenhuma base livre tem gabarito de acordes para músicas completas, então isso não foi medido.
- A avaliação é só maj/min. O Chordino também emite tétrades (`Ebmaj7`), que o script reduz a tríades. A UI pode exibir o rótulo completo.
- Cerca de 14% dos trechos (26 de 180) ficaram abaixo de 0,5. O quality gate do P3 precisa marcar esses casos com `needs_review`.

## Consequências para a implementação (P3-4)

- **Licença:** o plugin NNLS-Chroma/Chordino é GPL. O uso local e self-hosted é compatível. Para distribuir a imagem, é preciso publicar o código-fonte do plugin ou o link para ele.
- **Binário:** o `nnls-chroma.so` usado no spike veio dentro do pacote `autochord`. A imagem deve compilar o plugin a partir do fonte oficial. Isso ainda não foi verificado e fica como tarefa do P3-4.
- **Host Vamp:** o pacote Python `vamp` acessa o plugin pela função `vamp.collect(y, sr, "nnls-chroma:chordino")`, com o áudio em 44,1 kHz mono.
- **Saída:** segmentos com rótulo e início. O fim de cada segmento é o início do seguinte, e o último termina no fim do áudio. Os rótulos são normalizados para a notação Harte (`Eb:maj`) antes da transposição.
