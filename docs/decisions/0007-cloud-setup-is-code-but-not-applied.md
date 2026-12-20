# 7. The cloud setup is written as code but not applied

Status: accepted

## Context

A scheduled pipeline and a public API would normally run on a cloud account. This project has no cloud
bill and the page already runs free on GitHub.

## Decision

`infra/gcp/` holds Terraform for a private bucket, three narrowly scoped service accounts, a Cloud Run
service and job and a scheduler. Tests parse the files and check the important properties (private
bucket, scale to zero, least-privilege roles). It has never been applied, so it is not claimed to work.

## Consequences

- Anyone can read exactly what would be created before paying for it.
- `terraform validate` and `plan` against a real project are the first thing to do before relying on it.
