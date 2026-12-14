# ORION / Ω — Personal Intelligence System

Version 0.1.1 | Local-first | Private project

ORION Core is the first engineering milestone toward a personal assistant.
This release is a deterministic command-line assistant, not a conversational AI yet.

## Start on Android (Termux)

Install Termux from its official F-Droid distribution, then:

```sh
pkg update
pkg install python git
git clone https://github.com/Durghamrabee/ORION.git
cd ORION
python -m orion
```

The repository is private. GitHub HTTPS cloning requires authentication with an authorized token (fine-grained, repository Contents read-only is sufficient); enter it at the password prompt, never embed it in the URL or share it. Alternatively configure SSH authentication. No API key is needed for ORION itself.

## Windows / Linux

Install Python 3.10+ and Git, clone with an authorized GitHub account, and from the repository root run:

```sh
python -m orion
python -m unittest discover -s tests -v
```

## Commands

| Command | Function |
|---|---|
| help | List available commands |
| status | Local core status |
| time | Local ISO timestamp |
| remember project ORION | Store a note |
| recall project | Retrieve a note |
| list | List stored keys |
| forget project --confirm | Delete a note |
| search QUERY | Search note keys and values (case-insensitive literal search) |
| task-add TITLE | Create a persistent task |
| tasks [open\|done\|all] | List tasks (default: open) |
| task-done ID | Complete a task |
| task-delete ID --confirm | Delete a task |
| exit | Close the CLI |

Arabic aliases: مساعدة، الحالة، الوقت، تذكر، استرجع، الذاكرة، احذف، ابحث، مهمة، المهام، انجز، احذف-مهمة، خروج.
Example: `تذكر مشروع أوريون`.

Local data: ~/.orion/memory.sqlite3. Use `python -m orion --db path.sqlite3` to select a database, or `--read-only` to prevent note writes and deletion (audit still writes).

## Integration mode

```sh
python -m orion --command "status" --json
python -m orion --command "task-add Review project"
python -m orion --command "tasks" --json
python -m orion --version
```

JSON result: ok (boolean), text (string), code (stable status string).
Exit codes: 0 success, 1 rejected/storage error, 2 CLI usage error.
The database migrates automatically from v0.1.0. Back up before upgrading.
Do not put private notes into shell command arguments if command history is enabled;
use interactive mode instead.

## Safety and scope

No arbitrary shell execution, LLM calls or network access. Notes are not encrypted; never store credentials in them. Do not commit personal database files or tokens. Access control is local and assumes a trusted OS account.

## Engineering documentation

- [Architecture, security and roadmap](docs/architecture.md)
- [Regression tests](tests/test_advanced.py) and [original tests](tests/test_core.py)
- [Changelog](docs/CHANGELOG.md)
- [CI workflow](.github/workflows/ci.yml)

Runtime dependencies: Python standard library only. No paid API required.
