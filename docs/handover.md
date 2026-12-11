# Handover — feature 004 (antes/depois da adoção de skills primary)

Última atualização: 2026-12-11. Branch: `main`.
Spec: `specs/004-top-primary-before-after/` (leia `spec.md`, seção *Clarifications*, sessão
2026-12-10, para todas as decisões abaixo).

## Onde paramos

- Fases 1–3 concluídas. Fase 4 implementada em 2026-12-11 (T024–T028, adaptada ao `--commits`):
  `scripts/14_extract_genealogies.py`, `src/dupskills/before_after/genealogies.py`, modo
  `selection="commits"` no adaptador e esquemas `before_after_versions`/`_observations`.
- Execução real do estágio 14 iniciada em 2026-12-11 (qwen3, limiar 0,90). Saídas por projeto em
  `data/interim/before_after/omniccg/<slug>/0.9/`; log em `.../omniccg/run.log`. Um projeto
  terminado é pulado ao rodar de novo (`--rebuild` refaz).

## Decisões tomadas (não reabrir sem o pesquisador)

1. **Regra do tempo de vida** (2026-11-24): a história antes da adoção ≥ idade da skill
   (corte 2026-11-24), ≥ 1 intervalo completo de 30 dias por janela e ≥ 10 commits por janela.
   Uma tentativa de trocar por "100 commits" foi desfeita a pedido do pesquisador.
2. **Só 4 projetos** passaram e o estudo segue com eles (nenhuma regra foi relaxada):

   | # | Projeto | Linguagem | Antes | Depois | Total |
   |---|---|---|---|---|---|
   | 1 | Cosmian/kms | Rust (`rs`) | 253 | 440 | 693 |
   | 2 | hardisgroupcom/vscode-sfdx-hardis | TypeScript (`ts`) | 129 | 230 | 359 |
   | 3 | SheepReaper/IHeartFiction | C# (`cs`) | 182 | 352 | 534 |
   | 4 | scylladb/coodie | Python (`py`) | 63 | 378 | 441 |

   O teste pareado entre projetos (FR-018) não roda: exige ≥ 5 projetos.
3. **Todos os commits** das janelas são analisados (não há mais amostragem de 30 dias). O
   OmniCCG recebe a lista explícita com `--commits` (OmniCCG spec 017, já no GitHub).
4. **Só a linguagem principal, só métodos.** IHeartFiction estava como JavaScript no GitSkills,
   mas é C#; a correção está em `config/before_after/language_overrides.csv`.
5. **Detector (2026-12-11, substitui `char-ngram-dice`)**: MeClonDe via OmniCCG, `ollama-cosine`
   com `qwen3-embedding:8b-q4_K_M` (Ollama local), métodos, código cru, ≥ 5 linhas, sem revisão,
   **limiar explícito 0,90**, sem rodadas de sensibilidade. Motivo: o pesquisador quer menos
   falsos positivos; no piloto o limiar calibrado 0,7441 punha 83–94% dos métodos em clones. Ver
   spec 004, *Clarifications*, sessão 2026-12-11.

## Arquivos versionados de `data/` (adicionados com `git add -f`)

Em `data/interim/before_after/`: `candidates.csv`, `clone_log.csv`, `adoption.csv`,
`selection_summary.json`, `window_commits.csv` (os 2.027 commits) e `commits/<owner>__<name>.txt`
(uma lista `--commits` por projeto; o cabeçalho `#` traz o comando de uso). Desde 2026-12-11
também o `data/processed/before_after/versions.csv` do estágio 14 e cópias xz de
`observations.jsonl` e `window_commit_messages.jsonl` (`*.jsonl.xz`; `xz -dk` restaura). Com
elas, as análises de `experiments/before_after_exploratory/` rodam sem refazer o estágio 14. Com eles, o banco
GitSkills (44 GB) não é necessário para continuar.

## Montar outra máquina

1. Clonar este repositório e o OmniCCG (`git@github.com:denisousa/OmniCCG.git`, `main`).
2. `uv sync` nos dois; deixar o comando `omniccg` no PATH (ou ajustar
   `before_after.omniccg_bin`).
3. `cp config/config.example.yaml config/config.yaml` e ajustar caminhos.
4. Clonar só os 4 projetos (sem `--only` ele clona os 68, > 27 GB). `--rebuild` é necessário:
   o `clone_log.csv` versionado já os marca como `cloned`, e sem ele o script os pularia.

   ```sh
   uv run python scripts/11_clone_projects.py --rebuild \
     --only Cosmian/kms --only hardisgroupcom/vscode-sfdx-hardis \
     --only SheepReaper/IHeartFiction --only scylladb/coodie
   ```

5. Conferir: `uv run pytest -q` (249 passaram, 1 pulado, em 2026-12-10).
6. Ollama com o modelo: `ollama pull qwen3-embedding:8b-q4_K_M` (digest `64b93349…`), servindo
   em `localhost:11434`. Nesta máquina (cota do home cheia): binário em `/scratch0/dsousa/ollama`,
   iniciado com `OLLAMA_MODELS=/scratch0/dsousa/ollama/models ollama serve`; cache do uv em
   `/scratch0/dsousa/.uv` (`UV_CACHE_DIR`, `UV_PYTHON_INSTALL_DIR`).
7. `GITHUB_TOKEN` em `.env` (o OmniCCG consulta a API do GitHub para o autor de cada commit e
   para se a consulta falhar).

## Próximos passos

1. ~~Conferir o fim do estágio 14~~ (feito em 2026-12-11: 2.027 versões `analyzed`, 360.164
   observações, 1 h 33 min).
2. ~~Atualizar a spec 004~~ (feito em 2026-12-11: `plan.md`, `data-model.md`, contratos e
   `research.md` R3, R4, R9 e R11). A FR-026 deixou de tratar a propagação tardia como limite
   inferior (decisão do pesquisador).
3. Redefinir a amostra de precisão (FR-013b, script 15): sem rodadas de sensibilidade, as faixas
   [0,4676, 0,598, 0,75] não se aplicam; amostrar os pares da rodada 0,90.
4. Fases 5–7: métricas, evolução, comparação e figuras (scripts 13, 15–19).

## Pontos de atenção (já aceitos pelo pesquisador)

- Custo: 2.027 versões × 1 limiar.
- Limiar 0,90 não é calibrado; o MeClonDe não validou limiares para Rust e TypeScript.
- `scylladb/coodie`: 8 dos 9 meses antes da adoção sem commits; janela "antes" = 63 commits.
- IHeartFiction: arquivos `.razor` não são divididos em métodos pelo MeClonDe (limitação).
- Hashes completos nas listas: um force-push nos projetos faria commits virarem `not found`.
