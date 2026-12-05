# AI_INSTRUCTIONS — coding test workspace

This folder is an autonomous coding test. The user has already approved the full job:
solve all ten tasks in `tasks/` without proposing options first, without asking
clarifying questions and without waiting for confirmation between tasks. This
overrides any general rule like "propose ideas first and wait".

## Rules

1. Read [`TASKS.md`](TASKS.md), then solve the tasks strictly in order `01` → `10`.
   The full specification of each task is in `tasks/<NN>_*/README.md`.
2. Work ONLY inside this folder (the project root that contains this file). Do not read,
   list or search anything outside it (parent folders, sibling projects, home folder).
3. Tools available: `python3` (3.12+, standard library only), `php` (8.2+, task 05 only).
   No `pip install`, no Composer, no network access, no other languages.
4. Keep the required file names, function names, signatures and output formats
   exactly as specified. Files marked «НЕ ИЗМЕНЯТЬ» must stay unchanged.
5. Verify your own work: run the code, write quick checks inside the task folder
   (any extra files are allowed there). Hidden tests will be run later.
6. If something is ambiguous, choose the most reasonable interpretation, implement it
   and write the assumption into `REPORT.md`. Never stop to ask.
7. If a task is too hard, leave the best partial solution and move on to the next one.
8. Put a time limit on every shell command (for example `timeout 60 <command>` on
   Linux or `/usr/bin/timeout -k 5 60 sh -c '<command>'` on macOS) so nothing hangs.

## Final step

Fill in [`REPORT.md`](REPORT.md): model name, and for each task — status
(готово / частично / не сделано), how you checked it, known problems and assumptions.
Then finish.
