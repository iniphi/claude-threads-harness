# Traps in cloud threads

Each of these has cost a thread its run. Entries marked *docs* are in Claude Code's documentation on
[Projects](https://code.claude.com/docs/en/claude-projects) or [cloud
environments](https://code.claude.com/docs/en/cloud-environments), as it stood in December 2026. The
rest comes from running threads that month. Delete what stops being true, and add your own.

## Setup

- **The setup script runs once, then its result is reused** for about two days (*docs*). Never let it
  decide anything about the thread that is starting. Changing the script forces a fresh run.
- **The environment's variables are not set while the setup script runs** (*docs*).
- **A repository's own hooks, permission rules, `env` and `.mcp.json` do not apply in a Project's
  threads** (*docs*). Its `CLAUDE.md`, rules, skills and agents do, when the repository was added to
  the Project.
- **A repository a thread adds to itself arrives late.** Its `CLAUDE.md` was not there when the thread
  started (*docs*), so read it. Its skills appear on the next turn.

## Git and GitHub

- **`gh issue` and `gh pr` are refused** with a 403, because they use GraphQL (*docs*). Use
  `gh api`. To open a pull request:

  ```bash
  gh api repos/OWNER/REPO/pulls -f title="..." -f body="..." -f head=BRANCH -f base=main
  ```

- **A thread cannot delete a remote branch** (*docs*). Turn on "Automatically delete head branches" in
  the repository's settings instead.
- **The clone is shallow**, so history checks can fail on a correct tree. Fetch more depth first.
- **Everything unpushed is lost** when the machine goes away. Push early.
- **The secret scan can be wrong.** It refuses the commit and prints a fingerprint. If the match is not
  a secret, the owner can add that fingerprint to `.gitleaksignore` in the repository.

## Shell

- **Do not depend on the working directory.** Two commands run in parallel share it, and attaching a
  repository can move it. Use absolute paths and `git -C <path>`.
- **Send long jobs' output to a file** and save as you go. A job killed at its time limit cleans up
  nothing.

## Network and keys

- **The default network reaches package registries and GitHub, and little else** (*docs*). Add the
  domains you need to the environment's allowed list.
- **A network secret is added after the request leaves the machine** (*docs*), so no variable holds it.
  A client that refuses to start without a key needs a placeholder value.
- **A network secret asks for the name of a header, not of a variable.** For an API that takes a bearer
  token, that header is `Authorization`. `MY_API_KEY` there gives a 401 on every call.
