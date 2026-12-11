# Handover — feature 004 (antes/depois da adoção de skills primary)

Última atualização: 2026-12-11. Branch: `main`.
Spec: `specs/004-top-primary-before-after/` (leia `spec.md`, seção *Clarifications*, sessão
2026-12-10, para todas as decisões abaixo).

## Onde paramos

- Fases 1–3 concluídas. Fase 4 implementada em 2026-12-11 (T024–T028, adaptada ao `--commits`):
  `scripts/14_extract_genealogies.py`, `src/dupskills/before_after/genealogies.py`, modo
  `selection="commits"` no adaptador e esquemas `before_after_versions`/`_observations`.
- Estágio 14 rodado em 2026-12-11 (qwen3, limiar 0,90): 2.027 versões em 1 h 33 min; sem o
  coodie (FR-007a), 1.586 versões e 321.720 observações. Saídas por projeto em
  `data/interim/before_after/omniccg/<slug>/0.9/`; log em `.../omniccg/run.log`. Um projeto
  terminado é pulado ao rodar de novo (`--rebuild` refaz).
- Análises exploratórias em `experiments/before_after_exploratory/` (README lá), com tabelas em
  `results/`. Todas usam janelas simétricas de k = nº de commits "antes" de cada lado (kms 253,
  vscode-sfdx-hardis 129, IHeartFiction 182):
  - genealogia só das linhagens nascidas em cada janela e testes de Fisher/CMH
    (`pattern_tests.py`): mais mudanças consistentes depois (CMH p = 0,0001 por mudança,
    0,002 por linhagem; dominado pelo kms, único significativo sozinho); evolution patterns
    sem diferença;
  - palavras-chave da skill nas mensagens de commit (`message_terms.py`): 23 commits com match.
    **O pesquisador rotulou todos os 23** (censo, não amostra; `data/manual/commit_review/
    revisao_humano.csv`, resumo em `message_human.py`). Esses rótulos são o resultado final:
    na janela simétrica, 2 de 3 matches verdadeiros antes e 12 de 13 depois; juntando os 3
    projetos, 2 de 564 commits antes contra 12 de 564 depois (Fisher p = 0,012).
  - Regras de rótulo (decididas pelo pesquisador, 2026-12-11): conta como duplicação o commit
    que remove, refatora, copia ou detecta código-fonte duplicado; passos de CI, comandos em
    tempo de execução, itens de interface ou de documentação duplicados não contam. Um squash
    de PR é um conjunto de vários commits: se um item é dedicado à duplicação (ex.:
    "refactor(pipeline): reuse the merge date sort helper instead of duplicating it"), a
    duplicação conta como propósito principal. 8 rótulos da planilha foram ajustados a essas
    regras após confirmação (coluna `correction`).
  - A checagem pelo Claude (`message_agent.py`, `claude -p`, prompt
    `config/prompts/commit_labeling_v1.md`) fica só como nota: concorda em 21 de 23 sobre ser
    duplicação (kappa 0,75) e em 7 de 23 sobre propósito principal (kappa 0,05), porque o
    Claude não usou a regra do squash.
  - Os 1.563 commits sem match não foram lidos (limite da busca por palavras-chave).
  - Nas mensagens o "depois" pula o commit de adoção (posições 1…k); na genealogia ele entra
    (0…k−1), mas não tem eventos, então os dois lados têm k−1 mudanças observáveis.
  - As contagens de commits do `adoption.csv` (estágio 12) diferem das da análise (12b/14) de
    propósito: a seleção ignora merges e o commit de adoção e conta até o corte; a análise usa
    só intervalos completos de 30 dias, com merges, como o OmniCCG.
- Pacote de replicação do estágio 14 (`pack_stage14.py`):
  `data/processed/before_after/stage14_omniccg_0.90.tar.xz` com proveniência, configurações,
  logs, pares do MeClonDe por commit e XML do OmniCCG dos 3 projetos; o `.meta.json` traz o
  SHA-256 de cada arquivo. Sem os clones, os snapshots de código e o cache de vetores.

## Decisões tomadas (não reabrir sem o pesquisador)

1. **Regra do tempo de vida** (2026-11-24): a história antes da adoção ≥ idade da skill
   (corte 2026-11-24), ≥ 1 intervalo completo de 30 dias por janela e ≥ 10 commits por janela.
   Uma tentativa de trocar por "100 commits" foi desfeita a pedido do pesquisador.
2. **Só 3 projetos** seguem no estudo. Passaram 4 em 2026-12-10, sem relaxar regras; em
   2026-12-11 o pesquisador removeu `scylladb/coodie` pela regra nova FR-007a (commits em todo
   intervalo de 30 dias da janela "antes"). O coodie tinha 3 commits em 2022, nada até
   21/02/2026, quando começou uma reescrita, e adotou a skill 3 dias depois; o "antes" dele eram
   esses 3 dias. Intervalos "antes" com commits: kms 5/5, vscode-sfdx-hardis 6/6,
   IHeartFiction 6/6, coodie 1/9. A regra foi aplicada ao snapshot sem reclonar os outros 64
   candidatos (ela é a última regra, então só afeta quem passou em todas as anteriores);
   `require_active_before_intervals: false` reproduz a seleção de 2026-12-10.

   | # | Projeto | Linguagem | Antes | Depois | Total |
   |---|---|---|---|---|---|
   | 1 | Cosmian/kms | Rust (`rs`) | 253 | 440 | 693 |
   | 2 | hardisgroupcom/vscode-sfdx-hardis | TypeScript (`ts`) | 129 | 230 | 359 |
   | 3 | SheepReaper/IHeartFiction | C# (`cs`) | 182 | 352 | 534 |
   | ~~4~~ | ~~scylladb/coodie~~ (removido, FR-007a) | Python (`py`) | 63 | 378 | 441 |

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
`selection_summary.json`, `window_commits.csv` (os 1.586 commits) e `commits/<owner>__<name>.txt`
(uma lista `--commits` por projeto; o cabeçalho `#` traz o comando de uso). Desde 2026-12-11
também o `data/processed/before_after/versions.csv` do estágio 14 e cópias xz de
`observations.jsonl` e `window_commit_messages.jsonl` (`*.jsonl.xz`; `xz -dk` restaura). Com
elas, as análises de `experiments/before_after_exploratory/` rodam sem refazer o estágio 14, e o
banco GitSkills (44 GB) não é necessário para continuar. Também o pacote
`stage14_omniccg_0.90.tar.xz` (acima) e os resultados da checagem pelo Claude.

## Montar outra máquina

1. Clonar este repositório e o OmniCCG (`git@github.com:denisousa/OmniCCG.git`, `main`).
2. `uv sync` nos dois; deixar o comando `omniccg` no PATH (ou ajustar
   `before_after.omniccg_bin`).
3. `cp config/config.example.yaml config/config.yaml` e ajustar caminhos.
4. Clonar só os 3 projetos (sem `--only` ele clona os 68, > 27 GB). `--rebuild` é necessário:
   o `clone_log.csv` versionado já os marca como `cloned`, e sem ele o script os pularia.

   ```sh
   uv run python scripts/11_clone_projects.py --rebuild \
     --only Cosmian/kms --only hardisgroupcom/vscode-sfdx-hardis \
     --only SheepReaper/IHeartFiction
   ```

5. Conferir: `uv run pytest -q` (259 passaram, 1 pulado, em 2026-12-11).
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
4. Fases 5–7: métricas, evolução, comparação e figuras (scripts 13, 15–19). O pesquisador
   começou a escrever o artigo com os resultados exploratórios (2026-12-11).
5. ~~Revisão manual dos rótulos dos commits~~ (feita pelo pesquisador em 2026-12-11).

## Pontos de atenção (já aceitos pelo pesquisador)

- Custo: 1.586 versões × 1 limiar (2.027 com o coodie).
- Limiar 0,90 não é calibrado; o MeClonDe não validou limiares para Rust e TypeScript.
- FR-007a foi proposta depois de olhar os dados (como a FR-007); reportar como ameaça.
- IHeartFiction: arquivos `.razor` não são divididos em métodos pelo MeClonDe (limitação).
- 15 commits tiveram erro de leitura de arquivos no estágio 14 (o OmniCCG seguiu); a contagem
  está só nos logs (`omniccg.log`, no pacote do estágio 14).
- Os testes estatísticos mostram associação no tempo, não causa (sem grupo de controle).
- Hashes completos nas listas: um force-push nos projetos faria commits virarem `not found`.
