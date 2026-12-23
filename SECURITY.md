# Security

How to report a security problem in one of these extensions, and what an extension can do on
your computer.

## Reporting a vulnerability

Please report a security problem privately, not in a public issue. On this repository,
open **Security > Report a vulnerability**: GitHub's private vulnerability reporting, at
[this repository's vulnerability form](https://github.com/bi-toru-to/boorulab-extensions/security/advisories/new).
Say which extension and version, what an attacker can do, what they need, and the steps to
show it. A problem in BooruLab itself goes to
[BooruLab's own policy](https://github.com/bi-toru-to/boorulab/security/policy).

## Supported versions

| Version | Security fixes |
|---|---|
| The latest release of each extension | Yes |
| Anything older | No: update to the latest |

## How quickly

| Severity | Example | Fixed in a release within |
|---|---|---|
| Critical | A file, collection or web page runs a program, or reads an API key | 14 days |
| High | Your files written outside the folder you chose; another site's page drives the app | 30 days |
| Medium and low | Anything else | The next release |

Every report is answered within 7 days, with what is known and what happens next.

## What an extension can do

An extension is Python code BooruLab runs with your rights, as any Python package does.
Its web part runs in the app's page. Install only extensions you trust. These are checked
by the same rules as BooruLab on every change: its security lint, a secret scan and a
dependency audit.

Checked against BooruLab 0.1.0 by bi-toru-to.
