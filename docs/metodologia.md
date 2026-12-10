# Metodologia

Estado em 2026-11-25. Itens marcados com **[a definir]** ainda dependem de decisão da equipe.

## 1. Visão geral

1. Coleta e rotulagem das skills (feito)
2. Filtragem do conjunto primary (a fazer)
3. Análise preliminar de 21 skills, para definir as RQs (a iniciar)
4. Codificação qualitativa em rodadas, até a saturação (após definir as RQs)
5. Respostas às RQs: cerca de 2 no MSR Challenge e 4 em um artigo de journal (números preliminares)

## 2. Coleta e rotulagem (feito)

| Etapa | Procedimento | Resultado |
|---|---|---|
| População | GitSkills: um representante por conteúdo, arquivo `SKILL.md`, frontmatter válido | 3.797.117 registros → 1.877.981 representantes → 1.610.957 skills |
| Heurística | Termos de duplicação (`skill_terms_v1`) | 31.502 candidatas (9.238 fortes, 22.264 fracas) |
| Validação | Amostra de 380, estratificada por força, rotulada separadamente por humano e agente (`claude-opus-5-5`); em caso de discordância, vale o humano | 325 concordâncias; kappa 0,71 (pesos lineares); 13 primary |
| Erro do agente | Comparação com o rótulo final | Primary: 12 de 13 encontradas, sem falso positivo (precisão 100%, IC95 a partir de 0,76; recall 92%) |
| Rotulagem pelo agente | 3.112 das 31.122 candidatas restantes (10%) | 49 primary, 2.048 secondary, 1.015 not_relevant |

Rótulos (critérios em `docs/validation-guide.md`): `primary` (duplicação de código é o objetivo
principal), `secondary` (há instrução explícita, mas o foco é outro) e `not_relevant`.

**Conjunto atual: 62 primary** (13 validadas e 49 só pelo agente), em
`data/interim/all_62_primary/`. É um limite inferior: 28.009 candidatas continuam sem rótulo.
As saídas do script 7 foram atualizadas em 2026-12-10 e já listam as 62.

## 3. Filtragem do conjunto primary

| Regra | Procedimento |
|---|---|
| **Exclusividade** | Entram só skills 100% dedicadas à duplicação de código. |
| **Autossuficiência** | Skills que dependem de outras skills podem ser removidas. **[a definir]**: qualquer referência ou só quando o conteúdo essencial está em outra skill. |
| **Similaridade** | Um método fuzzy identifica skills muito semelhantes; de cada grupo, fica a que tem mais caracteres. **[a definir]**: método e limiar. |

Toda remoção deve registrar a skill, a regra e o motivo.

### Casos observados na análise breve de 20 skills

| Skill | Observação | Situação |
|---|---|---|
| 03 e 05 (`code-dedup`) | Mesma skill, adaptada a dois projetos; mesmo autor | Manter a 05 (6.366 caracteres contra 2.412) |
| 06 (`consistency-reviewer`) | Clean Code e duplicação; não exclusiva | Remover |
| 09 (`extract`) | Muito curta; remete a outra skill. Possível falso positivo | Candidata à remoção, por depender de outra skill |
| 01, 04 e 19 (`component-common-domain-detection`) | Variantes da mesma skill: 01 e 19 diferem só na descrição; 04 é cópia reempacotada | Manter uma; pela regra, a 04 (a maior). Confirmar, pois o texto extra dela é de proveniência |

**Atenção ao limiar:** 03 e 05 são variantes, mas a similaridade linha a linha entre elas é de só
0,25. Um limiar alto não as agruparia, então o método precisa ser calibrado com esses pares.

### Curadoria adotada (spec 005, script 8)

- **Exclusões manuais** (decisão do pesquisador, em `config/curation/manual_exclusions.csv`):
  09, 34 e 48 (`too_short`: só apontam para outro `SKILL.md`), 29 (`empty_sections`), 47 e 53
  (`non_english`).
- **Similaridade:** índice de Jaccard das palavras distintas do corpo (sem frontmatter). Limiar
  de 0,50, no intervalo natural dos dados: o par mais parecido abaixo dele tem 0,399 (03↔05) e
  o menos parecido acima, 0,639 (01↔04).
- **Representante de cada grupo:** a skill do repositório com mais estrelas, não a de mais
  caracteres. A 04 só é maior porque um catálogo acrescentou texto de embalagem.
- **Resultado:** o grupo {01, 04, 19} mantém a 01; a família `code-dedup` (03, 05, 27, 39) fica
  com as quatro. São 8 skills excluídas e **54 mantidas**, que alimentam a codificação (script 9)
  e o estudo de antes e depois (spec 004, scripts 10+).

## 4. Análise preliminar (antes do protocolo)

Objetivo: encontrar padrões nas skills e, a partir deles, definir as RQs. Nenhuma codificação
começa antes disso.

1. Selecionar 21 skills: 7 para Denis, 7 para Ítalo e 7 para Thiago.
   **[a definir]**: critério de seleção e se a filtragem da Seção 3 vem antes.
2. Cada pesquisador aponta padrões e possíveis temas de RQ.
3. A equipe consolida os temas e os envia aos demais pesquisadores para escolha.

**Critérios de uma boa RQ:** ter dados que a respondam e ser interessante para a comunidade de
clonagem de código (ex.: tipos de clone, detecção, refatoração).

**RQs candidatas:**

- Que tipos de clones as skills abordam?
- Quais são as principais técnicas usadas pelas skills?
- As skills trazem estratégias de refatoração e de reajuste? **[a definir]**: o que é "reajuste".

## 5. Protocolo de codificação (após definir as RQs)

1. **Extração:** planilha CSV com uma linha por skill e uma coluna por RQ. Cada trecho relevante
   vai para a coluna da sua RQ; o que não se relaciona a nenhuma RQ é ignorado.
2. **Codificação:** os trechos extraídos são transformados em códigos.
3. **Quantificação:** a frequência dos códigos é contabilizada a cada rodada.

Pela constituição do projeto, a codificação exige dois codificadores humanos independentes, cada um
em seu arquivo, com livro de códigos versionado; cada código cita a skill e o trecho. A concordância
é medida antes do consenso, que é armazenado à parte. **[a definir]**: como dividir as skills entre
os três pesquisadores mantendo dois por skill.

### Rodadas e saturação

- **Rodada:** um conjunto de skills. Plano: 10 na primeira e 5 em cada uma das seguintes
  (10, 5, 5, ...).
- **Saturação:** ocorre quando uma rodada não traz nenhum código novo. Enquanto surgirem códigos
  novos, há outra rodada.
- **Fonte das skills:** o Claude encontra novas skills primary para cada rodada, até a saturação.
  **[a definir]**: se as primeiras rodadas usam as 62 já encontradas e se as 21 da análise
  preliminar podem entrar.
- **Hipótese:** a saturação deve ocorrer dentro das skills já encontradas nos 10% rotulados (62).

## 6. Abertura da metodologia

A metodologia do estudo qualitativo será aberta: critérios, planilhas de extração, livro de
códigos, decisões por rodada e remoções devem ser publicados.

## 7. Ameaças à validade

- 49 das 62 primary têm só o rótulo do agente.
- Skills que não usam os termos da heurística ficam de fora.
- Skills da mesma família não são independentes; a filtragem reduz o problema, mas depende do limiar.
- Manter a skill com mais caracteres não garante que ela seja a original nem a mais completa.
- Com rodadas pequenas, uma rodada sem códigos novos pode ocorrer por acaso.
- As RQs surgem dos mesmos dados que as respondem; as 21 skills preliminares precisam ser identificadas.
