# 9. Never show stale weather to hide an outage

Status: accepted

## Context

When the weather server is down the run fails and the previous page stays up. It would be possible to keep
the page looking alive by scoring the last good weather again, and to carry on without the FAA status
when only that feed is down.

## Decision

A run that cannot get current weather fails, and the previous page stays up (it says when it was built). The
weather report checks already refuse a report older than a few hours, and a run does not reuse an older one
either. The FAA feed is also required: its programs are shown beside the scores, and a page that quietly
showed "no FAA program" because the feed was down would be wrong, not merely incomplete. Instead the run
retries, then reports the failure and names the feed.

## Consequences

- During a long outage the page ages and the freshness check complains after three hours, which is the truth.
- Nothing on the page is ever older than it says.
- If an FAA outage turned out to be common, the right change is a visible "FAA status unavailable" state in
  the data contract, not a silent default.
