# Reading a hub page

Each hub has a page such as `hubs/SEA.html`. This is what its parts mean, top to bottom. The words are in
[glossary.md](glossary.md); where each number comes from is in [lineage.md](lineage.md).

**The headline.** The hub's worst airline and direction in the newest run, and its band. Low is under 15%, Moderate
is 15% to under 30%, High is 30% or more. The number is a chance for a typical flight of that airline, not a verdict
on one flight.

**Higher than usual.** The reading compared with the hub's own median for the same hour on earlier days in the log.
It says nothing until the log has enough earlier days to compare with.

**In the band for N hours.** The hub's streak: how long it has been in this band, counted back through the log. A gap
of more than 90 minutes between runs ends the count ([decision 15](decisions/0015-a-gap-in-the-log-ends-a-streak.md)),
so after an outage the streak can be shorter than the truth, never longer. It is left out when the band only just
changed.

**Times.** Times are UTC, with the hub's wall clock and zone next to them where they help (for example "8 p.m. PST").
The zone changes with daylight saving, so the same UTC hour moves by an hour between winter and summer.

**The last 24 hours.** One block per half hour, coloured by band, and a table of every reading behind the strip so the
colours are never the only way to read it.

**The last 7 days.** The best, worst and typical day for the hub, from the log.

**What would change the number?** The saved model's own answer with made-up weather (clear and calm, dense fog, strong
gusts, a thunderstorm) and everything else held fixed. It shows what the model learned, not a forecast.

**The other hubs.** The same band for each other hub, as links.

**If the page looks old.** The page never shows old weather to hide an outage. When the feed fails the build stops and
the previous page stays up with its own build time; see the [runbook](runbook.md).
