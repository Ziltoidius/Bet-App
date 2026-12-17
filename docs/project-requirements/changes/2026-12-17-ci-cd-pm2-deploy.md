# Continuous deployment of the Celery services to the pm2 server

- Date 2026-12-17
- Type feature
- Branch `feature/ci-cd-deploy`
- Status in progress
- Pull request [#109](https://github.com/mfloresmtz9901/Bet-App/pull/109)

## Requirement and scope

Every push to `main` must deploy automatically to the server where pm2 runs
the Celery worker and beat that deliver the Telegram alerts. A deploy happens
only after the existing lint and test checks pass. The server must not keep
project notes or deployment scripts. It receives only the runtime files.

`main` had a failing CI run since the Postgres 17 to 18 Dependabot bump
(`6484623`). The `postgres:18` image stops when a volume is mounted at
`/var/lib/postgresql/data`, so `Check DB Migrations` failed. Deploys are gated
on CI, so this change also restores Postgres 17.

## Acceptance criteria

- [x] A push to `main` runs lint and tests, then deploys when both pass.
- [x] Pull requests never deploy.
- [x] The server receives only `bet_app/`, `config/`, `locale/`,
      `manage.py`, `pyproject.toml`, `uv.lock` and `.python-version`,
      without Markdown files.
- [x] A release that fails to unpack, install, check or migrate leaves the
      running release untouched.
- [x] A release whose processes do not stay online is rolled back.
- [ ] CI passes on `main` with Postgres 17. It passed on the pull request.
- [ ] The first deploy from GitHub Actions succeeds.

## Implementation

[`.github/workflows/ci.yml`](../../../.github/workflows/ci.yml) gains a
`deploy` job. It needs `linter` and `pytest`, runs only for `push` and
`workflow_dispatch` on `main`, and uses the `production` environment. A
job-level concurrency group keeps deploys in order without cancelling one in
progress. The job builds a `git archive` with the runtime files and uploads it
over SSH to a temporary directory. It then streams
[`.github/scripts/deploy_pm2.sh`](../../../.github/scripts/deploy_pm2.sh) to
`bash -s`, so the script is not written to the server.

The server keeps one directory per release under `~/releases`, named
`<UTC timestamp>-<short sha>`. `~/bet_app` is a symlink to the live release.
The pm2 processes use `/home/betapp/bet_app` as their working directory and
script path, so a restart picks up whatever the symlink points to. The
production `.env` lives in `~/shared/.env`, and each release links to it.

The script runs these steps:

1. Unpack the archive into a new release directory and link the shared `.env`.
2. Run `uv sync --frozen --no-dev`, `manage.py check` and
   `manage.py migrate --noinput` with `config.settings.production`.
3. Switch the symlink atomically and run `pm2 restart` on
   `bet-celery-worker` and `bet-celery-beat`.
4. Wait 20 seconds. The release is healthy when both processes are
   `online`, neither restarted during the wait, and
   `celery inspect ping` gets an answer from the worker.
5. When healthy, `pm2 save` and prune to the three newest releases. When
   not, switch the symlink back, restart, and fail the job.

An exit trap deletes the upload and any release directory that did not go
live. uv hardlinks packages from its cache, so each new virtualenv adds about
40 MB on disk.

Migrations run before the switch and are not reverted by a rollback. A
migration must stay compatible with the running release until the restart.
`pm2 restart` waits up to 30 seconds (`kill_timeout`) for running tasks
before the worker is stopped.

### Configuration

GitHub environment `production`, limited to the `main` branch, with these
secrets:

| Secret | Value |
| --- | --- |
| `DEPLOY_SSH_KEY` | Private ed25519 key authorized for the deploy user. |
| `DEPLOY_SSH_KNOWN_HOSTS` | The server's ed25519 host key line. |
| `DEPLOY_HOST` | Server address. |
| `DEPLOY_USER` | `betapp`. |

The public key sits in the deploy user's `authorized_keys` with the
`restrict` option, which disables forwarding and terminal allocation. The
deploy user has no root access.

### Other changes

- [`compose/production/postgres/Dockerfile`](../../../compose/production/postgres/Dockerfile)
  goes back to `postgres:17`. This also matches existing local Docker volumes,
  which hold Postgres 17 data.
- [`.github/dependabot.yml`](../../../.github/dependabot.yml) ignores major
  Postgres image updates. A Postgres 18 upgrade needs the new volume layout
  and `pg_upgrade`, so it is a manual change.

### Rollout and rollback

The server was moved to the release layout by hand on 2026-12-17. The running
`aebcb5a` code became `20261212T151100Z-aebcb5a`, and the `.env` moved to
`~/shared/.env`.

To roll back quickly, point the symlink to an earlier release as the deploy
user, then restart:

```bash
ln -sfn ~/releases/<release> ~/bet_app.next && mv -T ~/bet_app.next ~/bet_app
pm2 restart bet-celery-worker bet-celery-beat && pm2 save
```

For a lasting rollback, revert the commit on `main` so the pipeline deploys
the previous code. If the pm2 processes must be recreated, start them from
the symlink path, not from a release directory:

```bash
cd ~/bet_app
export DJANGO_SETTINGS_MODULE=config.settings.production DJANGO_READ_DOT_ENV_FILE=True
pm2 start .venv/bin/celery --name bet-celery-worker --cwd /home/betapp/bet_app \
  --interpreter none --kill-timeout 30000 --time \
  -- -A config.celery_app worker -l INFO --concurrency=3
pm2 start .venv/bin/celery --name bet-celery-beat --cwd /home/betapp/bet_app \
  --interpreter none --time -- -A config.celery_app beat -l INFO
pm2 save
```

## Verification

- `actionlint` on the workflow, and `shellcheck` on the deploy script: no
  findings.
- `pre-commit run` on the changed files: passed.
- `postgres:18` with a volume at `/var/lib/postgresql/data` exits with
  `Error: in 18+, these Docker images are configured to store database data in
  a format which is compatible with "pg_ctlcluster"`. This reproduces the CI
  failure.
- After the layout change, both processes ran from the symlink with zero
  restarts, and the alert tasks kept succeeding.
- Ran the workflow's deploy commands locally with the deploy key for
  `aebcb5a`. The run printed `No migrations to apply.`, then switched the
  release. The health check passed, the job printed
  `Release 20261217T204808Z-aebcb5a is live`, and both processes ran from the
  new release directory.
- Sent a corrupt archive. The script exited with status 2 and removed the
  failed release and the upload. The live release did not change.
- CI on pull request #109 (run 50156480330): `linter` and `pytest`
  passed with Postgres 17, including `Check DB Migrations`. `deploy` was
  skipped, as expected for a pull request.

Pending:

- The rollback after a failed health check has not run on the server. It
  would need a release that breaks the worker in production.
- The `production` environment and its secrets must exist before the first
  deploy from GitHub Actions.

## Handoff

Next step: create the `production` environment and its secrets. Then open the
pull request, merge it once CI passes, and watch the first `deploy` job.
