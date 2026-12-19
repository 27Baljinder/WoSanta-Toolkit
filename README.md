# WoSanta Toolkit — BotDB

An independent, dependency-free Python 3.11+ utility for operators of self-hosted
Discord bots (and other SQLite-backed applications). It helps verify database
health and make consistent backups before upgrades or migrations without
printing player records or requiring an external service.

This project is original standalone code. It is not a fork of the WOSLand bot
and does not contain its code, game assets, production data, or credentials.

## Quick start

```sh
python3 botdb.py check db/users.sqlite db/settings.sqlite
python3 botdb.py check --full db/users.sqlite
python3 botdb.py snapshot db/users.sqlite backups/users.sqlite
python3 botdb.py verify backups/users.sqlite EXPECTED_SHA256
python3 -m unittest discover -s tests -v
```

Use the paths for your own installation. The check commands open databases in
read-only mode; the snapshot command uses SQLite's online backup API and
refuses to overwrite existing files. Verification compares the SHA-256 checksum
with your trusted stored checksum and performs a full integrity check. Commands
emit JSON and return 0 on success or 1 on failure.

## Operational notes

- Keep snapshot and checksum storage private; database copies may contain
  personal information. Never commit actual databases or backups.
- Each snapshot is consistent for one database, including committed WAL data.
  Multiple databases are not snapshotted as one transaction. For coordinated
  upgrades, stop writes to the application first.
- Full checks may be expensive. Test recovery separately before relying on
  backups. This utility does not restore, delete, or migrate databases.
- Snapshot creation requires a filesystem supporting hard links.
- No server, API keys, package installation, or paid service is required.

## Contributing

Bug reports, reproducible tests, usability improvements, documentation, and
support for additional self-hosted deployment workflows are welcome. Use only
synthetic databases in tests.

MIT licensed.
