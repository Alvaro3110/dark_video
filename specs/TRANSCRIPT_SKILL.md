# TRANSCRIPT_SKILL — skill de roteiro a partir de transcrições

> v0.1.2 — 2026-12-04. Lição do vídeo "Antigravity 2.0 EDIT my Entire
> YouTube Video" (AndyNoCode): usar /swarm para estudar seis
> transcrições e transformar o aprendizado numa skill de roteiro.
> Template em `templates/skill-transcript-study.md`; código em
> `stages/transcript_skill.py`.

## 1. O fluxo (no Antigravity)

1. Escolha o canal/estilo de referência (6 vídeos recentes).
2. No Antigravity, peça para estudar as 6 transcrições (uma lane por
   transcrição, ou um agente único — tarefa focada, sem swarm
   obrigatório) e preencher a tabela de observações: tipo de hook,
   palavras-gatilho, tom, frase média, espaçamento de beats, frases
   a evitar, fazer/não fazer.
3. Agregue as 6 observações com `distil_skill()` — mediana de frase
   e de beat, hook e tom mais comuns, união das frases banidas.
4. Valide cada roteiro novo com `validate_script_against_skill()`:
   hook nos primeiros 30 s, frase média na faixa (0,5×–1,5× da
   mediana), nenhuma frase banida, um beat de retenção por trecho.

## 2. O que a skill NÃO é

- **Não é cópia:** nenhuma frase de transcrição entra no projeto —
  só métricas e padrões. Copiar narração é violação de Y09/V03.
- **Não substitui a tese:** a skill mede o padrão do canal
  (como se conta), o motor de roteiro exige a tese própria
  (o que se conta, Y01). Um roteiro dentro do padrão e sem tese
  continua reprovado.
- **Não é o arco Pessoa contra Sistema:** o arco
  (`dark-script-engine/specs/STORYTELLING.md`) é uma estrutura de
  7 atos; a skill é o acabamento (tom, frase, beat) dentro de
  qualquer estrutura. Os dois se somam, não se duplicam.

## 3. Regras

- **6 transcrições, no mínimo.** Menos que isso é anedota, não
  padrão — `distil_skill()` recusa.
- **Re-estudar a cada 10 vídeos do canal:** o padrão do canal
  muda; skill velha vira template (Y02).
- Skill reprovada = roteiro volta para revisão, como qualquer
  outro check — nunca "usar mesmo assim".
