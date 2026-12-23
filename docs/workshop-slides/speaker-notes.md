# bc-harness Workshop: speaker notes

Notes for `deck.html` / `bc-harness-Workshop-slides.pdf`, by page of the PDF. The original deck is `bc-harness-Workshop.pptx` (28 slides); its slides 5 and 27 are split into two pages each here.

## 1. bc-harness Workshop (original slide 1)

Welcome. Everyone brings an idea: a toy project, or a change to the code they work on. By the end, you will have built it with the bc-harness, one phase at a time, reviewing each phase yourself.

## 2. How this session works (original slide 2)

Four steps. The idea is yours; the track tells you which commands to run; ralph builds; you review.

## 3. The bc-harness in five minutes (original slide 3)

Five minutes of ideas before the hands-on part.

## 4. An agent alone guesses — a harness puts rails around it (original slide 4)

Left alone on a vague request, a coding agent is fast but unreliable. The harness does not make the agent smarter; it changes the process around it: spec first, small phases, gates it runs itself, and your review.

## 5. What a harness adds to an AI chat (original slide 5, part 1 of 2)

A chat assistant can write the same code; what it does not give you is the process around the code. Six differences. Decisions live in files every session reads, not in a conversation that scrolls away. The production layers - the invisible stack - get an explicit decision, per project and per feature. ralph checks each phase itself: the suite, the named tests, an independent verifier.

## 6. What a harness adds to an AI chat (original slide 5, part 2 of 2)

(continued) Every phase starts a fresh session, so a long thread never drifts. The budget, discovered work and scope warnings come back to you as decisions. And every step leaves a log, a summary and a commit you can review or undo.

## 7. The invisible stack: most of the work is not the code (original slide 6)

After CEIA-UFG, IA Generativa no Desenvolvimento de Software, page 9. A prototype is a frontend and a backend, and there an AI assistant seems to do almost everything. Production needs ten more layers - authentication, deploy, CI/CD, security, rate limiting, cache, scale, observability, recovery. The report finds that writing code takes 11% of a developer's time (page 8) and places the other 89% in this invisible stack. A chat only covers the layers you think to ask about. The harness asks about all twelve: /init records a decision for each one for the whole project, in, deferred or n/a with a reason; since plugin 0.10.0 /plan checks each feature against them at the acceptance-criteria checkpoint; and the stories, tasks and a final system-verification phase build and test every layer kept in, checked by ralph's gates like any other task.

## 8. The stages — the harness writes and checks, you decide (original slide 7)

Blue boxes are what the harness does; amber is what only you can do. A gap found while building goes back to the spec and returns as a new phase.

## 9. How it is built — the plugin, ralph and your project's files (original slide 8)

Three places. In Claude Code, the plugin: four commands are routers that ask you, delegate and check the result on disk; eight subagents own the content — inspectors read, writers write; /init's steps interview you and write directly. A venv-guard hook keeps every session on the project's own Python. In a terminal, outside Claude Code, ralph.py splits the plan, starts a fresh claude -p session per phase and judges it with gates it runs itself; a red gate starts a fix cycle. Everything lands in your project as files: the spec, the context tree, the tooling from /prepare, ralph's working folder, and the code with one commit per phase. Nothing is hidden in a server: what the agents know is what is in those files.

## 10. Five pieces you will use (original slide 9)

Four slash commands inside Claude Code, and ralph, a Python script you start from a terminal. Since 0.16.0 /plan also offers 2-3 approaches with their trade-offs and asks for goals, non-goals and anti-goals; each task gets an Interfaces line with exact signatures, and PHASES.md lists the Global Constraints and Review Focus that ralph hands to its sessions and its reviewer. Since 0.17.0 the plugin also installs in Codex, where the commands are skills such as $bc-plan, and ralph.py can run its sessions with Codex (--engine codex). This workshop uses Claude Code.

## 11. ralph checks every phase with four gates (original slide 10)

A red gate starts a fix cycle: a new session gets the phase and the real failure, up to three attempts. G3 is new in 0.7: a second session reads the code and rules on every task. With --verify auto it runs whenever G0 to G2 are not enough on their own. G4 is new in 0.15: a reviewer session reads the phase's diff and reports problems by severity. By default it only reports them (--review warn); --review fix gives the critical and important ones one fix cycle.

## 12. Before the session (original slide 11)

Ideally participants did this before the day. Check it at the start.

## 13. Set up once, before the day (original slide 12)

Claude Code must be signed in, not just installed. Tracks B and C need git, and /ai-context refuses to run without a repository. After installing the plugin, restart Claude Code and type /bc-harness-py: to see the commands.

## 14. Three things to know before you start (original slide 13)

The ralph command: /prepare prints it at the end with the real paths, so participants rarely need to know where ralph.py lives. It lives in the installed plugin: ~/.claude/plugins/cache/coderivy/bc-harness-py/<version>/scripts/ralph.py. Safety: ralph's sessions run unattended with full permissions. Since 0.14.0 a real run on main or master stops before phase 1 and prints the git switch -c command to run first; --allow-main runs anyway.

## 15. Two windows: the CLI builds, Claude Desktop follows along (original slide 14)

Run the harness in the terminal, and keep a Claude Desktop session open beside it for the whole change. Before /init or /plan, ask it to read the code and draft the description, with criteria you can check and a small appetite. After every ralph --step, copy the terminal output into a file and ask it to check the log against the plan and the diff. When ralph stops at APPETITE or DISCOVERED WORK, ask it for the options before you answer. While ralph runs, it only reads: two agents editing one folder overwrite each other.

## 16. Pick your track (original slide 15)

Everyone picks one track now.

## 17. Three tracks — pick the one that matches your idea (original slide 16)

Track C is also where you go when you finish A or B early: your next feature on the project you just built or prepared.

## 18. The commands of each track, in order (original slide 17)

Every arrow is a go-ahead from you: each command stops for your review or answers.

## 19. Keep it small: set an appetite (original slide 18)

A phase takes from a few minutes to over half an hour of agent time. /init (at its last step) and /plan ask for an appetite; the plan is never written past it, and ralph stops and asks before the work outgrows it. The appetite counts phases and agent-minutes; since plugin 0.12.0 ralph reports the cost of each phase and of the plan so far in dollars and tokens, and --appetite-cost caps it.

## 20. The tracks, step by step (original slide 19)

One slide per track. Leave the slide of your track open while you work.

## 21. Track A — a new project from scratch (original slide 20)

Step 1: ralph commits only the files each phase changed, but .venv/ still goes in .gitignore so its files stay out of ralph's lists; ralph keeps its own .phases/ out by itself. Step 3: each /init run does the next step — stories, schema, phase plan; review each document. Step 4: CLAUDE.md holds the conventions every phase follows; Claude can draft it from .spec/init/. Keep the first interview short: say it is a prototype, name one stack you know.

## 22. Track B — a change to code that is not prepared (original slide 21)

Before the agents can change real code safely it needs documentation the agents can read (/ai-context) and a working, isolated environment with a trustworthy test command (/prepare). Use --adopt when the repo already has a hand-written CLAUDE.md or AGENTS.md. /prepare --check is a safe first look: it writes and runs nothing. Typical findings: scripts named like tests, formatter drift, .env files loaded automatically.

## 23. Track C — a change to prepared code (original slide 22)

Only the plan is new. Pass --plan to /prepare: without it, /prepare picks the project's /init plan first. Hand-written notes in generated docs survive /ai-context inside <manual> … </manual> blocks. Since 0.16.0 /plan also offers 2-3 approaches with their trade-offs and asks for goals, non-goals and anti-goals; each task gets an Interfaces line with exact signatures, and PHASES.md lists the Global Constraints and Review Focus that ralph hands to its sessions and its reviewer.

## 24. Every phase (original slide 23)

The routine everyone repeats, whatever the track.

## 25. Run, review, decide — every phase (original slide 24)

Review takes about five minutes for a small phase. Read the agent's summary as a lead, not as a result. Since 0.14.0 the agent writes a RALPH-RULING line for every decision the plan left open (what, why, what it costs if wrong); the final report lists them and .phases/rulings.md keeps them all. They never fail a phase: check them here. Since 0.15.0 the final report also lists the review findings of gate 4 (.phases/reviews.md keeps them); a reviewer can be wrong, so check each against the code.

## 26. When ralph stops (original slide 25)

Most stops are ralph asking you something, not a crash. Logs are in .phases/logs/<phase>.log, and the verifier's in .phases/logs/<phase>.verify-<n>.log. Not a stop: gate 2 PASSED, red only on tests that already failed before the run (the baseline, since 0.11.0); fix those in a change of their own. At APPETITE, a re-bet takes a new limit and the run goes on; it also works for the cost cap. On branch main (exit code 1): since 0.14.0 ralph refuses main and master; switch to a feature branch, or pass --allow-main. gate 4: NEEDS-FIXES (0.15.0) is not a stop with the default --review warn: the phase is accepted and the findings are reported.

## 27. Where to fix what you find (original slide 26)

The rule of thumb: fix the cause where the next phase will read it. A convention in CLAUDE.md reaches every later phase; a fix in one prompt does not.

## 28. Cheat sheet: the commands (original slide 27, part 1 of 2)

Commands are typed in Claude Code; ralph options go on the ralph command in its own terminal.

## 29. Cheat sheet: ralph options (original slide 27, part 2 of 2)

Commands are typed in Claude Code; ralph options go on the ralph command in its own terminal. --scope-check deny (plugin 0.13.0) blocks the agent's edits of protected files such as .env and CLAUDE.md while a phase runs, unless the phase names them; shell commands are not checked, so the scope-check warning after the phase still matters. --fix-model (0.14.0) runs only a phase's last attempt on another model, e.g. --model sonnet --fix-model opus; every fix cycle is also told what the earlier attempts tried. --review fix (0.15.0) sends gate 4's critical and important findings to one fix cycle; --final-review reviews the whole branch after the last phase. --engine codex (0.17.0) runs the sessions with Codex instead of Claude Code: cap the cost in tokens there, and note that --scope-check deny is refused.

## 30. Pick your track and start (original slide 28)

Everyone starts now. Track A types /bc-harness-py:init; track B starts with /ai-context on a branch; track C goes straight to /plan. Keep the guide's chapter for your track open.
