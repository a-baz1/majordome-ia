# Majordome IA (AI butler)

[Version française](README.md)

Building blocks for giving a personal AI agent a real job **without trusting it blindly**.

They come from a butler in service since December 2026: an agent reachable by chat, running 24/7 on a small server, that reads mail and calendars, remembers conversations and serves two people. The agent itself is existing open source software, [Hermes Agent](https://hermes-agent.nousresearch.com/docs). This repository contains what was built around it.

The code, its comments and the detailed docs are in French.

## The idea

An agent that reads mail reads text written by strangers. Sooner or later it will be tricked. Security therefore cannot rest on its caution, only on what surrounds it.

One distinction guides the whole project:

- an **instruction** is a sentence given to the model: it often follows it;
- a **barrier** is enforced by a program or by the system: it holds even if the model disobeys.

## The building blocks

| Block | Problem | Answer |
| --- | --- | --- |
| [`regard_croise`](regard_croise) (cross-check) | Two people share one agent. What one confides could help the other, but sharing everything would betray secrets | A filter without AI removes what is flagged as secret, one AI call proposes, a second one reviews. When in doubt, silence |
| [`menage_mails`](menage_mails) (mail clean-up) | Letting an agent bin thousands of emails, with a human approval that means something | The human approves a summary the agent cannot alter, and everything can be undone |
| [`relais`](relais) (relay) | Handing a big job to a powerful model without giving the agent its keys | An isolated service, under another system user, runs the job and returns the result |
| [`sauvegarde`](sauvegarde) (backup) | A hacked server also deletes its backups | The personal computer pulls them, encrypted, and checks that they restore |

## Try it in one minute

Python 3.11 or later, on Linux or macOS. Nothing to install, no key: everything runs on made-up data.

```bash
python3 -m unittest discover -s tests -t .
python3 -m regard_croise exemples/regard_croise.json
```

The second command shows what the filter lets through. To go all the way to the messages, with real, paid calls to Claude:

```bash
pip install anthropic
export ANTHROPIC_API_KEY=...
python3 -m regard_croise exemples/regard_croise.json --claude
```

To talk to the mail tool server, on a fake mailbox:

```bash
cp exemples/boite.json /tmp/boite.json
export MENAGE_BOITE=fichier:/tmp/boite.json MENAGE_ETAT=/tmp/menage
echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"apercu","arguments":{}}}' | python3 -m menage_mails lecture
```

## Overview

```mermaid
flowchart LR
  P[Two people] --> M[Chat app]
  subgraph S[Server with no public port]
    M --> A[Agent]
    A --> B[Sandbox]
    A --> O[Mail, calendar and notes tools]
    A --> R[Relay]
    R --> C[Isolated Claude]
    X[Cross-check] --> M
  end
  S -. encrypted .-> D[Personal computer]
```

Further reading, in French: [architecture](docs/architecture.md), [security](docs/securite.md), [trials](docs/essais.md), [decisions](docs/decisions.md).

## Limits

- Personal project, used by two people, on a single machine and for a short time.
- This repository is a rewritten version of the code in service. The automated tests cover this version; the systemd services need adapting and have not been installed as they are.
- The cross-check partly relies on a model's judgement. It reduces the risk of indiscretion, it does not remove it.
- No external security audit.

## How it was made

I defined the need, the knock-out criteria, the architecture, the security limits and the trials, and I used the result every day. **The code and documentation were written with Claude Code, under my direction.**

## Licence

Public domain ([Unlicense](LICENSE)).
