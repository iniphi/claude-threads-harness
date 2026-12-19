# State: what is true now

Each working repository keeps one short page, `.threads/STATE.md`, so that a new thread knows where
things stand within a minute. Copy `templates/STATE.md` to start one.

- **It says what is true now.** When something changes, rewrite the sentence. Do not add an "update"
  below it: two answers on one page is how a thread picks the wrong one.
- **It is short**: under 400 words. Detail belongs in the repository's own documentation.
- **Claims that can go stale carry the date they became true.**
- **One writer at a time**: the owner's session thread, or the one thread the orchestrator sends to
  update it. With two, git refuses the edits that clash and quietly merges the rest, which can leave
  a page that contradicts itself.
- **History lives in git and in `.threads/log/`**, one file per session, named
  `YYYY-MM-DD-<short-title>.md`. A separate file for each session never conflicts with another.

State changes travel by pull request like any other change, so they are true for the next thread only
once they are merged into the default branch.
