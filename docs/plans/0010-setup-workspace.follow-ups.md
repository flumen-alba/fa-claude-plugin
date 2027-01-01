# Follow-ups — 0010 — Set up a multi-repo workspace

These items were noted while building `/fa-cycle:setup-workspace` and not fixed in plan 0010 (user, 2027-01-01). None of them is known to lose work. Each one names the step that noted it.

## Could be fixed

- **A warning too many about unsaved work** (S2). If the legacy folder is itself a git repo, git counts the folders of the clones inside it as new files unless they are ignored, so `uncommitted` can be above 0 without real work. Fix: don't count folders that are repos of their own.
- **Ctrl+C during the clones** (S4). Stopping the running clones has no end-to-end test; only "a stopped runner starts nothing" is tested. Fix: add that test. It may be unreliable on a busy computer.
- **A typed team is shown again** (S5). In a continued setup, a team that the user typed into `repos.csv` last time can be shown once among the rows where the sources name another team. It is only shown, and the user's value is kept.

## Limits of git and ssh

- **Git LFS and other clean filters** (S2, not tried). In such a repo, `git status` can run the filter, which may write its own cache inside `.git` of the legacy repo. The git calls that plan 0010 allows can't prevent this.
- **Programs named in a legacy repo's settings** (S2). A repo's own config can make git start a program (`log.showSignature` with `gpg.program`, or a clean filter). The skill only tells the user to name a folder they trust.
- **A password question with SSH** (S4, not tested with a real ssh). OpenSSH before 8.4 ignores `SSH_ASKPASS_REQUIRE=never`, and on Windows ssh started from a real console may still ask there as text, until the time limit of one hour. HTTPS, the default, is not affected.

## To try for real

- **macOS and older Python** (S3). `repolist.py` was tested only with Python 3.12 on Windows, not with 3.8 or on macOS.
- **Cloning on macOS and Linux** (S4). The branches of `scaffold.py` for these systems have never run: git in its own session, `killpg`, and a rename over an empty folder.
- **A real setup** (S5). The skill has not run end to end with a real Azure DevOps organization or GitHub owner: `discover.py`, `git ls-remote` and a clone from a real host.
- **Reading Confluence** (S5). It is written from general knowledge and not tested, neither with `acli` nor with the REST API. The example address is the Confluence Cloud form, which a self-hosted Confluence doesn't use.
