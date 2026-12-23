# bc-harness-py

> **Origem.** O bc-harness-py é um port independente em Python do
> [beer-and-code-harness](https://github.com/beerandcodeteam/beer-and-code-harness) (`bc-harness`), criado pela
> Beer and Code e publicado sob a licença MIT. A Coder Ivy fez este port e o mantém. Não é uma edição oficial:
> a Beer and Code não o mantém, não dá suporte a ele nem o endossa. Para dúvidas e bugs, abra uma issue
> [neste repositório](https://github.com/coderivy-ai/bc-harness-py/issues), não no original. A lista do que mudou em relação ao original está no
> [README em inglês](README.md).

Plugin de [Claude Code](https://claude.com/claude-code) com comandos, agentes e scripts para levar um projeto da ideia à implementação de forma estruturada: especificação formal, planejamento em fases e execução autônoma com validação mecânica — sem abrir mão do controle humano nos pontos de decisão.

O harness é **agnóstico de stack**: quem define linguagem, framework, comandos e convenções são os documentos do próprio projeto (`AGENTS.md`, `CLAUDE.md`, cadeia `.spec/`), nunca o harness.

## Visão geral do fluxo

```
 IDEIA                                             CÓDIGO
   │                                                 ▲
   ▼                                                 │
 /init:project-description  ──┐                      │
 /init:user-stories           │  cadeia init         │
 /init:database-schema        │  (.spec/init/)       │
 /init:project-phases       ──┘                      │
   │                                                 │
   │            /plan "<descrição da feature>"       │
   │            (.spec/features/<slug>/)             │
   ▼                                                 │
 project-phases.md  ou  PHASES.md ──► /prepare ──► scripts/ralph.py
                                      (ambiente,   (execução autônoma
                                       tooling,     com 4 gates)
                                       dry run)

 /ai-context ─► AGENTS.md + docs/agents/*  (documenta o código JÁ implementado;
                                            alimenta /plan e o ralph)
```

Três pipelines independentes que se encaixam:

1. **`/init`** — do zero ao plano de construção do projeto (descrição → user stories → schema → fases).
2. **`/plan`** — de uma descrição de feature a SPEC formal + plano faseado, pronto para execução.
3. **ralph** — executa qualquer documento de fases de forma autônoma, uma sessão nova de agente por fase, com gates mecânicos e um commit por fase concluída. O `/prepare` aponta para o `scripts/ralph.py`; o `scripts/ralph.sh` é o runner original em bash, ainda incluído.

Transversal a tudo: **`/ai-context`** mantém a árvore de contexto (`AGENTS.md`, `CLAUDE.md`, `docs/agents/*.md`) sincronizada com o código real.

Entre o planejamento e a execução: **`/prepare`** monta a metade do harness que é específica do projeto — ambiente, escopo de testes, test-runner, hook de formatação, bloco de convenções `<bc-harness-env>` — e faz o dry run do plano, para que os gates do ralph sejam confiáveis desde a fase 1.

### Duas janelas: o CLI constrói, o Claude Desktop acompanha

O harness roda no terminal: os comandos de barra no Claude Code (o CLI), e o ralph no seu próprio terminal. Ao lado deles, mantenha **uma sessão do Claude Desktop** (a aba Code) aberta na pasta do projeto durante toda a mudança. Ela nunca roda o harness; ela lê, explica e redige. A janela extra vale a pena por dois motivos. Ela fica aberta em todas as fases, então conhece a mudança inteira, enquanto cada sessão do ralph começa do zero. E ela não escreveu o código, então confere o trabalho sem aceitar o relatório do agente como verdade.

| Quando | Peça ao Claude Desktop | Depois, no terminal |
|---|---|---|
| Antes de `/init` ou `/plan` | *Leia o código e redija uma descrição de \<minha mudança\> para o /plan: o que muda, critérios de aceite que eu consiga conferir, o que fica de fora, um apetite pequeno.* | Cole o texto em `/plan "…"` ou na entrevista do `/init` |
| Quando `/init`, `/plan` ou `/prepare` faz uma pergunta | Cole a pergunta: *o que cada resposta significa para o plano?* | Responda |
| Depois de cada execução `--step` do ralph | Salve a saída do terminal num arquivo e peça: *confira este log contra o plano e o diff — a fase fez o que devia, os números batem, há algo a corrigir antes?* | Rode a próxima fase, ou corrija antes |
| Numa parada `APPETITE` ou `DISCOVERED WORK` | *o ralph parou aqui — quais são as minhas opções, e qual você recomenda?* | Responda ao prompt do ralph |

Enquanto o ralph roda, peça à sessão do Desktop apenas que **leia**: dois agentes editando a mesma pasta ao mesmo tempo sobrescrevem o trabalho um do outro. Deixe que ela edite arquivos ou faça commit só entre as fases, e só quando você pedir. Salve a saída do terminal em vez de depender de `.phases/logs/`. Os veredictos dos gates, a lista de arquivos e o relatório final aparecem só no terminal. O tutorial (`docs/meta-harness-Tutorial.docx`, capítulo 3) cobre essa rotina em mais detalhes.

## Compatibilidade com Codex

O manifesto portátil `plugin.json`, o marketplace em
`.agents/plugins/marketplace.json` e os skills em `skills/`
permitem usar o mesmo harness no Codex. Os comandos, agentes e hooks
originais do Claude Code permanecem disponíveis.

Consulte a seção [Codex compatibility](README.md#codex-compatibility)
para instalar, executar e conhecer as diferenças. Use os skills
`$bc-init`, `$bc-project-description`, `$bc-user-stories`,
`$bc-database-schema`, `$bc-project-phases`, `$bc-plan`,
`$bc-ai-context` e `$bc-prepare`.

O runner Python aceita `--engine codex` ou `--engine claude` (padrão).
O Codex informa tokens, não custo em dólares; use um limite em tokens.
Os parâmetros específicos do Claude `--strict-mcp`, `--mcp-config` e
`--scope-check deny` não são aceitos no Codex. Veja as demais diferenças no
[adaptador de workflows](docs/codex-workflows.md).

## Instalação

Este repositório é ao mesmo tempo um plugin de Claude Code (`.claude-plugin/plugin.json`, nome `bc-harness-py`) e o seu próprio marketplace (`.claude-plugin/marketplace.json`, nome `coderivy`). Antes, é preciso o Claude Code instalado e com login feito:

```
# Windows (PowerShell)
irm https://claude.ai/install.ps1 | iex
# macOS, Linux ou WSL
curl -fsSL https://claude.ai/install.sh | bash
# depois, em qualquer sistema
claude auth login
```

Depois instale o plugin uma vez por máquina, a partir deste repositório no GitHub:

```
claude plugin marketplace add coderivy-ai/bc-harness-py
claude plugin install bc-harness-py@coderivy
```

O repositório é privado: sua conta do GitHub precisa de acesso de leitura, e o git precisa estar autenticado no GitHub, porque o Claude Code o clona com git. É instalada a branch padrão, `main`. Reinicie o Claude Code em seguida e digite `/bc-harness-py:` para ver os comandos. `claude plugin list` mostra a versão instalada. Para receber uma versão nova, rode `claude plugin marketplace update coderivy`, depois `claude plugin update bc-harness-py@coderivy`, e reinicie: o primeiro comando só atualiza o catálogo; o segundo atualiza o plugin.

O plugin é copiado para `~/.claude/plugins/cache/coderivy/bc-harness-py/<versão>/`, onde fica o `scripts/ralph.py` (o `/prepare` mostra o comando exato do ralph para cada projeto). Cada versão ganha a própria pasta, então depois de uma atualização um comando do ralph salvo continua apontando para a antiga.

**Trocando o nome antigo do marketplace.** Até a 0.16.0 este marketplace se chamava `beer-and-code`, o mesmo nome do projeto original. Se você instalou o plugin nessa época, ou a partir de uma pasta local (uma cópia de `beer-and-code-harness-python`), remova essa instalação primeiro e depois adicione este repositório:

```
claude plugin uninstall bc-harness-py@beer-and-code
claude plugin marketplace remove beer-and-code
claude plugin marketplace add coderivy-ai/bc-harness-py
claude plugin install bc-harness-py@coderivy
claude plugin marketplace list
```

Se você também usa o harness original, veja antes de onde vem o `beer-and-code` com `claude plugin marketplace list`. Quando for `beerandcodeteam/beer-and-code-harness`, pule o segundo comando: os dois marketplaces agora podem ficar lado a lado.

O último comando deve mostrar o `coderivy` vindo de `coderivy-ai/bc-harness-py`, e o `claude plugin list` deve mostrar a versão 0.17.0 ou mais nova. Reinicie o Claude Code (ou rode `/reload-plugins`). Depois pegue o caminho do ralph na pasta da versão nova, ou rode o `/prepare` de novo: um comando do ralph salvo continua apontando para a versão antiga.

Para trabalhar no próprio plugin, clone este repositório e adicione o marketplace a partir do clone (`claude plugin marketplace add "<caminho do clone>"`): o plugin passa a ser carregado da pasta, e as edições valem depois de `/reload-plugins`.

Os comandos ficam disponíveis com namespace: `/bc-harness-py:init`, `/bc-harness-py:plan`, `/bc-harness-py:prepare`, etc. (nesta documentação, abreviados sem o namespace).

O ralph roda no seu próprio terminal, não dentro do Claude Code. O `/prepare` (e o `/plan`) mostram o comando do seu projeto: o `scripts/ralph.py` do plugin instalado, rodado com o Python do projeto. Ele não precisa de git (`--no-git`) e roda nativamente no Windows.

O `scripts/ralph.sh`, o runner original em bash, continua incluído ([sua seção](#scriptsralphsh--orquestrador-de-execução)); ele roda no repositório do projeto-alvo.

**Pré-requisitos do ralph.sh:**

- Engine Codex: `npm install -g @openai/codex` + `OPENAI_API_KEY`
- Engine Claude: `npm install -g @anthropic-ai/claude-code` + `ANTHROPIC_API_KEY`
- Raiz de um repositório git com árvore de trabalho **limpa**

## Comandos

### `/init` — roteador da cadeia init

Mostra o estado dos artefatos de `.spec/init/` (presente / ausente / desatualizado) e **invoca o próximo comando da cadeia** (um passo por execução — re-rode `/init` para avançar). Não escreve nada por conta própria; toda autoria vive no comando `init:*` invocado.

A cadeia, em ordem:

| # | Artefato | Comando | Insumos |
|---|---|---|---|
| 1 | `.spec/init/project-description.md` | `/init:project-description` | — (cabeça da cadeia) |
| 2 | `.spec/init/user-stories.md` | `/init:user-stories` | project-description |
| 3 | `.spec/init/database-schema.md` | `/init:database-schema` | description + stories |
| 4 | `.spec/init/project-phases.md` | `/init:project-phases` | description + stories + schema |
| — | `.spec/init/design/` | manual (opcional) | — |

Cada artefato gerado carrega na linha 3 um **stamp** dos insumos (`arquivo@sha256:<12 chars>`). Se um insumo mudar depois, o `/init` detecta e reporta o downstream como *stale* — re-rodar o comando correspondente é upsert-safe: ele entrevista só sobre os deltas e atualiza o stamp.

- **`/init:project-description`** — entrevista o desenvolvedor, descobre a stack e produz a descrição estruturada do projeto.
- **`/init:user-stories`** — deriva user stories estruturadas e testáveis da descrição.
- **`/init:database-schema`** — deriva um schema de banco sugerido em DBML.
- **`/init:project-phases`** — planeja a construção em fases numeradas, agent-ready, com tasks, acceptance criteria e feature tests. **É o input padrão do ralph.** Lê `.spec/init/design/` quando existir (refs de telas/componentes).

#### As 12 camadas de produção (Perfil Operacional)

Um protótipo é frontend mais backend; a produção exige também hospedagem, CI/CD, segurança, rate limiting, cache, escala, observabilidade e recuperação — a "pilha invisível", onde vive a maior parte do trabalho. A cadeia init carrega as doze com ids estáveis, para que nenhuma fique ao acaso:

`L01 Frontend` · `L02 APIs & backend logic` · `L03 Database & storage` · `L04 Authentication & permissions` · `L05 Hosting & deploy` · `L06 CI/CD & versioning` · `L07 Security` · `L08 Rate limiting` · `L09 Cache & CDN` · `L10 Load balancing & scale` · `L11 Observability: logs & errors` · `L12 Availability & recovery`

| Comando | Acrescenta | Self-check |
|---|---|---|
| `/init:project-description` | um **Perfil Operacional**: tier de implantação (`prototype` / `internal` / `public`, que propõe padrões), usuários, pico, disponibilidade, retenção, compliance, e uma decisão por camada — `in` (com meta), `deferred` (com o gatilho para rever) ou `n/a` (com o motivo) | 12 linhas, decisões válidas, sem motivo em branco; rate limiting, escala e recuperação quantificados quando `in`; Segurança nunca `n/a` |
| `/init:user-stories` | uma área **Operations & Quality** (e uma persona **Operator** quando o sistema precisa ser implantado, monitorado ou restaurado); stories marcadas `**Layers:** L08, L07` | toda camada `in` → ≥ 1 story |
| `/init:database-schema` | onde ficam os dados de cada camada (uma tabela, ou uma nota como "contadores de rate limit no Redis") | — |
| `/init:project-phases` | uma **fundação de operações** cedo, **prontidão para produção** no fim, e uma fase final de **verificação do sistema** que testa o sistema montado (jornadas entre as partes, teste de carga, drill de restauração, revisão das doze camadas); tasks marcadas `**Layers:**` | toda camada `in` → ≥ 1 task; o plano termina na fase de verificação |

Desde a 0.10.0 toda feature passa pela mesma verificação:

| Comando | Acrescenta | Self-check |
|---|---|---|
| `/plan` | as camadas que a feature toca (um endpoint novo → L07, L08, L11; dados novos armazenados → L03, L12), cada uma decidida no checkpoint dos ACs: pelo Perfil Operacional quando o `/init` escreveu um (uma camada `in` ganha um AC rascunhado a partir da meta), senão perguntada — **in nesta feature**, **agora não** ou **n/a**, com motivo. Os ACs de camada viram requisitos marcados `(L08)` no SPEC, com uma tabela **Production Layers**; o planner marca as tarefas (`**Layers**:` no PLAN, `Camadas:` no PHASES) | toda camada `in` → ≥ 1 requisito marcado e ≥ 1 tarefa; o `/plan` nunca edita o Perfil Operacional |

Desenho e justificativa: [`docs/plans/production-layers.md`](docs/plans/production-layers.md).

### `/plan` — pipeline de planejamento de feature

```
/plan "<descrição da feature ou caminho para arquivo de descrição>"
```

Produz, sob `.spec/features/<slug>/`:

| Artefato | Conteúdo |
|---|---|
| `SPEC.md` | Especificação formal em GEARS, com seções RIGID/FLEXIBLE, diagramas AS IS / TO BE e acceptance criteria binários |
| `PLAN.md` | Decomposição de tasks consciente da arquitetura, com fases de dependência, riscos e critérios de validação |
| `PHASES.md` | Visão do PLAN no formato que o ralph executa (`ralph.py`, `ralph.sh`) |
| `openapi.yaml` / `service.proto` / `asyncapi.yaml` | Contratos formais, quando a SPEC declara superfície de API (condicional) |

Características:

- **Sem issue tracker** — a descrição confirmada + ACs são a fonte de verdade. Nada de Jira.
- **Tier de complexidade** (`light` / `standard` / `complete`) classificado por sinais objetivos (nº de requisitos, multi-repo, contratos, mensageria); ajusta a profundidade da SPEC, a obrigatoriedade do clarifier e a emissão de contratos.
- **Checkpoints humanos** em cada etapa: confirmação do input normalizado, aprovação da SPEC, resolução de ambiguidades, confirmação da decomposição.
- **Clarifier em duas fases** — o agente analisa a SPEC e devolve perguntas priorizadas; o roteador as apresenta ao desenvolvedor e re-invoca o agente com as respostas, que atualiza a SPEC in-place.
- **Gate de arquitetura** — exige `AGENTS.md` / `docs/agents/` (ou avisa e marca `architecture_reference_status: missing`). Sem contexto de arquitetura o pipeline nunca planeja em silêncio.
- **Nunca escreve código de aplicação.** O fechamento aponta o handoff de execução:

```bash
/bc-harness-py:prepare --plan .spec/features/<slug>/PHASES.md
.venv/Scripts/python.exe "$HOME/.claude/plugins/cache/coderivy/bc-harness-py/<version>/scripts/ralph.py" --step --input .spec/features/<slug>/PHASES.md
```

### `/ai-context` — árvore de contexto canônica

```
/ai-context [path] [+id] [-id] [--adopt | --overwrite]
```

Gera ou atualiza 10 artefatos a partir do **código implementado** (nunca lê `.spec/`):

| Artefato | Conteúdo |
|---|---|
| `AGENTS.md` | 6 seções: comandos, convenções, regras comportamentais, setup, referências, índice de docs |
| `CLAUDE.md` | Redirect ≤ 400 bytes para AGENTS.md |
| `docs/agents/project_overview.md` | Propósito, consumidores, fluxo macro |
| `docs/agents/architecture.md` | Estilo, layout, responsabilidades por camada |
| `docs/agents/tech_stack.md` | Linguagem, framework, runtime, tooling de teste |
| `docs/agents/coding_guidelines.md` | ≥ 3 padrões observados + enforcement |
| `docs/agents/domain_rules.md` | Regras de negócio como implementadas |
| `docs/agents/api_contracts.md` | Endpoints, payloads, formatos de mensagem |
| `docs/agents/data_model.md` | Entidades, storage, migrations |
| `docs/agents/dependencies.md` | Serviços externos, libs internas, infra compartilhada |

Regras centrais:

- **Idempotente** — upsert seguro; re-rodar atualiza só o que sofreu drift.
- **Documenta a realidade (AS IS)** — código, manifests, CI e configs são as únicas fontes; nunca inventa, nunca prescreve.
- **Contrato de ownership** — todo arquivo gerado carrega banner na linha 3. Arquivo sem banner (escrito à mão) nunca é sobrescrito; `--adopt` incorpora as regras concretas dele à árvore gerada e assume a posse.
- **Edições à mão nunca se perdem em silêncio** (desde 0.6.2) — o banner carimba um hash do texto gerado (`sha256:<12 hex>`). Um arquivo gerado editado à mão deixa de bater com ele e é pulado (`skipped (edited)`) com o diff das edições; rode de novo com `--adopt` para incorporá-las (fatos que o código confirma entram no texto gerado; o resto fica verbatim num bloco `<manual>`; contradições são reportadas) ou com `--overwrite` para descartá-las. Arquivos gerados por ≤ 0.6.1 não têm carimbo: a primeira execução os pula como `skipped (unstamped)` até você escolher `--adopt` ou `--overwrite` uma vez.
- **Blocos `<manual>`** — envolva suas notas em `<manual>` … `</manual>` (cada tag sozinha na linha) em qualquer ponto de um arquivo gerado: ficam verbatim, sob o mesmo heading em que foram escritas, em todos os modos, e nunca são usadas como evidência.
- **Preserva blocos de terceiros** — regiões `<tag>...</tag>` escritas por outras ferramentas são re-anexadas verbatim ao fim do arquivo na regeneração (todos os 10 arquivos).
- Filtros `+id` / `-id` geram só um subconjunto (ex.: `/ai-context +AGENTS +architecture`).

### `/prepare` — harness por projeto (estágio 2)

```
/prepare [path] [--check] [--plan <arquivo>]
```

Os documentos de `/init`, `/plan` e `/ai-context` dizem ao ralph *o que* construir. O `/prepare` monta o que diz a ele *como rodar neste repositório* — o estágio que o guia de processo, sem ele, deixa para o desenvolvedor:

| Passo | O que acontece |
|---|---|
| Auditoria | `prepare-inspector` roda um catálogo de 15 checagens (read-only): arquivo de convenções, ambiente, comando de instalação, o comando exato do gate 2, **coleta de testes**, risco de teste "ao vivo", drift de formatação, pre-commit, exposição de segredos, superfície de efeitos colaterais, estado do git, test-runner, hook de formatação, headings do plano de fases, runners |
| Checkpoint | uma pergunta: quais grupos de correção aplicar — *Harness tooling*, *Environment block*, *Test scope*, *Create environment* — cada um mostrando exatamente o que toca ou executa |
| Escrita | `prepare-writer` escreve `.claude/agents/test-runner.md`, `.claude/hooks/bc-format-edited.sh`, faz merge em `.claude/settings.json`, escreve o bloco `<bc-harness-env>` em `AGENTS.md`/`CLAUDE.md`, ajusta `testpaths` |
| Verificação | o hook compila e é no-op fora do escopo, settings válido, bloco presente uma única vez, **coleta limpa**, **dry run** do plano com `ralph.py --dry-run` |
| Veredito | `READY` / `READY WITH WARNINGS` / `NOT READY`, as ações manuais restantes e o comando exato do ralph a rodar em seguida |

Regras centrais:

- **Nunca toca código da aplicação.** Drift de formatação (ex.: arquivos indentados com espaços enquanto o formatter está configurado com tabs) é reportado como um commit manual só de formatação — o hook de edição formata apenas arquivos dentro dos diretórios de código/testes, para que uma mudança de uma linha nunca vire um diff do arquivo inteiro.
- **Conecta as ferramentas do próprio projeto, nunca novas.** Sem formatter configurado → o hook não formata nada.
- **Sem efeitos colaterais.** Nunca roda a suite de testes, scripts ou código da aplicação; a coleta de testes e o dry run são as únicas execuções além dos comandos de ambiente que você aprovar. `--check` não roda nem escreve nada.
- **Convive com o `/ai-context`.** O bloco `<bc-harness-env>` é um bloco de marcador estrangeiro: o `/ai-context` o re-anexa verbatim na regeneração.
- **Idempotente** — arquivos gerados levam o marcador `Generated by /prepare`; os escritos à mão nunca são sobrescritos; `.claude/settings.json` recebe merge, nunca é substituído.

Ordem típica em um código existente: `/ai-context` → `/prepare` → `/plan "<feature>"` → `/prepare` de novo (valida e faz o dry run do novo `PHASES.md`) → ralph.

## `scripts/ralph.sh` — orquestrador de execução

> O runner original do Beer and Code, mantido por paridade e para projetos que já o usam. O `/prepare` e o `/plan` apontam para o [`scripts/ralph.py`](#scriptsralphpy--o-runner-para-o-qual-o-prepare-aponta), que roda os mesmos planos sem bash nem git e ganhou mais verificações desde então (gate 2b, baseline do gate 2, scope check, appetite, relatórios de custo). O `ralph.sh` mantém o painel ao vivo (`ralph-watch.sh`). Os dois podem rodar o Codex (o `ralph.py` desde a 0.17.0).

Lê um documento de fases, quebra pelo heading `## Phase N: <título>` e alimenta cada fase a uma sessão **nova** do Codex CLI ou Claude Code, sem interação humana, do início ao fim.

```bash
./scripts/ralph.sh [opções] [caminho-do-arquivo]
```

Sem argumento, resolve o input nesta ordem: `.spec/init/project-phases.md` → `.spec/project-phases.md` (layout pré-init, com aviso). Um `PHASES.md` de feature também é input válido.

### Invariantes

1. Cada fase **e** cada ciclo de correção roda em sessão nova, com prompt auto-contido. Nunca reutiliza sessão.
2. Zero perguntas — execução totalmente autônoma.
3. Fase só é "completa" quando passa pelos **4 gates mecânicos**, nunca pelo exit code do engine.
4. Limite de uso da API → espera o reset e re-executa a **mesma** fase, sem consumir ciclo de correção.
5. **Um commit por fase concluída** (`feat(phase-N): <título>`).

### Os 4 gates

| Gate | Pergunta | Como decide |
|---|---|---|
| 0 | O engine terminou de verdade? | claude: `is_error` no JSON de resultado; codex: exit code |
| 1 | A sessão escreveu código? | Assinatura da árvore antes/depois. **Sinal, não veredito** — fase já implementada faz o engine (corretamente) não escrever nada; o sinal alimenta a causa do ciclo de correção |
| 2 | A suite de testes passa? | Rodada **pelo ralph**, fora da sessão do agente — o agente não pode "mentir verde" |
| 3 | Cada task está de fato no código? | Sessão verificadora independente, read-only, que emite `TASK <n>: DONE/INCOMPLETE` por task. Roda em toda fase por default (`RALPH_VERIFY=always`); no engine claude usa modelo barato (`sonnet`) |

Qualquer gate vermelho → **ciclo de correção**: sessão nova recebe a fase inteira + a causa real da falha (nunca "os testes falharam" genérico). Default: 3 ciclos por fase.

Gates verdes com árvore limpa → fase já estava implementada em HEAD: marcada como feita, sem commit.

### Detecção do comando de teste (gate 2)

Primeira regra que resolver: `--test-cmd` → `RALPH_TEST_CMD` → detecção por manifest (`.venv` → `.venv/bin/python -m pytest -q` → `npm test` → `pytest -q` → `go test ./...` → `cargo test`) → nada resolvido = gate 2 pulado com aviso alto (gate 3 segura sozinho).

Projetos com `.venv`: a suite roda com o **interpretador do proprio projeto**, nunca com o `pytest` global do `PATH`. Um venv sem dependencias instaladas aborta no preflight: todo gate 2 falharia e queimaria ciclos de correcao a toa.

### Opções e variáveis

| Opção | Efeito |
|---|---|
| `--engine codex\|claude` | Engine de implementação (default: `codex`) |
| `--from N` | Começa na fase N (limpa o progresso das fases ≥ N) |
| `--keep-going` | Continua após fase falhar (cria commit `wip(phase-N)`; default: para) |
| `--max-cycles N` | Ciclos de correção por fase (default: 3) |
| `--test-cmd "<cmd>"` | Comando de teste do projeto (gate 2) |
| `--no-verify` | Desliga o gate 3 |
| `--dashboard` | Painel ao vivo no terminal (ver abaixo) |

| Variável | Efeito |
|---|---|
| `RALPH_TEST_CMD` | Comando de teste (gate 2) |
| `RALPH_VERIFY` | Gate 3: `always` (default) \| `auto` (economiza: só quando o gate 2 não basta) \| `off` |
| `RALPH_VERIFY_MODEL` | Modelo do verificador (default no claude: `sonnet`) |
| `RALPH_MAX_CYCLES` | Ciclos de correção por fase (default: 3) |
| `RALPH_MAX_LIMIT_WAITS` | Esperas consecutivas por limite de uso, por fase (default: 20) |
| `RALPH_LIMIT_WAIT_DEFAULT` | Fallback de espera em segundos (default: 1800) |
| `RALPH_LIMIT_BUFFER` | Segundos extras após o reset (default: 60) |

Durante cada sessão, o ralph exporta `RALPH_ENGINE`, `RALPH_PHASE_TITLE`, `RALPH_PHASE_NUM`, `RALPH_PHASE_TOTAL`, `RALPH_PHASE_ATTEMPT` e `RALPH_PHASE_MAX_ATTEMPTS` — úteis para hooks de notificação (ex.: n8n).

### Estado e progresso

Trabalho interno em `.phases/` (registrado em `.git/info/exclude`, sem tocar o `.gitignore` do projeto): fases quebradas, prompts, logs, manifest e `.progress`. O progresso sobrevive entre execuções, mas só vale para o **mesmo input** (stamp sha256) — documento de fases alterado zera o progresso.

Exit code: `0` = todas as fases verdes; `1` = alguma falhou ou abortou.

## `scripts/ralph-watch.sh` — painel ao vivo

O ralph publica o estado do run em `.phases/state/` **sempre**, com ou sem `--dashboard`. O `ralph-watch.sh` lê esse estado e desenha o painel:

```bash
./scripts/ralph.sh --engine claude --dashboard   # painel no próprio terminal
./scripts/ralph-watch.sh /caminho/do/repo        # painel de outro terminal
```

```
┌─────────────────── PROGRESSO ───────────────────┐ ┌──────────────── TRABALHO ATUAL ─────────────────┐
│ Fases  1/2      [███████████░░░░░░░░░░░░]  50%  │ │ Fase:      2 · Interface observável             │
│ Tasks  1/2      [███████████░░░░░░░░░░░░]  50%  │ │ Ciclo:     1/3    Gate: G2                      │
└─────────────────────────────────────────────────┘ └─────────────────────────────────────────────────┘
┌──────┬────────────────────────────────────────────┬────────────────┬───────────┬─────────────────────┐
│ F1   │ Preparação                                 │ ✓ Concluída    │ 1         │ G0 ✓ G1 ✓ G2 ✓ G3 ✓ │
│ F2   │ Interface observável                       │ ▶ Em execução  │ 1         │ G0 ✓ G1 ✓ G2 ⋯ G3 · │
│ T1   │   ↳ renderizar títulos longos              │ ✓ Concluída    │ –         │ –                   │
│ T2   │   ↳ cobrir falhas de rede com retry        │ ▶ Em execução  │ –         │ –                   │
└──────┴────────────────────────────────────────────┴────────────────┴───────────┴─────────────────────┘
```

### De onde vem o progresso por task

Uma fase é **uma** sessão de agente, então o ralph não teria como saber onde a sessão está — a menos que a sessão conte. No engine claude ela conta:

A sessão roda com `--output-format stream-json`, que emite eventos linha a linha **enquanto** trabalha. O ralph lê esse stream e reescreve o progresso em `.phases/state/live.tsv`, de quatro fontes, nesta ordem de precedência:

1. **Marcadores de texto** (fonte primária). O prompt manda o agente escrever, como linha isolada, `RALPH-TASK <n> START` antes de começar o item *n* e `RALPH-TASK <n> DONE` quando ele estiver pronto. É texto puro: **não depende de ferramenta nenhuma** — e isso é o que importa, porque em sessão headless (`claude -p`) as ferramentas de lista de tarefas simplesmente não existem, mesmo que o agente tente carregá-las com `ToolSearch`.
2. **Lista de tarefas do agente**, quando a sessão tiver uma (`TaskCreate`/`TaskUpdate` ou `TodoWrite`): as transições `in_progress`/`completed` viram progresso.
3. **Reserva observacional** — sem marcador e sem lista, o ralph deduz pelo que o agente edita. Um plano do `/plan` declara `Arquivos:` em cada item, e é esse casamento (caminho editado ↔ arquivo declarado pela task) que dá a granularidade; sem a declaração, cai no enunciado da task. Ao entrar numa task, as anteriores contam como concluídas — o agente trabalha em ordem, e nem toda task tem arquivo próprio.
4. **Sinal de vida**: assim que a sessão abre, a task 1 aparece em execução — nunca uma fase inteira parada em "Pendente".

No fim da fase, o **gate 3 tem a palavra final**: o veredito `TASK <n>: DONE/INCOMPLETE` do verificador sobrepõe marcador, lista e dedução. Uma task marcada como pronta que não está no código aparece como `! Incompleta`.

Ou seja: durante a fase o painel mostra a intenção do agente; ao fim da fase mostra a verdade verificada.

No engine **codex** não há stream equivalente — a granularidade fica por fase, e as tasks aparecem como pendentes até o veredito do gate 3.

### Planos grandes: topo fixo e tabela rolante

Com dezenas de tasks a tabela não cabe na tela. O painel então mantém **o topo fixo** (identificação, barras, trabalho atual) e faz a tabela de fases e tasks rolar dentro de uma janela do tamanho do terminal — com barra de rolagem na borda direita e um rodapé dizendo quanto ficou fora:

```
  ▲ 23 acima · ▼ 9 abaixo · seguindo a fase atual · ↑↓ PgUp/PgDn rolam · f segue a fase
```

A linha em execução — fase e task — fica **realçada de ponta a ponta**, para ser achada de relance na tabela cheia.

Por padrão a janela **segue a fase corrente**: mostra o bloco da fase inteiro quando ele cabe e centra a task em execução quando não cabe. As teclas abaixo assumem o controle a qualquer momento e valem também com `--dashboard`, com o painel embutido no ralph:

| Tecla | Efeito |
|---|---|
| `↑` `↓` ou `k` `j` | Rola uma linha |
| `PgUp` `PgDn`, `b` ou espaço | Rola uma página |
| `Home`/`g` e `End`/`G` | Primeira e última linha |
| `f` | Volta a seguir a fase corrente |
| `q` | Sai do painel (só no modo avulso; não interrompe o ralph) |

| Opção do watch | Efeito |
|---|---|
| `--once` | Desenha um frame e sai (útil em script/CI); dump completo, sem recorte |
| `--interval N` | Segundos entre frames (default: 1) |
| `--no-color` | Desliga ANSI |
| `--color` | Força ANSI mesmo sem terminal (teste, arquivo) |
| `RALPH_WATCH_COLS` | Fixa a largura, para terminal que não reporta |
| `RALPH_WATCH_LINES` | Fixa a altura; com `--once` também liga a janela rolante |

Com `--dashboard`, as linhas de log do ralph vão para `.phases/logs/ralph.log` (o painel é dono da tela) e o relatório final é impresso no terminal ao sair. Sem o `ralph-watch.sh` ao lado do `ralph.sh`, o `--dashboard` avisa e segue no modo de log — o `ralph.sh` continua sendo copiável sozinho para outro repositório.

### Contrato de formato do input

Validado no preflight:

- ≥ 1 heading `## Phase N: <título>`
- Nenhum heading `## Phase ...` fora desse formato (heading torto some silenciosamente do run — o preflight aborta antes de gastar tokens)
- Sub-fases em `### Phase N.M:` (não viram sessão própria)
- Qualquer outro `## ` encerra a captura da fase anterior

## `scripts/ralph.py` — o runner para o qual o `/prepare` aponta

O runner em Python: os mesmos planos, fases e gates 0–3 do `ralph.sh`, git opcional, nativo no Windows, rodado a partir do plugin instalado com a linha que o `/prepare` mostra. As notas abaixo descrevem o que cada versão acrescentou.

**Progresso ao vivo (0.5.0).** Desde a 0.5.0, o `ralph.py` mostra onde a fase está enquanto ela roda, em vez de ficar em silêncio até a sessão terminar. Ele usa o mesmo protocolo de progresso do `ralph.sh`: a sessão roda com `--output-format stream-json`, e o prompt manda o agente escrever `RALPH-TASK <n> START` antes do item *n* e `RALPH-TASK <n> DONE` quando o código e os testes dele estiverem prontos. O ralph imprime uma linha para cada um, com o título do item tirado do plano:

```
[12:41:44]   session started — the agent reads the conventions and sources first
[12:45:21]   ▶ Starting task 1/7: Vendor the normalizer, tokenizer and stopwords  (+3m 37s)
[12:46:29]     tests: 6 passed in 1.37s
[12:46:31]   ✔ Finished task 1/7: Vendor the normalizer, tokenizer and stopwords  (took 1m 10s, 6 edits)
```

- Um START sem DONE antes do próximo é fechado como `no DONE marker`; itens que o agente nunca anunciou são informados como tal, nunca fundidos em silêncio.
- Numa nova tentativa, o agente escreve `RALPH-FIX: <o quê>` antes de cada correção.
- As execuções de teste (subagente test-runner, ou `pytest` no shell) imprimem o resumo de aprovação/falha.
- `--progress tasks` (padrão) · `tools` (também cada edição e comando) · `off`.
- `.phases/logs/<fase>.log` guarda as linhas de progresso e a resposta final do agente — o que a coleta de trabalho descoberto, a detecção de limite de uso e o prompt de nova tentativa leem. O stream bruto de eventos vai para `<fase>.jsonl` ao lado.

Corrigido na 0.6.4:

- **O ciclo de correção sabe qual é a fase.** Cada nova tentativa é uma sessão nova, então o prompt dela agora é o prompt completo da fase (convenções, protocolo de tasks, a própria fase) sob um cabeçalho com a falha real — antes levava só a saída da falha.
- **Uma fase termina no próximo heading `## `**, como no `ralph.sh` e no contrato do `/plan`: um `## Open Questions` no fim e seus itens `- [ ]` não vazam mais para a última fase. Headings dentro de blocos de código cercados continuam parte da fase.
- **O progresso pertence a um plano.** `.phases/.progress` mantém o formato do `ralph.sh`, mas `.phases/.progress-plan` registra de quem ele é; trocar de plano guarda o progresso à parte (`.progress@<chave>`) e o restaura na volta — "Phase 1: Setup" de um plano de feature não é mais pulada porque o plano init terminou a sua. Edições que o ralph faz no plano durante o run (cortes, re-bets, no-gos) preservam o progresso.
- **O gate 0 lê o evento `result` da sessão**, como o `ralph.sh`: exit code 0 com resultado de erro, ou uma sessão que termina sem ele, agora reprova o gate.

Corrigido na 0.6.5:

- **`--test-cmd` é interpretado como num shell** (aspas agrupam palavras; barras invertidas do Windows sobrevivem) e o programa é resolvido pelo PATH/PATHEXT, então `--test-cmd "npm test"` funciona no Windows.
- **Runner de testes ausente para o run antes da fase 1**: quando o comando detectado é `<python> -m pytest` e o pytest não está instalado nesse interpretador, o ralph avisa e sai com 1 em vez de reprovar todo gate 2.
- **Timeout do engine** — uma sessão que passa de `--engine-timeout` minutos (padrão 120; `RALPH_ENGINE_TIMEOUT` em segundos) é encerrada com toda a árvore de processos e reprova o gate 0. **Ctrl+C** também encerra a sessão, registra o tempo gasto no ledger do apetite e sai com 130, deixando a fase pendente.
- **Um re-split no meio do run preserva logs e prompts** das fases concluídas (antes apagava `.phases/`).
- **Arquivos escritos pela execução dos testes** (`.coverage`, um sqlite) não contam mais como trabalho do agente: uma sessão que não mudou nada e ainda tem tasks `- [ ]` é recusada mesmo quando a suíte deixa arquivos para trás.
- **Sem commits vazios** — uma fase já implementada é marcada como concluída sem commit `feat:`.

Gate 3 no `ralph.py` (desde a 0.7.0) — uma sessão verificadora independente lê o código e dá a cada task `- [ ]`/`- [x]` um veredito `TASK <n>: DONE|INCOMPLETE`; qualquer INCOMPLETE ou veredito ausente inicia um ciclo de correção com os motivos do verificador.

| Opção | Efeito |
|---|---|
| `--verify auto` (padrão) | pula o verificador só numa primeira tentativa que escreveu código e passou numa suíte real; roda quando a sessão não escreveu nada, em todo ciclo de correção e quando não há comando de teste |
| `--verify always` / `off`, `--no-verify` | em toda tentativa / nunca (`RALPH_VERIFY`) |
| `--verify-model` | modelo do verificador, padrão `sonnet` (`RALPH_VERIFY_MODEL`) |
| `--verify-access shell` (padrão) | Read, Glob, Grep e um Bash/PowerShell pré-aprovado para checagens rápidas como um teste — sem pedidos de permissão; instruído, não impedido, a não alterar nada (`RALPH_VERIFY_ACCESS`) |
| `--verify-access read-only` | a sessão só tem Read, Glob e Grep — não consegue alterar nada |

Corrigido na 0.7.1: com git, o `ralph.py` registra `/.phases/` em `.git/info/exclude` (como o `ralph.sh`, sem tocar no `.gitignore` do projeto), então os commits por fase não incluem mais os arquivos de trabalho dele; um `.phases/` já commitado por um run anterior é avisado, com o `git rm -r --cached .phases` que o tira do controle.

Corrigido na 0.7.2:

- **O gate 3 lembra de falhas.** Uma fase que falhou num run anterior fica registrada em `.phases/.failed`; no run seguinte o verificador a confere mesmo quando o `--verify auto` pularia uma primeira tentativa limpa (o caso de uma fase que primeiro parou por um passo manual e depois foi implementada). O registro é apagado quando a fase passa.
- **O trabalho descoberto fica com o seu plano.** Cada item em `.phases/discovered.md` registra o plano (`· plan <caminho>`). Só os no-gos daquele plano são copiados para ele, e só os itens abertos dele são perguntados; os itens de outro plano ficam intactos. Itens anteriores à 0.7.2 não têm plano: continuam sendo perguntados enquanto abertos, mas não são mais copiados para nenhum plano.

Corrigido na 0.7.3: a linha de progresso de uma execução de testes, e o resultado do gate 2 informado ao verificador, agora mostram o resumo real do runner — a linha com a duração, como `1247 passed, 3 skipped in 186.6s` — em vez da última contagem citada em qualquer ponto da saída (uma frase do agente sobre "os 3 skipped" ganhava). Só uma contagem de failed ou error acima de 0 deixa a linha vermelha.

Corrigido na 0.7.4: quando o [c]hoose escreve uma solução no plano, a sessão que edita não pode mais mexer nas linhas `<!-- appetite -->`, `<!-- appetite-override -->` ou `<!-- no-go -->`. Se mexer mesmo assim (por exemplo, subir `phases=4` para `phases=5` depois de criar uma fase), o ralph devolve as linhas originais e avisa, de modo que um re-bet é sempre seu e fica registrado com o motivo. O relatório final agora relê o orçamento depois de uma mudança no plano e, quando o plano passa dele, avisa que a próxima execução para no appetite check.

Novo na 0.7.5 — custo e tokens. Toda sessão do Claude Code termina com um evento `result` que informa o custo (`total_cost_usd`, a preço de API; numa assinatura, é quanto o mesmo trabalho custaria pela API) e o uso de tokens. O `ralph.py` agora usa esse relatório, que antes descartava:

```
[19:33:54]   engine finished (+6m 52s, 27 edits, $1.47)
[19:37:08] Phase 5: Contagem AC 8 … — COMPLETE (10m 8s, $1.47)
[19:37:09] Cost: $1.47 at API prices · tokens 1.4M in (1.3M from cache) · 25k out · $6.12 on this plan so far
```

- **Por sessão:** a linha `engine finished` mostra o custo da sessão.
- **Por fase:** as linhas COMPLETE, FAILED e STOPPED mostram o custo da fase, somando todas as tentativas e o verificador do gate 3.
- **Por execução:** o relatório final mostra o custo e os tokens da execução, e o total do plano até agora.
- **Guardado entre execuções:** o ledger do apetite (`.phases/appetite.json`) registra o `cost_usd` e os `tokens` (`input`, `cache_write`, `cache_read`, `output`) de cada fase, ao lado do tempo de agente.
- **Sessões do `[c]hoose`** agora rodam com `--output-format json`, então o custo delas também entra no total da execução.

Uma sessão que não informa uso não mostra custo, e nada mais muda. O apetite continua em fases e agent-minutes; o custo é informado, não orçado.

Novo na 0.7.6 — scope check, um gate de aviso. Depois de cada fase, aprovada ou não, o `ralph.py` compara os arquivos que as sessões da fase mudaram com duas listas:

- **Arquivos protegidos**, que nenhuma fase deveria tocar: `.env` e `.env.*` (mas não `.env.example`, `.sample`, `.template`, `.dist`), `.claude/`, `.codex/`, `.agents/`, `.spec/` (exceto o plano em execução), `CLAUDE.md` e `AGENTS.md`. Acrescente os seus com uma linha no plano, fora das fases: `<!-- protected: migrations/ alembic.ini -->`; `<!-- protected: none -->` remove os padrões. Uma fase que cita um caminho protegido (o arquivo, ou uma pasta que o contém) pode mudá-lo.
- **As áreas que a fase cita**: os caminhos entre crases nas linhas `Files:` / `Arquivos:` / `Tests:` / `Testes:` / `Areas:` / `Áreas:`. O PHASES.md do `/plan` já os traz por tarefa; num plano do `/init`, acrescente `` · **Areas:** `src/pkg/search/`, `tests/search/` `` à linha Goal da fase. Um arquivo citado abre a pasta dele (arquivos vizinhos e testes ao lado entram no escopo); um caminho terminado em `/` é uma pasta; um arquivo na raiz abre só a si mesmo. Uma fase que não cita áreas é verificada só quanto aos protegidos.

```
[10:12:40]   scope check: WARNING — 2 file(s) this phase was not expected to change:
    ! .env  (protected)
    ! docs/notes.md  (outside the areas the phase names)
[10:12:40]   areas the phase names: src/app/main.py, tests/test_main.py
[10:12:40]   a warning, not a failure: review these changes before the next phase
```

O aviso nunca reprova uma fase: os gates 0–3 continuam decidindo. Ele é acrescentado ao log da fase (útil quando o Claude Desktop lê os logs) e repetido no relatório final. A nova seção `## Scope` do prompt informa à sessão as mesmas áreas e arquivos protegidos, e pede que ela diga o motivo quando precisar trabalhar fora delas. `--scope-check off` (ou `RALPH_SCOPE_CHECK=off`) desliga a verificação.

Novo na 0.7.7 — `--strict-mcp`, desligado por padrão. As sessões de implementação (e as do `[c]hoose`) normalmente carregam todos os servidores MCP que você configurou, nas configurações de usuário, nos plugins e no projeto, de modo que um agente construindo uma fase também alcança GitHub, um site de documentação ou um banco de dados por eles. `--strict-mcp` roda essas sessões com o `--strict-mcp-config` do Claude Code, e elas não carregam nenhum servidor MCP; acrescente `--mcp-config ARQUIVO` (repetível, implica `--strict-mcp`) para permitir só os servidores desse arquivo, por exemplo o `.mcp.json` do projeto. `RALPH_STRICT_MCP=1` equivale a `--strict-mcp`. As primeiras linhas da execução dizem qual vale:

```
[10:02:11] MCP: strict — implementation sessions load only the servers in .mcp.json
```

Um arquivo de `--mcp-config` que não existe para a execução antes de qualquer sessão. O verificador do gate 3 sempre rodou em modo estrito, independentemente desta opção. Skills, subagentes e hooks não são afetados.

Novo na 0.7.8 — `--model`. `--model opus` (ou `sonnet`, ou um id completo de modelo; `RALPH_MODEL` faz o mesmo) escolhe o modelo das sessões de implementação, dos ciclos de correção e das sessões do `[c]hoose`. Sem ele, usam o padrão do Claude Code, como antes. O verificador do gate 3 mantém seu `--verify-model` (padrão `sonnet`), então dá para, por exemplo, construir no Opus e verificar no Sonnet. As primeiras linhas da execução nomeiam os dois:

```
[10:02:11] Model: opus (implementation) · sonnet (gate 3 verifier)
```

A linha de custo da fase (0.7.5) mostra quanto a escolha custa. Um `RALPH_VERIFY_MODEL` vazio agora volta para `sonnet` em vez de passar um modelo vazio.

Novo na 0.8.0 — resumo das sessões. `python ralph.py --summary` lê os fluxos de eventos da última execução (`.phases/logs/*.jsonl`) e mostra o que cada sessão fez, fase por fase; `--summary 3` mostra só a fase 3. Não roda nenhuma sessão e não precisa de git. O mesmo texto vai para `.phases/summary.md`, de modo que uma sessão do Claude Desktop que acompanha a execução lê um arquivo só em vez dos logs brutos.

```
## Phase 5: Contagem AC 8 a partir dos atributos do produto

1 implementation and 0 verifier session(s) · 6m 51s · $1.47 · tokens 1.4M in (1.3M from cache) · 25k out

### Implementation session 1 · success · 6m 51s · 46 turns · $1.47

- Tasks: 1 started, 1 done
- Tools: 47 calls (27 Edit, 7 PowerShell, 6 Read, 5 Grep, 2 Agent); 27 edits, 7 shell commands
- Files edited (4): `examples/age_manual_steps.py`, `docs/verification.md`, …
- Test runs: 2 (0 red); last: 1309 passed, 3 skipped, 11 deselected in 192.30s from `test-runner subagent`
- Final reply: RALPH-TASK 1 DONE T11 is done. …
```

Para cada sessão: o resultado (`success` ou o erro), tempo, turnos e custo; as ferramentas usadas; os arquivos editados; as execuções de testes e o último resultado; os comandos de shell que falharam; as linhas RALPH-TASK, RALPH-FIX e RALPH-DISCOVERED; e o começo da resposta final. Uma sessão do verificador mostra os vereditos (`TASK 2: INCOMPLETE — b.txt is empty`) e é identificada pela tentativa que verificou.

O `.jsonl` era sobrescrito a cada tentativa, então um ciclo de correção apagava a sessão anterior. Agora cada sessão é acrescentada a ele depois de uma linha `{"type": "ralph_session", ...}`, e todas as tentativas ficam guardadas. Os logs cobrem só a última execução: o ralph limpa `.phases/logs/` quando uma execução começa, então com `--step` rode o resumo antes do próximo passo. O relatório final lembra o comando.

Novo na 0.9.0 — gate 2b, testes nomeados. Uma suíte verde não mostra que um teste pedido pelo plano nunca foi escrito: um teste que não existe não falha. Por isso, depois que o gate 2 passa, o `ralph.py` verifica se cada teste que a fase nomeia para uma tarefa pendente `- [ ]` existe:

- **Nomes:** cada `test_…` na linha `Feature tests:` / `Tests:` / `Testes:` da tarefa e nas linhas indentadas abaixo dela. Em Python, procura `def test_…(` nos arquivos de teste do projeto; em outras linguagens, o nome como palavra.
- **Arquivos:** cada arquivo de teste citado, como `tests/test_x.py::test_name` do `/plan`, precisa existir.

```
[11:20:04]   gate 2b FAILED — 1 of 5 test(s) the plan names do not exist:
    - test `test_version_listed` (task 1: Reject a duplicate version)
```

`--test-names fix` (o padrão) transforma a falta num ciclo de correção: o prompt da próxima tentativa lista os testes que faltam e pede que o agente os escreva com exatamente esses nomes, ou renomeie um teste que exista com outro nome. Se continuarem faltando depois das novas tentativas, a fase falha e fica pendente, como com uma suíte vermelha. `--test-names warn` informa a falta (também no log da fase e no relatório final) e segue para o gate 3; `off` desliga a verificação. `RALPH_TEST_NAMES` faz o mesmo. O prompt da fase agora pede que o agente nomeie cada teste exatamente como a fase lista, e o `/init:project-phases` escreve os nomes de teste entre crases.

A verificação é por nome exato: prova que o teste existe, não que ele verifica a coisa certa; isso continua com o gate 3 e a sua revisão. Tarefas já marcadas `[x]` e tarefas cortadas `[-]` não são verificadas.

Novo na 0.9.1 — instalação e documentação; o ralph.py não mudou. O plugin é instalado a partir deste repositório no GitHub (`claude plugin marketplace add coderivy-ai/bc-harness-py`), e a seção Instalação acima agora diz isso, com como instalar o Claude Code antes e onde fica o `ralph.py` depois da instalação. O tutorial meta-harness (`docs/meta-harness-Tutorial.docx`, capítulo 3) traz os mesmos passos. O número da versão mudou para que o `claude plugin list` distinga uma instalação a partir do repositório de uma cópia local mais antiga.

Novo na 0.10.0 — o `/plan` verifica toda feature contra as 12 camadas de produção. Até agora só o `/init` perguntava sobre elas, uma vez para o projeto inteiro; uma feature planejada depois podia criar um endpoint público sem ninguém decidir sobre rate limiting ou logs. Agora o `/plan` lista as camadas que a feature toca e decide cada uma no checkpoint dos critérios de aceitação, no mesmo lote de perguntas dos ACs e do apetite:

- **Com um Perfil Operacional** (projeto iniciado com `/init`): o perfil decide. Uma camada `in` ganha um AC rascunhado a partir da meta do perfil, por exemplo "o endpoint novo retorna 429 com `Retry-After` acima de 200 requisições por minuto por chave"; uma camada `deferred` ou `n/a` mostra o motivo do perfil.
- **Sem perfil** (código existente preparado com `/ai-context` e `/prepare`): o `/plan` pergunta, por camada tocada: in nesta feature, agora não, ou n/a, com motivo.

Cada camada mantida `in` vira um requisito do SPEC marcado com o id (`RNF-02 (L08)`), listado numa tabela **Production Layers**, e ao menos uma tarefa com `**Layers**:` (PLAN) e `Camadas:` (PHASES); o roteador verifica os dois em disco. O clarifier aponta um requisito que toca uma camada que a tabela deixou de fora. O `/plan` nunca edita o Perfil Operacional do projeto: uma decisão diferente para uma feature fica registrada só naquela feature.

Corrigido na 0.10.1: o `/plan` terminava mostrando `./ralph.sh …` e `python scripts/ralph.py …`, e nenhum dos dois existe num projeto: o ralph fica no plugin instalado. Agora ele mostra os dois próximos passos reais — `/bc-harness-py:prepare --plan <PHASES.md>` e depois o comando do ralph com o Python do projeto e o caminho absoluto do `ralph.py` no plugin instalado (a versão mais nova em cache). O `/prepare` agora também pega o `ralph.py` do plugin instalado primeiro: uma cópia dentro do projeto não acompanha as atualizações do plugin, então é só o último recurso, com aviso, e o `/prepare` a aponta para que você possa apagá-la.

Corrigido na 0.10.2: o comando do ralph que o `/plan` e o `/prepare` mostram agora é uma linha portável — barras normais, o caminho do plugin via `$HOME`, o Python do projeto como caminho relativo: `.venv/Scripts/python.exe "$HOME/.claude/plugins/cache/coderivy/bc-harness-py/<versão>/scripts/ralph.py" --step --input <PHASES.md>`. Roda sem mudanças no Git Bash, bash, zsh e PowerShell (a 0.10.1 mostrava caminhos do Windows com barra invertida, que o Git Bash não roda).

Novo na 0.11.0 — baseline do gate 2. Um teste que já falha antes de uma fase não é culpa dela, mas o gate 2 reprovava a fase mesmo assim e começava ciclos de correção que reescreviam testes sem relação dentro do commit da feature. Agora, antes da primeira fase de uma execução, o `ralph.py` roda a suíte uma vez e registra quais testes já falham:

```
[20:06:53] Gate 2 baseline: 2 test(s) already fail before phase 1. A phase fails only
[20:06:53] on new failures; these are reported, not fixed (fix them in a change of their own):
    - tests/examples/test_age_manual_steps.py::test_pending_table_matches_section_15
    ...
[20:17:51]   gate 2 PASSED — red only on 2 test(s) that already failed before this run (baseline); no new failures
```

- **Só falhas novas reprovam uma fase.** O prompt do ciclo de correção lista as novas para corrigir, e as antigas como fora da fase: deixar como estão, nunca editá-las para a suíte passar.
- **Testes corrigidos saem.** Uma fase que corrige uma falha antiga é informada (`N test(s) that failed before this run now pass`), e o baseline diminui; o relatório final lista os testes que continuam falhando.
- **Reaproveitado entre execuções `--step`.** O baseline fica em `.phases/baseline.json` com uma impressão digital do HEAD e do `git status`; uma execução seguinte o reaproveita enquanto nada mudou fora do ralph (sem git, é refeito a cada execução).
- **Só o que dá para nomear.** Lê as linhas de resumo `FAILED` / `ERROR` do pytest e confere que somam as contagens do resumo. Quando o ralph não consegue nomear todos os testes que falham (outro runner, um crash), não há baseline e qualquer suíte vermelha reprova a fase, como antes, com um aviso.
- `--baseline off` (ou `RALPH_BASELINE=off`) desliga.

Corrigido na 0.11.1, a partir da primeira execução `--step` real com o baseline:
- **O próximo comando existe.** O relatório final mostrava `python ralph.py --step` e `python ralph.py --summary`, mas nenhum projeto tem um `ralph.py`. Agora mostra o comando que roda o mesmo `ralph.py`, na forma portável que o `/plan` mostra: `.venv/Scripts/python.exe "$HOME/.claude/plugins/cache/coderivy/bc-harness-py/<versão>/scripts/ralph.py" --step --input <PHASES.md>`.
- **Um log salvo mantém o baseline.** A impressão digital agora é o conteúdo rastreado mais o `git status`, deixando de fora `.spec/` e `.phases/`. Salvar o log de uma fase em `.spec/logs/`, ou commitá-lo, não faz mais o próximo `--step` rodar a suíte inteira de novo; uma mudança no código ainda faz.
- **O commit de uma fase contém só os arquivos dela.** Arquivos que já estavam alterados ou fora do git antes da fase começar — um log salvo, edições suas — ficam fora do commit e são listados (`Left out of the commit — changed before this phase started`). Um arquivo que você editou e a fase também edita entra inteiro.

Corrigido na 0.11.2: quando o agente roda a suíte de testes como tarefa em segundo plano, o Claude Code retoma a sessão quando ela termina, e a sessão informa um segundo `result`. O custo dele é o total acumulado, mas os tokens cobrem só a parte retomada, então o relatório mostrava uma fração da contagem real (170k tokens de entrada numa fase de $2,87 que usou 4,7M). Agora o ralph soma os tokens e fica com o maior custo; o `--summary` também soma o tempo e os turnos. A retomada mostra `session resumed — a background task the agent started has finished` em vez de um segundo `session started`.

Novo na 0.12.0 — teto de custo. O appetite pode limitar quanto um plano custa, em dólares ou em tokens:

- **No plano:** `<!-- appetite: phases=4 agent-minutes=120 cost-usd=15 -->`, ou `tokens=20M` para um teto em tokens. Um re-bet pode mudá-lo.
- **Para um run:** `--appetite-cost 15` (ou `$15`) limita dólares a preços de API; `--appetite-cost 20M` (ou `800k`) limita tokens. `--appetite-cost-unit usd|tokens` diz a unidade explicitamente. A linha de comando vence o plano.
- **Tokens contam tudo:** entrada, escrita no cache, leitura do cache e saída — o mesmo total que o relatório mostra.
- **Como para:** como os outros sinais do appetite, antes de cada fase. Se o plano já gastou mais que o teto, ou a projeção (gasto + média das fases terminadas x fases restantes) passa dele, o ralph pede para cortar escopo, refazer a aposta ou parar (`--on-budget stop` para com código de saída 3). Uma fase que já está rodando nunca é interrompida.
- **Refazer a aposta e continuar:** num terminal, `[r]e-bet` pede o novo teto mostrando o gasto e a projeção (`New cost cap [$15.00; spent $9.65, projected $18.40]:`), registra no plano com o seu motivo, e o run continua. Um plano limitado só por custo pergunta só o custo. O re-bet também substitui `--appetite-cost` (ou `--appetite-minutes` / `--appetite-phases`) pelo resto daquele run, para a mesma pergunta não voltar.
- **Sem teto** nada é limitado. De todo modo, cada fase agora termina com quanto custou e quanto o plano custou até agora, sempre nas duas unidades:

```
[22:47:25]   cost: this phase $2.87 · tokens 4.7M in (4.6M from cache) · 36k out
[22:47:25]   cost: plan so far $9.65 · tokens 15.2M in (14.9M from cache) · 120k out · cap $15.00, $5.35 left
```

Novo na 0.13.0 — `--scope-check deny`. O scope check (0.7.6) avisa depois de uma fase; com `--scope-check deny` (ou `RALPH_SCOPE_CHECK=deny`) o ralph também **bloqueia** as edições do agente em arquivos protegidos enquanto a fase roda. Desligado por padrão: `warn`, como antes.

- **O que é bloqueado:** Edit, Write, MultiEdit e NotebookEdit de um arquivo protegido que a fase não nomeia — a mesma lista do aviso: `.env`, `.env.*` (modelos como `.env.example` são exceção), `.claude/`, `.spec/` (exceto o próprio plano), `CLAUDE.md`, `AGENTS.md`, mais as linhas `<!-- protected: ... -->` do plano. Uma fase que nomeia o caminho nas linhas Arquivos / Áreas pode alterá-lo.
- **Como:** cada sessão de implementação, ciclos de correção incluídos, começa com `--settings .phases/protect-settings.json`, um hook PreToolUse que roda `ralph.py --protect-hook`. O Claude Code o inicia diretamente, sem shell, então no Windows não precisa de Git Bash. Hooks rodam também com `--dangerously-skip-permissions`.
- **O que o agente vê:** o motivo (`.env` is a protected file … so the edit was blocked); ele continua na mesma sessão. Depois da fase o ralph lista o que bloqueou (`scope check: blocked 2 edit(s) of protected files`), também no log da fase.
- **Fora do alcance:** comandos de shell — um redirecionamento no `Bash` ainda pode escrever um arquivo protegido, e o aviso depois da fase continua listando. O verificador (não edita) e as sessões `[c]hoose` (editam o plano e sua spec, por desenho) não recebem o hook. Para limites que o agente não consegue contornar, rode o ralph num sandbox ou contêiner.

Novo na 0.17.0 — Codex. O plugin também instala no Codex, e `ralph.py --engine codex` (ou `RALPH_ENGINE=codex`) roda as fases com o Codex CLI; veja [Compatibilidade com Codex](#compatibilidade-com-codex). O Claude Code continua sendo o padrão, e seus comandos, agentes e hook não mudaram. Os oito skills em `skills/` são só para o Codex e ficam ocultos no Claude Code. Uma mudança pequena vale para toda execução: `.codex/` e `.agents/` agora são arquivos protegidos.

Mudou na 0.16.1 — autoria e nome do marketplace; o `ralph.py` não mudou. O marketplace agora se chama `coderivy` (era `beer-and-code`, o nome do marketplace do projeto original, então os dois não podiam ser instalados juntos): instale com `bc-harness-py@coderivy`, e veja [Instalação](#instalação) para trocar. Os manifestos indicam a Coder Ivy como autora, com este repositório como contato, e o README e a LICENSE dizem que este é um port independente do harness da Beer and Code. A pasta do plugin no cache muda junto com o nome, então pegue o comando do ralph de novo no `/prepare`. As instruções de atualização estavam erradas e foram corrigidas: uma versão nova precisa de `claude plugin marketplace update coderivy` **e** `claude plugin update bc-harness-py@coderivy`.

Novo na 0.16.0 — planos melhores. Adaptado das skills brainstorming e writing-plans do [superpowers](https://github.com/obra/superpowers) (MIT, Jesse Vincent).

- **Abordagens.** O primeiro checkpoint do `/plan` agora também mostra 2–3 formas de construir a feature, cada uma com seu custo-benefício, e recomenda uma; você escolhe. Ele rascunha **objetivos**, **não-objetivos** (o que a feature deliberadamente não faz) e **anti-objetivos** (o que a solução não pode virar) para você confirmar. O SPEC.md registra tudo em `## Approaches` (escolhida e rejeitadas, com o porquê) e `## Goals and non-goals`.
- **Não-objetivos viram no-gos.** Cada não-objetivo vira uma linha `<!-- no-go: … -->` no PHASES.md, então o ralph diz a toda sessão para nunca construí-lo, e o revisor do gate 4 aponta uma implementação dele.
- **Interfaces.** Toda tarefa de um plano standard ou complete — e do `/init:project-phases`, quando cria ou usa código de que outra tarefa depende — tem uma linha `Interfaces:`: o que ela **consome** (Consumes) e **produz** (Produces), com assinaturas exatas. Uma fase posterior roda numa sessão nova; é assim que ela sabe exatamente o que uma fase anterior construiu. O prompt do ralph torna a linha obrigatória (seguir, ou reportar um `RALPH-RULING`), e o gate 3 marca a tarefa como incompleta quando falta no código uma assinatura que ela produz.
- **Global Constraints e Review Focus.** O PLAN.md tem as duas seções, e o PHASES.md as leva acima da Phase 1: as regras que toda tarefa segue (os anti-objetivos, requisitos transversais e regras de arquitetura) e as 2–5 falhas mais prováveis que os testes não cobrem. O ralph as lê do cabeçalho do plano: as restrições vão para toda sessão de implementação, e restrições, foco de revisão e no-gos vão para o revisor do gate 4 — o que torna a revisão específica do projeto.
- **Autorrevisão do planner.** Antes de escrever, o planner confere a cobertura do spec (todo requisito tem tarefa), a consistência (todo Consumes bate com um Produces anterior ou com código verificado), os não-objetivos, a proporção (assinaturas, não código: um plano maior que o seu código é uma transcrição) e os placeholders, e reporta o que corrigiu. O `/plan` confere as novas seções e as linhas Interfaces no disco.

Novo na 0.15.0 — gate 4, uma revisão de código de cada fase. Adaptado do revisor de tarefas e das regras de receiving-code-review do [superpowers](https://github.com/obra/superpowers) (MIT, Jesse Vincent).

- **Gate 4.** Depois que os gates 2, 2b e 3 passam, uma sessão revisora lê `.phases/review/<fase>.diff` — os arquivos que a fase mudou e, com git, o diff deles (arquivos novos para o git aparecem inteiros) — mais o texto da fase e as decisões do agente, e julga a qualidade da mudança: correção que os testes não cobrem, erros engolidos, testes que não verificam nada, duplicação, excesso de construção, segurança, as convenções do projeto. Ela reporta uma linha por achado, `REVIEW: CRITICAL|IMPORTANT|MINOR <arquivo:linha> — <o quê> — <por quê>`, e um `REVIEW-VERDICT: APPROVED|NEEDS-FIXES`. Tem as ferramentas e o acesso do verificador (`--verify-access`) e um modelo próprio, `--review-model` (padrão `sonnet`). Um revisor que não dá veredito é repetido uma vez; depois disso a fase segue sem revisão. Uma fase que não mudou arquivo nenhum não é revisada.
- **`--review warn|fix|off`** (ou `RALPH_REVIEW`). `warn`, o padrão, reporta os achados e nunca reprova uma fase. `fix` manda os achados críticos e importantes para um ciclo de correção — que usa uma das três tentativas da fase — cujo prompt pede para verificar cada achado primeiro, corrigir os certos e rebater um errado com um `RALPH-RULING`; esse ciclo passa de novo pelos gates 2–3 e recebe uma nova revisão, e o que continuar aberto é reportado, sem novo ciclo. Achados menores só vão para o relatório. `off` desliga o gate.
- **Para onde vão os achados.** Ao vivo, depois do gate; em `.phases/reviews.md` (fase, plano, data; mantido entre execuções); e no relatório final em "Review findings". O custo da revisão entra no custo da fase e no apetite. O `--summary` mostra cada sessão revisora e seus achados.
- **`--final-review`** (ou `RALPH_FINAL_REVIEW=1`, precisa de git). Quando uma execução termina a última fase pendente do plano, mais uma revisão lê o branch inteiro desde `main`/`master` (`.phases/review/branch.diff`: commits, stat, diff) em busca do que nenhuma revisão de fase via — desvios entre fases, duplicação, lacunas — e lista o que deixou de julgar por falta de evidência. Os achados dela só são reportados: nada é corrigido automaticamente.

Novo na 0.14.0 — trilha de decisões, ciclos de correção com memória e proteção de branch. Ideias adaptadas do [superpowers](https://github.com/obra/superpowers) (MIT, Jesse Vincent); a análise está em `docs/plans/superpowers-comparison.md`.

- **Rulings (decisões).** Quando o agente se afasta do texto da fase (outro nome, assinatura, valor ou abordagem) ou decide algo que o plano deixa em aberto, ele escreve `RALPH-RULING: <decidido> — <por quê> — <custo se errado>` e segue. O ralph mostra cada uma ao vivo (`ruling: …`), guarda todas em `.phases/rulings.md` (fase, plano, data; mantido entre execuções) e lista as da execução no relatório final em "Rulings the agent made". Uma trilha, nunca um gate. O `--summary` mostra por sessão.
- **Ciclos de correção com memória.** O prompt de cada ciclo de correção agora lista todas as tentativas anteriores da fase — o gate em que falharam, suas linhas `RALPH-FIX` e `RALPH-RULING` — e pede para não repetir uma correção que já falhou. Também pede a causa raiz primeiro: reproduzir com o teste que falha, nomear a causa, uma mudança por vez, corrigir o código e não o teste.
- **`--fix-model MODELO`** (ou `RALPH_FIX_MODEL`): o modelo da **última** tentativa de uma fase (seu segundo ciclo de correção), por exemplo `--model sonnet --fix-model opus`. As tentativas anteriores mantêm o `--model`. Sem ele, toda tentativa usa o `--model`, como antes. A primeira linha da execução o mostra: `Model: sonnet (implementation) · opus (last fix attempt) · sonnet (gate 3 verifier)`.
- **Proteção de branch.** O ralph faz commit de cada fase no branch atual; em `main` ou `master` ele agora para antes da fase 1 e mostra o `git switch -c <nome-da-feature>` a rodar antes. `--allow-main` (ou `RALPH_ALLOW_MAIN=1`) roda mesmo assim; um `--dry-run` só avisa; `--no-git` não faz commits e não é verificado.
- **Testes primeiro.** O prompt da fase pede que os testes listados de cada item sejam escritos e rodados antes do código: um teste que passa antes de o código existir não testa nada.

O verificador recebe o resultado do gate 2, já que não roda a suíte; um verificador que falha ou não dá vereditos é repetido uma vez antes de reprovar o gate; o tempo dele conta no apetite. Logs: `.phases/logs/<fase>.verify-<n>.log`.

## Apetite — um orçamento opcional (`scripts/ralph.py`)

Emprestado do [Shape Up](https://basecamp.com/shapeup), da Basecamp: fixe o tempo, deixe o escopo variar. Um plano pode declarar quanto vale, e quando o trabalho passa disso, **quem decide o que cede é o desenvolvedor — nunca o loop**. O orçamento é **opcional**: sem a linha, ou com `<!-- appetite: none -->`, tudo roda exatamente como antes.

Uma linha, fora de todas as fases (`/plan` e `/init:project-phases` perguntam e escrevem — `none` é resposta válida):

```markdown
<!-- appetite: phases=10 agent-minutes=120 -->
```

O `ralph.py` verifica três sinais antes de cada fase:

| Sinal | Dispara quando |
|---|---|
| crescimento do plano | o plano tem mais fases **ativas** que `phases=` (fase com todas as tasks cortadas não conta) |
| consumo de tempo | os minutos de agente gastos, ou projetados (gasto + média por fase concluída × fases restantes), passam de `agent-minutes=` — só conta o tempo do engine, ciclos de correção incluídos, esperas por limite de uso excluídas (registro: `.phases/appetite.json`) |
| trabalho descoberto | uma sessão escreveu `RALPH-DISCOVERED: <o quê>` na resposta final — trabalho necessário fora da fase (lista: `.phases/discovered.md`) |

Então pergunta:

| Escolha | Efeito |
|---|---|
| martelar o escopo | escolher tasks para cortar; viram `- [-]` no plano (nem pendentes nem feitas; os agentes são instruídos a pulá-las) |
| reapostar | novos valores + um motivo obrigatório, anexados como `<!-- appetite-override: phases=12 reason="..." date=... -->` |
| no-go *(trabalho descoberto)* | registrado como `<!-- no-go: ... -->` e enviado em todo prompt seguinte, para não ser redescoberto |
| planejado *(trabalho descoberto)* | você já o incluiu no plano (via `/init` ou `/plan`) |
| escolher *(trabalho descoberto, desde a 0.6.0)* | uma sessão read-only do Claude propõe de 2 a 4 soluções (`plan` ou `no-go`); escolha uma ou escreva a sua. Uma solução `plan` é escrita numa fase pendente por uma segunda sessão que edita só o plano e os arquivos de spec; o item vira `[planned]` só se o plano realmente mudou, e as fases são re-divididas para o próximo prompt levar a nova task |
| parar | disjuntor: as fases restantes ficam pendentes |

Sem terminal para perguntar (runs em background, pipes), ou com `--on-budget stop`, o ralph para com **código de saída 3** e mostra o que editar; `--yes` nunca responde essa pergunta. `--on-budget ignore` reporta e continua. `--appetite-phases N` / `--appetite-minutes M` sobrepõem o plano para um run.

No planejamento vale a mesma regra: `/plan` e `/init:project-phases` nunca acrescentam uma fase além de `phases=` — pedem para martelar o escopo, registrar um no-go, dividir a feature ou reapostar.

## Agentes

Os comandos são **roteadores finos** — todo conhecimento de template vive nos agentes:

| Agente | Pipeline | Papel |
|---|---|---|
| `specifier` | `/plan` §5 | Descrição confirmada + ACs → SPEC.md formal (GEARS, RIGID/FLEXIBLE) |
| `clarifier` | `/plan` §6 | QA adversarial de requisitos: analisa ambiguidades, resolve com as respostas do dev |
| `planner` | `/plan` §7 | SPEC → PLAN.md + PHASES.md + contratos; read-only sobre o código |
| `ai-context-inspector` | `/ai-context` §3 | Varredura read-only do repo → digest estruturado |
| `ai-context-core` | `/ai-context` §4 | Digest → `AGENTS.md` + `CLAUDE.md` |
| `ai-context-docs` | `/ai-context` §4 | Digest → 8 arquivos `docs/agents/*.md` |
| `prepare-inspector` | `/prepare` §3 | Auditoria read-only de prontidão (15 checagens) → digest com uma correção por achado |
| `prepare-writer` | `/prepare` §6 | Digest + grupos aprovados → test-runner, hook de formatação, merge do settings, bloco `<bc-harness-env>`, `testpaths` |

Os dois writers de `/ai-context` rodam em paralelo (arquivos disjuntos, digest read-only).

## Estrutura do repositório

```
.claude-plugin/plugin.json     manifest do plugin
commands/
  init.md                      /init (roteador diagnóstico)
  init/                        /init:project-description, user-stories,
                               database-schema, project-phases
  plan.md                      /plan (roteador do pipeline de planejamento)
  ai-context.md                /ai-context (roteador da árvore de contexto)
  prepare.md                   /prepare (roteador do harness por projeto)
agents/                        specifier, clarifier, planner,
                               ai-context-{inspector,core,docs},
                               prepare-{inspector,writer}
scripts/
  ralph.sh                     orquestrador de execução por fases
  ralph-watch.sh               painel ao vivo do run (lê .phases/state/)
  test-ralph.sh                suite red/green do ralph com engine mock
  venv-guard.sh                hook PreToolUse: bloqueia o Python global quando há .venv
  test-venv-guard.sh           suite red/green do venv-guard.sh
  ralph.py                     loop de fases sem git obrigatório (nativo no Windows, apetite)
  test_ralph_py.py             suite red/green do ralph.py com claude falso
  check-init-drift.sh          guarda contra drift textual das regras
                               duplicadas nos comandos init
  check-shell.sh               bash -n + shellcheck em scripts/*.sh
docs/plans/                    planos de hardening internos do harness
```

## Desenvolvimento

```bash
scripts/test-ralph.sh        # suite do ralph.sh — binários fake `claude`/`codex`
                             # no PATH, zero rede, zero token; exit 0 = verde
scripts/test-ralph.sh <caso> # roda um caso específico
scripts/check-shell.sh       # bash -n em todos os scripts + shellcheck se disponível
scripts/test-venv-guard.sh   # suite do venv-guard.sh — .venv falso, zero rede; exit 0 = verde
python scripts/test_ralph_py.py  # suite do ralph.py — `claude` falso no PATH, zero rede, zero tokens
scripts/check-init-drift.sh  # âncoras verbatim das regras compartilhadas dos init:*
```

Sobre o `check-init-drift.sh`: os quatro `commands/init/*.md` **inlinam de propósito** as mesmas regras de entrevista, idioma, re-run e staleness — comandos de plugin precisam ser auto-contidos em runtime (executam dentro do projeto do desenvolvedor, onde a raiz do plugin não é alcançável via `@`-includes). O custo dessa duplicação é drift silencioso; o script torna o drift barulhento.

## Princípios de design

- **Roteadores finos, agentes donos do conteúdo** — comandos orquestram, verificam artefatos em disco e reportam; nunca autoram SPEC/PLAN/docs nem tooling.
- **Confie, mas verifique** — todo artefato entregue por agente é validado mecanicamente (existência, headings, contagens) pelo roteador.
- **Realidade ≠ intenção** — `/ai-context` documenta só o implementado; `.spec/` é invisível para ele. A cadeia `.spec/` documenta a intenção.
- **Sem escrita em git pelos comandos** — o desenvolvedor revisa com `git diff` e commita manualmente. O único que commita é o ralph, por design (um commit por fase validada).
- **Sem segredos** — `.env` nunca é lido; nomes de variáveis vêm de `.env.example`.
- **Staleness explícita, nunca bloqueante** — stamps sha256 detectam insumos desatualizados; a decisão é sempre do desenvolvedor.

## Licença

[MIT](LICENSE). O [beer-and-code-harness](https://github.com/beerandcodeteam/beer-and-code-harness) original é copyright (c) 2026 Beer and Code; o port em Python e as modificações posteriores são copyright (c) 2026 Coder Ivy.
