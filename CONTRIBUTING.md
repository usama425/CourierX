# Contributing to CourierX

Thanks for helping improve CourierX. Bug reports, ideas and pull requests are all welcome.

## Branches

| Branch | Frappe |
|---|---|
| `version-16` (default) | v16 |
| `version-15` | v15 |
| `version-14` | v14 |

Open pull requests against `version-16`. Fixes that also apply to older releases are cherry-picked to `version-15` and `version-14`.

## Development setup

```bash
bench init --frappe-branch version-16 frappe-bench && cd frappe-bench
bench get-app https://github.com/usama425/CourierX --branch version-16
bench new-site dev.localhost
bench --site dev.localhost install-app courier_x
bench --site dev.localhost set-config developer_mode 1
bench start
```

## Code style

The project uses [ruff](https://docs.astral.sh/ruff/) with the settings in `pyproject.toml` (tabs, line length 110):

```bash
ruff check .
ruff format .
```

## Tests

```bash
bench --site dev.localhost set-config allow_tests true
bench --site dev.localhost run-tests --app courier_x
```

Test modules:

- `courier_x.tests.test_calculations`
- `courier_x.tests.test_courier_x`

Add or update tests for any behaviour you change.

## Reporting issues

Use the [issue forms](https://github.com/usama425/CourierX/issues/new/choose) and include your branch, Frappe version and the full traceback from the Error Log.
