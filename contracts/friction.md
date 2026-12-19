# Friction: what the environment got wrong

A thread that quietly works round a missing tool leaves it missing for the next one. Record it when
you meet it, not at the end:

```bash
python3 tools/board.py friction --kind missing_tool --title "shellcheck is not installed" \
  --body "Expected it for the lint step in website. Workaround: skipped lint, said so in the report."
```

| Kind | Use it for |
|---|---|
| `missing_repo` | a repository you could not attach |
| `missing_tool` | a program or package that is not installed |
| `missing_secret` | a key the job needs and the environment does not have |
| `missing_skill` | a skill you were told to use that is not there |
| `network_block` | a host the environment refuses |
| `permission` | a tool call that was denied |
| `unclear_brief` | something you had to guess because the brief or these rules did not say |
| `other` | anything else that cost time |

Before you file one, run `python3 tools/board.py list --kind friction`. If it is already there, add to
it: `python3 tools/board.py comment 12 --body "Met again in api: ..."`. Say what happened, what you
expected, and what you did.

The list is how the environment improves. Once a week, read it and fix the top entry: usually one line
in the setup script, one allowed domain, or one sentence in `CLAUDE.md`. Then close the issue.
