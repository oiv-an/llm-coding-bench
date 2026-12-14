# AI_INSTRUCTIONS — maintainer notes for llm-coding-bench

Public repo: https://github.com/oiv-an/llm-coding-bench (branch `main`, gh account `oiv-an`).
Owner workflow: he runs a model in the workspace folder, then says "проверяй" + model name.

## Never

- Never open/point the tested model at this repository root: `eval/` contains hidden tests and
  reference solutions. Models work in git-ignored `workspaces/wsN/` (ws1, ws2, ws3 …), each opened
  by the owner as a SEPARATE project, so the agent is confined to that folder. Several wsN = several
  models in parallel. Old workspace `/Users/ivol/PO/MAC/SBER` was moved to `workspaces/ws1` (2026-12-02).
- Never commit `.bench.env`, `workspaces/`, editor folders, `__pycache__`, chat histories.

## Workspaces

- Create / reset: `bin/prepare.sh --ws N` (default ws1). Grade: `bin/grade.sh <label> --ws N`.
- Grade one workspace at a time (task 08 has 10 s limits; parallel grading can cause timeouts).

## "проверяй <model>" procedure

1. Ask/derive which workspace (ws number) if several are in use; read the model name from
   `workspaces/wsN/REPORT.md` if the owner did not give an exact one.
2. `bin/grade.sh <label> --ws N` (label: lowercase, Latin, e.g. `kimi-k3`, `glm-5.3`). Wrap in a timeout
   (~5 min). It archives, grades, updates README table + `results/LEADERBOARD.md`, renders a Retina PNG
   screenshot of the leaderboard to `results/LEADERBOARD.png` (`eval/grader/render_image.py --highlight <label>`),
   and resets workspace. Attach `--photo results/LEADERBOARD.png` when publishing `@ivol_devlog` posts.
3. Leak check: newest chat history in `workspaces/wsN/.ivol/tasks/*/api_conversation_history.json`
   must not mention `llm-coding-bench`, `eval/`, `SBER_EVAL`.
4. Remove any absolute paths from the new `results/*/workspace` (e.g. a model-created
   `CURRENT_TASK.md`) — `grep -rn "/Users/" results/<run>`.
5. `git add -A && git commit -m "Add results: <model>" && git push` — publishing new results is
   pre-approved by the owner (2026-11-26).
6. Report to the owner in Russian: weighted score, place, per-task weak spots from GRADE.md.

## Changing tasks or tests

Changing a task README or a test changes the benchmark: re-grade ALL archived runs
(`eval/grader/grade.py results/<run>/workspace --out results/<run>`), rerun the reference
selftest (copy `eval/reference/*` over a fresh workspace, `bin/grade.sh reference-selftest`),
and mention the change in README.
