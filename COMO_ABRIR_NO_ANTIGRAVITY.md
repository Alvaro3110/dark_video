# Como abrir no Antigravity

1. No Antigravity: **Open Folder** e escolha `dark-video-generator/`.
2. Leia `GEMINI.md` (resumo) e `.antigravity/HARNESS.md` antes de qualquer
   mudança. As specs em `specs/` são a fonte da verdade.
3. Para executar uma fase, copie o prompt de `.antigravity/prompts/fase-XX.md`
   e rode `/swarm` **só se a fase for ampla** (ver `.antigravity/SWARM.md`);
   fase pequena ou tarefa focada resolve com agente único.
4. Só avance de fase com `APROVADO FASE X` do humano (ver `docs/CHANGELOG.md`).
5. Para rodar o CLI fora do Antigravity, ver `README.md` (venv + `pip install -e .`).
