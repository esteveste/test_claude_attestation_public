# Accept certified agent changes

Contributors' agents work in **an environment you define**. Every pull request gets a verdict and a readable session. No secrets are needed in your project.

**You need:** `git`, Python 3 and the [GitHub CLI](https://cli.github.com); Docker to try environments locally.

## 1. Install
In a clone of your project:
```
git clone https://github.com/esteveste/test_claude_attestation_public ../certify-tool
alias certify="$PWD/../certify-tool/certify"
certify init
```
This adds three small workflows and `.github/certified-agent.json`.

## 2. Describe your environment
Edit `environments` in `.github/certified-agent.json`:
```json
"environments": {
  "default": {
    "dockerfile": ".github/certified-agent/Dockerfile",
    "packages": ["pypi"],
    "test": "python -m pytest -q"
  }
},
"review_paths": ["tests/"]
```
| Setting | Meaning | If left out |
|---|---|---|
| `dockerfile` | Your image, with your tools and dependencies | a small image with Node, Python and git |
| `packages` | What the agent may download: `pypi`, `npm` | nothing |
| `test` | Must pass on the final result | no tests |
| `review_paths` | Files a person must always look at | none |

A Dockerfile for a Python project:
```dockerfile
FROM python:3.13-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends git
COPY requirements.txt /tmp/
RUN pip install -r /tmp/requirements.txt pytest
```
Any Debian or Ubuntu style image with `bash` and `git` works; Alpine doesn't. Add more environments under other names, and contributors pick one with `--env NAME`.

## 3. Try it and turn it on
```
certify check       # builds each environment and runs its tests; no model, no token
```
Commit `.github/` to your default branch. Then, in **Settings → Branches**, require the status **`certified`**.

## Reading the verdict
| Verdict | Meaning |
|---|---|
| **Certified** | The code is exactly what the agent produced from the prompts shown, and your tests pass. |
| **Certified, needs review** | The same, and something listed deserves a look, such as an edited test. |
| **Not certified** | Something doesn't match. The report says what. |

**Certified means genuine, not good or safe.** Read the prompts, and review the code as you normally would.

## Keep it safe
- **Put your tests in `review_paths`.** Otherwise the agent could edit a failing test and nobody would be told.
- **Review changes to `.github/` by hand.** A pull request can add its own check with the same name.
- **Pin your base image** by digest (`FROM python:3.13-slim-bookworm@sha256:…`) so every run is the same.
- **New dependencies go first.** Tests run in your image, so merge the Dockerfile change before code that needs it.

## Update or remove
- **Update:** `git -C ../certify-tool pull`, then `certify init` again. Your settings are kept.
- **Remove:** delete `certify.yml`, `pr.yml` and `verify.yml` from `.github/workflows/`, and the `certified` requirement.

A full example with two environments is in [`examples/project/`](../examples/project/).
