## What changed and why

## How I checked it

- [ ] `make test` passes
- [ ] `make lint` passes
- [ ] I added or updated a test for this change
- [ ] If a published file changed shape, I updated `contracts.py`, regenerated `docs/data-files.md` and the README table (and `SCHEMA_VERSION` if I renamed or removed a key)
- [ ] If I added a module, it is named in `docs/architecture.md`
- [ ] If the page changed, I regenerated the golden page (`UPDATE_GOLDEN=1 python -m pytest tests/test_golden_page.py`) and looked at it on a phone-width screen
- [ ] If numbers changed, they still match `models/latest.json` (see `docs/how-it-works.md`)
