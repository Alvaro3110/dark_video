# APRENDIZADO — caderno de aprendizado por projeto/canal

> v0.2.0 — 2026-12-04. Lição de Viccari ("salvar as correções na
> memória e nas skills") e de Leite ("cada feedback e correção é
> anotado num arquivo de aprendizado; o humano escolhe o que vira
> regra permanente"). Código em `stages/aprendizado.py`; CLI
> `aprendizado`. Candidato a guardrail **V18** (proposta — ver
> `.antigravity/GUARDRAILS.md`).

## 1. O que é

Um arquivo Markdown por projeto/canal (`aprendizado.md`, no diretório
do vídeo ou na raiz do canal) onde cada correção humana é registrada
com data e cena, e onde o humano promove correções a regras permanentes.
O pipeline lê o caderno na próxima execução e lista as regras ativas —
o próximo vídeo já nasce melhor, em vez de recomeçar do zero em gosto.

## 2. Formato

```markdown
# Aprendizado — canal Isabela

## Regras ativas
- [R1] Narração de abertura sempre termina com pergunta ao espectador.
  (promovida em 2026-12-04, da correção C2)
- [R2] O cabritinho só aparece na cena 4, nunca antes.

## Correções
### C1 — 2026-12-04 — cena 4
- O que estava errado: a legenda do cabritinho aparecia sobre a imagem do cavalo.
- O que mudou: narração re-gravada em 6 segmentos de 10 s, um por clipe.
- Status: promovida (R2)

### C2 — 2026-12-04 — cena 1
- O que estava errado: abertura sem gancho.
- O que mudou: abertura reescrita terminando com pergunta.
- Status: registrada
```

### 2.1 Regras

- Uma regra é uma frase imperativa, curta, verificável ("sempre…",
  "nunca…", "só…"). Regra vaga ("deixar mais bonito") não é regra —
  o humano reescreve até ficar verificável.
- Regras têm id estável (`R1`, `R2`, …) e a origem (correção que a
  gerou + data da promoção).
- **Só o humano promove.** O motor nunca promove uma correção sozinho,
  nunca inventa regra e nunca apaga regra. Correção descartada fica
  registrada com `Status: descartada` (com motivo), não some.

### 2.2 Correções

- Uma correção tem id (`C1`, `C2`, …), data, cena, "o que estava
  errado", "o que mudou" e status (`registrada`, `promovida (R#)` ou
  `descartada`).
- Registrar é barato e imediato: depois de assistir ao vídeo e apontar
  o problema, o humano (ou o agente, a mando do humano) anota. O
  caderno é a memória do canal — sem ele, cada vídeo recomeça do zero.

## 3. Como o pipeline usa

1. `plan` / `generate` / `render-manifest` aceitam `--aprendizado
   <aprendizado.md>`; sem o flag, o pipeline procura `aprendizado.md`
   no diretório de saída e, se existir, o lê.
2. As regras ativas são listadas no início do plano (e no terminal) —
   o humano confere se o plano as respeita antes de aprovar.
3. O motor **não aplica regras automaticamente** ao roteiro, ao
   storyboard ou aos prompts: as regras são gosto do canal, e gosto
   aplicado por máquina sem revisão vira template repetido (V05). O
   que o motor faz é **listar e lembrar**; quem aplica é o humano na
   revisão — ou o agente, explicitamente, quando o humano pedir.
4. A próxima execução do mesmo canal lê o mesmo arquivo: o caderno é
   por canal, não por vídeo. Um vídeo novo começa com as regras do
   canal já listadas.

## 4. CLI

```
aprendizado --notebook <aprendizado.md> --list
aprendizado --notebook <aprendizado.md> --add --scene 4 \
  --wrong "legenda do cabritinho sobre o cavalo" \
  --changed "narração re-gravada em 6 segmentos de 10 s"
aprendizado --notebook <aprendizado.md> --promote C1 --rule "O cabritinho só aparece na cena 4."
```

`--list` imprime regras ativas e correções pendentes. `--add` anexa
uma correção (id automático, data de hoje). `--promote` cria a regra
(a partir do texto dado pelo humano) e marca a correção como promovida.
Sem `--notebook`, o comando procura `aprendizado.md` no diretório
atual e, se não existir, cria um novo (vazio, com os títulos).

## 5. Candidato a V18

Proposta em `.antigravity/GUARDRAILS.md` (marcada como proposta, não
como regra ativa): toda correção humana de um vídeo é registrada no
caderno; correção só vira regra permanente por decisão humana
explícita; o pipeline lista as regras ativas na próxima execução.
Enquanto for proposta, o verifier não a cobra — mas o caderno já
funciona.
