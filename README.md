# Instagram feed for the Athletic Reformer website

A small scheduled job. Four times a day it reads the studio's six latest Instagram posts and publishes
`posts.json` and one picture per post on this repository's GitHub Pages address. The website's home page reads
that file for its "Follow us" row. If the job ever fails, the page keeps showing the last feed it could read.

- What is published: each post's link, kind (photo, album or reel), date and a 560x700 picture. No captions, names or comments.
- Where it runs: GitHub Actions (`.github/workflows/update-feed.yml`). No computer has to be on.
- The Meta key lives only in this repository's secret store (Settings > Secrets and variables > Actions >
  `META_ACCESS_TOKEN`). It is never written to a file or a log. The account number is a repository variable (`META_IG_ACCOUNT_ID`).
- Run it by hand: Actions > Update Instagram feed > Run workflow.
- Publishing is tried twice, half a minute apart, because GitHub's publish step can fail for a moment on its own.
- If a run fails, GitHub emails the repository's owner. A key that stops working shows as "Meta answered HTTP 400" or 401
  in the run's log: put a new key in the secret store and run it by hand.
