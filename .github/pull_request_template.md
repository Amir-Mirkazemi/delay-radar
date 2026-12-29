## What changed and why

## How I checked it

- [ ] `make test` passes
- [ ] `make lint` passes
- [ ] I added or updated a test for this change
- [ ] If a published file changed shape, I updated `contracts.py`, regenerated `docs/data-files.md` and the README table (and `SCHEMA_VERSION` if I renamed or removed a key)
- [ ] If I added a module, it is named in `docs/architecture.md`
- [ ] If the page changed, I regenerated the golden page (`UPDATE_GOLDEN=1 python -m pytest tests/test_golden_page.py`) and looked at it on a phone-width screen
- [ ] If numbers changed, they still match `models/latest.json` (see `docs/how-it-works.md`)
- [ ] If I added or changed an API endpoint, I ran `make openapi`, listed it in `docs/api.md` and added a test
- [ ] If I added a command-line tool, it is in `COMMANDS` in `src/delay_radar/__main__.py` and I ran `make cli-docs`
- [ ] If I added a test that reads a file outside `src`, `tests`, `dags` or `config.yaml`, or imports the API, it skips when that file or package is missing (the Docker image and the main CI job do not have them)
