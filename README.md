# Certified agent runs (experimental)
Accept agent-written pull requests with proof of where they came from: which prompts were given, what the model answered, which commands ran, and that the code is exactly what came out.

**This is a test repository.** The design is unreviewed; don't rely on it yet.

| I want to… | Read |
|---|---|
| contribute to a project with my own Claude subscription | [For contributors](docs/contributors.md) |
| accept certified changes in my project | [For maintainers](docs/maintainers.md) |

**Runs are public:** prompts, replies, the model's thinking and every file the agent reads. Never put a secret in a prompt.

## How it works
Claude Code runs on a GitHub-hosted runner, in a container with no network and no token. A recorder outside the container adds the token and records every model call. GitHub signs a digest of the record. The project's check verifies the signature, the chain of runs, the tests and that the code is unchanged.

`runner/` has the code, `tests/` the attacks it is tested against, `examples/project/` an example project.
