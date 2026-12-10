# Handover — feature 004 (antes/depois da adoção de skills primary)

Última atualização: 2026-12-10. Branch: `001-duplication-skills-genealogy`.
Spec: `specs/004-top-primary-before-after/` (leia `spec.md`, seção *Clarifications*, sessão
2026-12-10, para todas as decisões abaixo).

## Onde paramos

- Fases 1–3 da spec 004 concluídas (tasks T001–T023a). A seleção rodou nos dados reais.
- Estágio 12b gerou a lista de todos os commits que entram no experimento. **Próximo passo:
  fase 4, script 14 (T024–T028)**, que ainda não existe.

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
5. Detector: MeClonDe via OmniCCG, `char-ngram-dice`, métodos, código cru, ≥ 5 linhas, sem
   revisão. Limiares 0.598 (principal), 0.4676 e 0.75. Não precisa de Ollama.

## Arquivos versionados de `data/` (adicionados com `git add -f`)

Em `data/interim/before_after/`: `candidates.csv`, `clone_log.csv`, `adoption.csv`,
`selection_summary.json`, `window_commits.csv` (os 2.027 commits) e `commits/<owner>__<name>.txt`
(uma lista `--commits` por projeto; o cabeçalho `#` traz o comando de uso). Com eles, o banco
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

## Próximos passos

1. **Fase 4 (T024–T028)**: script 14 roda o OmniCCG por projeto × limiar com
   `--commits <lista>`; o adaptador (`src/dupskills/genealogy/`) ainda só aceita
   `since/until/every_days` e precisa do campo `commits` no `GenealogyRequest`. Gera
   `versions.csv` e `observations.jsonl`.
2. Atualizar trechos da spec 004 que ainda descrevem a amostragem de 30 dias:
   `data-model.md` ("Analyzed Version"), `contracts/genealogy-adapter-meclonde.md`
   (invocação) e `research.md` R9 (propagação tardia agora pode ser medida por commit).
3. Amostra de pares para rotulação manual da precisão (FR-013b, script 15).
4. Fases 5–7: métricas, evolução, comparação e figuras (scripts 13, 15–19).

## Pontos de atenção (já aceitos pelo pesquisador)

- Custo: ~2.027 versões × 3 limiares ≈ 6.000 detecções.
- `scylladb/coodie`: 8 dos 9 meses antes da adoção sem commits; janela "antes" = 63 commits.
- IHeartFiction: arquivos `.razor` não são divididos em métodos pelo MeClonDe (limitação).
- Hashes completos nas listas: um force-push nos projetos faria commits virarem `not found`.
