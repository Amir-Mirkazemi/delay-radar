# Security

Delay Radar is a static page rebuilt by GitHub Actions from public weather and airport feeds. It has no
accounts, no database and no scripts in the page, and it stores no personal data. The things that could
still go wrong are a leaked token, a compromised dependency, or a feed that feeds the page bad data.

## Reporting a problem

Please use GitHub's private reporting: open the **Security** tab of the repository and choose
**Report a vulnerability**. Please do not open a public issue for a security problem. This is a small
personal project, so I will answer as soon as I can, but I cannot promise a fixed time.

The same contact is published at `/security.txt` on the site ([RFC 9116](https://www.rfc-editor.org/rfc/rfc9116)).
Its `Expires` date moves forward with every build, so a copy that has gone stale means the site has stopped
being rebuilt.

## What is in scope

- Secrets or tokens in the repository, its history or the published files.
- The workflow files (`.github/workflows`) doing more than they should, such as a token with wider
  permissions than the job needs.
- A way to make the published page run script or load content from another site.
- A way to make the build publish wrong numbers without any check noticing.

## What is already in place

- The page ships with no scripts and no outside requests. `python -m delay_radar.site_verify` fails the
  build if either appears, and the tests check the same for the page the code would make.
- The scheduled workflow asks for the narrowest permissions it needs and has a time limit.
- Dependencies are pinned in `requirements.txt` and Dependabot proposes updates.
- Every published JSON file is checked against its contract before anything is written, so a bad
  build leaves the previous page up.
- The saved model file is checked against its recorded SHA-256 before it is loaded.
