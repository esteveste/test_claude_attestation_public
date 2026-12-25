# Contribute with a certified agent

You describe the change. Claude writes it on a GitHub runner, and the project can check that nobody touched the result.

**You need:** a Claude subscription, `git`, Python 3, and the [GitHub CLI](https://cli.github.com) logged in (`gh auth login`).

## 1. Set up (once per project)
```
git clone https://github.com/esteveste/test_claude_attestation_public certify-tool
alias certify="$PWD/certify-tool/certify"

claude setup-token              # copy the token it shows
certify setup OWNER/PROJECT     # makes your fork, then asks you to paste the token
```

## 2. Ask for a change
```
certify run "Add retries to the downloader, with a test"
```
It takes a minute or two and prints a link and the files that changed.

Not right yet? Continue the same session:
```
certify run "Use exponential backoff" --continue RUN
```

| Option | Use |
|---|---|
| `--env NAME` | one of the project's environments, such as `node` |
| `--model sonnet` | `haiku` (default), `sonnet` or `opus` |

## 3. Open the pull request
```
certify pr RUN
```
The project's check starts by itself and posts its verdict.

## Before you start
- **Everything is public:** your prompts, the replies, the model's thinking and every file the agent reads. Never put a secret in a prompt.
- **Don't edit the code by hand.** Any manual change makes the pull request uncertified. Ask for it with `--continue`.
- **Runs use your own Claude plan's limits.**

## Your token
- It is stored as an encrypted secret **in your own fork**. The project and the agent never see it.
- Anyone you give **write access to your fork** could use it, so don't add collaborators, and don't fork into an organization.
- **To remove it:** `gh secret delete CLAUDE_CODE_OAUTH_TOKEN -R YOU/PROJECT`. The token itself stays valid for about a year, so never paste it anywhere else.

## If something goes wrong
| You see | Do this |
|---|---|
| `the run failed` | Open the link it printed. Often it's a usage limit or an expired token. |
| `Not certified`: the change differs | The branch was edited by hand. Run `certify pr RUN` again from a clean run. |
| `Not certified`: does not start from upstream | Update your fork (`gh repo sync YOU/PROJECT`) and start a new run. |
| `Not certified`: tests fail | `certify run "Fix the failing tests" --continue RUN`, then open the pull request from the new run. |
| The check never starts | Maintainers must approve a first-time contributor's workflows. Ask them. |
