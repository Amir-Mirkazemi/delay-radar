# Decisions

Short records of choices that shaped the project and the reasons for them. Each file has a status,
the context, the decision and what follows from it. A new decision gets the next number; an old one is
never rewritten, only marked as superseded by a later record.

| # | Decision |
|---|---|
| [1](0001-weather-only-live-model.md) | The live model uses weather only |
| [2](0002-static-page-built-by-actions.md) | One static page, rebuilt by GitHub Actions |
| [3](0003-log-lives-on-a-branch.md) | The prediction log lives on a `live-data` branch |
| [4](0004-check-contracts-before-writing.md) | Check every published file against a contract before writing any |
| [5](0005-warehouse-in-duckdb-with-dbt.md) | Model the prediction log in DuckDB with dbt |
| [6](0006-daily-pipeline-is-idempotent-per-day.md) | The daily pipeline is idempotent per day |
| [7](0007-cloud-setup-is-code-but-not-applied.md) | The cloud setup is written as code but not applied |
| [8](0008-measure-the-feeds-and-the-freshness-objective.md) | Measure the feeds and the freshness objective |
| [9](0009-never-show-stale-weather-to-hide-an-outage.md) | Never show stale weather to hide an outage |
| [10](0010-one-static-page-per-hub-still-no-scripts.md) | One static page per hub, still no scripts |
| [11](0011-the-week-comes-from-the-pages-own-log.md) | The seven-day summary comes from the page's own log |
| [12](0012-one-front-door-for-the-tools.md) | One front door for the tools |
| [13](0013-every-extra-file-is-derived-from-the-hub-document.md) | Every extra file is derived from data the build already assembled |
| [14](0014-the-api-answers-from-published-files-only.md) | The API answers from the published files only |
| [15](0015-a-gap-in-the-log-ends-a-streak.md) | A gap in the log ends a streak |
