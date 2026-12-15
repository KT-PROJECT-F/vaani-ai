# Daily workflow

Follow these steps every day. They keep `dev` and `main` safe and make reviews fast.

**How to use the commands**

- Every command works in PowerShell (Windows) and Git Bash, unless the guide shows both.
- Run commands one line at a time. Windows PowerShell does not support `&&`.
- Replace text in angle brackets, including the brackets. `<your-branch>` becomes `feat/p1-voice-endpoint`.
- Lines that start with `#` are comments. You do not need to type them.

---

## 1. Before you start (one time only)

1. Tell Git who you are. Use the same email as your GitHub account.

   ```bash
   git config --global user.name "Your Name"
   git config --global user.email "you@example.com"
   ```

2. Tell Git to merge when you pull. Without this, `git pull origin dev` can stop with "Need to specify how to reconcile divergent branches".

   ```bash
   git config --global pull.rebase false
   ```

3. Clone the repo and switch to `dev`.

   ```bash
   git clone https://github.com/KT-PROJECT-F/vaani-ai.git
   cd vaani-ai
   git checkout dev
   ```

4. Set up the backend and frontend on your laptop. Follow "Quick start" in [README.md](../README.md).

---

## 2. Every morning

1. Open GitHub. Find the issue assigned to you on the Projects board. Read the acceptance criteria. Ask in standup if anything is unclear.

2. Get the latest `dev`.

   ```bash
   git checkout dev
   git pull origin dev
   ```

3. Create your branch from `dev`.

   ```bash
   git checkout -b <type>/<pair>-<short-topic>
   ```

**Branch naming rule:** `<type>/<pair>-<short-topic>`

- Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`
- Pairs: `p1` (voice), `p2` (agent), `p3` (backend), `p4` (frontend)
- Short topic: 2 to 4 words, lowercase, joined with `-`

Correct:

- `feat/p1-voice-endpoint`
- `fix/p3-booking-double-slot`
- `docs/p2-prompt-guide`

Wrong:

| Wrong | Why |
|---|---|
| `git checkout main` then `git checkout -b feat/p1-voice-endpoint` | Branched from `main`. Always branch from `dev`. |
| `feat/voice-endpoint` | No pair number. |
| `feat/p1 voice endpoint` | Spaces. Git rejects them. Use `-`. |

If you already have a branch for the issue, switch to it instead of creating a new one:

```bash
git checkout <your-branch>
git pull origin dev
```

---

## 3. While you work

1. Commit small and often. One commit = one logical change.

2. Run `git status` before every commit. Check the list of files.

   ```bash
   git status
   git add <file1> <file2>
   git commit -m "feat: add clarify node"
   ```

3. Never commit `.env`, `node_modules/` or `.venv/`. They are in `.gitignore`. If `git status` shows them, stop and ask the mentor.

4. Use conventional commit messages: `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`.

   | Good | Bad | Why bad |
   |---|---|---|
   | `feat: add booking slot check` | `changes` | Says nothing |
   | `fix: handle empty transcript` | `fixed bug` | No type, which bug? |
   | `test: add booking tool tests` | `feat: stuff + tests + fix login` | Many changes in one commit |
   | `docs: explain eval format` | `Update README.md` | No type (GitHub's default message) |

5. Keep your branch up to date with `dev` during the day. Do this at least once after lunch.

   ```bash
   # make sure you are on YOUR branch, not dev
   git status
   git pull origin dev
   ```

   If you see conflicts, go to [Common mistakes](#9-common-mistakes-and-how-to-fix-them).

---

## 4. Before you push

**Backend** (if you changed anything in `backend/` or `evals/`)

With `make` (Git Bash on Linux, macOS, or Windows with make installed):

```bash
make lint
make test
```

Without `make` (most Windows laptops). Activate your virtual environment first.

PowerShell:

```powershell
cd backend
.venv\Scripts\Activate.ps1
ruff check .
ruff format --check .
mypy app
pytest
cd ..
```

Git Bash:

```bash
cd backend
source .venv/Scripts/activate
ruff check .
ruff format --check .
mypy app
pytest
cd ..
```

If `ruff format --check .` fails, run `ruff format .` and commit the result.

**Frontend** (if you changed anything in `frontend/`)

```bash
cd frontend
npm run lint
npm run build
npm run test
cd ..
```

**Read your own diff.** Check for debug prints, commented-out code, secrets and files you did not mean to change.

```bash
git diff dev
```

Press `q` to exit the diff view.

---

## 5. Open the pull request

1. Push your branch.

   ```bash
   git push -u origin <your-branch>
   ```

2. Open the link Git prints, or go to the repo on GitHub and click "Compare & pull request".

3. Check the base branch. It must be `dev` (the default). Never `main`.

4. Fill every part of the PR template. Write `Closes #<issue-number>` so the issue closes when the PR merges.

5. One task per PR. Try to stay under 400 changed lines. Big PRs get slow, weak reviews.

---

## 6. After you open the PR

1. **CI runs automatically.** You see the checks at the bottom of the PR.

   | Check | What it runs | Required to merge? |
   |---|---|---|
   | `backend` | ruff, mypy, database migrations, pytest | Yes |
   | `frontend` | npm lint, npm build, npm test | Yes |
   | `evals` | Extraction eval suite (after `backend`) | No, but agent changes must not lower the score |

2. **If a check is red,** click "Details" next to it. Open the step with the red X. Scroll to the first error, not the last line. Fix it locally, commit, push.

3. **Do not request review while CI is red.**

4. **Reviewers.** GitHub adds the code owners for the files you changed automatically (see `.github/CODEOWNERS`). Also ask one person from another pair to review when possible.

5. **Reply to every review comment.** Either fix it or explain why not. Push fixes to the same branch. Do not open a new PR.

6. **A new push removes earlier approvals.** After you push fixes, ask the reviewer to look again.

---

## 7. Merging and cleaning up

1. Merge only when you have an approval and every required check is green.

2. If GitHub says the branch is out of date, click "Update branch", or run `git pull origin dev` on your branch and push. Wait for CI again.

3. Click the arrow on the merge button. Choose **"Squash and merge"**. The target is `dev`.

4. Click "Delete branch" on GitHub.

5. Clean up locally.

   ```bash
   git checkout dev
   git pull origin dev
   git branch -d <your-branch>
   ```

   If Git says the branch is "not fully merged", that is normal after a squash merge. Check that the PR shows "Merged" on GitHub, then run `git branch -D <your-branch>`.

6. Only the mentor merges `dev` into `main`, every Monday before the demo.

---

## 8. End of day

1. Push your work, even if it is not finished.

   ```bash
   git status
   git add <files>
   git commit -m "feat: wip booking slot check"
   git push
   ```

   If you want early feedback, open a **draft PR** (on the "Create pull request" button, click the arrow and choose "Create draft pull request").

2. Add a short comment on your issue: **done**, **in progress** (what is left), or **blocked** (by what).

---

## 9. Common mistakes and how to fix them

### "I committed on dev by mistake"

Move the commits to a new branch, then reset your local `dev`.

```bash
# 1. make sure nothing is uncommitted
git status
# 2. create a branch at your current commit (your work is safe here)
git branch <type>/<pair>-<short-topic>
# 3. reset local dev to match GitHub
git fetch origin
git reset --hard origin/dev
# 4. continue on your new branch
git checkout <type>/<pair>-<short-topic>
```

`git reset --hard` deletes uncommitted changes. Do step 1 first. If `git status` shows changes, commit them before step 2.

### "My branch is behind dev" or "PR shows merge conflicts"

```bash
git checkout <your-branch>
git pull origin dev
```

If Git reports conflicts:

1. Run `git status`. Files under "both modified" have conflicts.
2. Open each file. Find the blocks between `<<<<<<<`, `=======` and `>>>>>>>`.
3. Keep the correct code. Delete the three marker lines.
4. Save, then:

   ```bash
   git add <file>
   git commit -m "chore: merge dev into <your-branch>"
   git push
   ```

Not sure which code to keep? Ask the author of the other change or the mentor. Do not guess.

### "I committed .env or a secret"

Not pushed yet? Remove the secret before it reaches GitHub:

- If the `.env` commit is your latest commit:

  ```bash
  git reset --soft HEAD~1
  git restore --staged .env
  ```

  Then commit again without `.env`.

- If it is an older commit: stop and ask the mentor. Do not push.

Already pushed? Follow the steps below.

```bash
git rm --cached .env
git commit -m "chore: stop tracking .env"
git push
```

Then:

1. **Tell the mentor immediately.** Do not wait.
2. **Rotate the key.** Create a new key in the provider's console (Groq, Google, Telegram...) and delete the old one. Once a secret is pushed, it stays in Git history. Removing the file is not enough.
3. Put the new key only in your local `.env`.

### "Push rejected: protected branch"

You tried to push to `dev` or `main`. Nobody can push to them directly.

1. Follow "I committed on dev by mistake" above.
2. Push your own branch instead:

   ```bash
   git push -u origin <your-branch>
   ```

### "CI fails but it works on my laptop"

1. Run exactly what CI runs (see [Before you push](#4-before-you-push)). Run all of them, not only `pytest`.
2. Check your versions. CI uses **Python 3.12** and **Node 22**.

   ```bash
   python --version
   node --version
   ```

3. Backend tests need the database. Start it with `docker compose up -d db redis`.
4. Did you forget to commit a new file? Run `git status`. CI only sees what you pushed.
5. Read the CI log from the first error (see section 6).

### "I need to undo my last commit before pushing"

```bash
git reset --soft HEAD~1
```

Your changes stay in the files and stay staged. Fix them and commit again. Only do this **before** you push.

---

## 10. Daily checklist

- [ ] Read my issue and its acceptance criteria
- [ ] `git checkout dev` and `git pull origin dev`
- [ ] Created or switched to my branch `<type>/<pair>-<short-topic>`
- [ ] Small commits with `feat:` / `fix:` / `docs:` / `test:` / `refactor:` / `chore:`
- [ ] `git status` before every commit, no `.env`, `node_modules` or `.venv`
- [ ] Pulled `dev` into my branch during the day
- [ ] Lint, tests (and frontend build) pass locally
- [ ] Read my own `git diff dev`
- [ ] Pushed and opened a PR into `dev` with the template filled and `Closes #...`
- [ ] CI green before asking for review
- [ ] Replied to every review comment
- [ ] Squash merged into `dev`, deleted the branch on GitHub and locally
- [ ] Pushed unfinished work and updated my issue before leaving

---

## 11. Rules GitHub enforces

- No direct pushes to `dev` or `main`. Every change goes through a pull request.
- To merge into `dev`: the `backend` and `frontend` checks must be green, and 1 code-owner approval is required.
- Your branch must be up to date with `dev` before merging.
- A new push to a PR into `dev` removes earlier approvals.
- Only the mentor updates `main`.
- No force pushes and no branch deletion on `dev` and `main`.
