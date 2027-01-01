# FlashApx GitHub action

Runs the Apex tests of a Salesforce project on the GitHub runner, without deploying to an org. It shows the failures on
the pull request, the results and the code coverage on the job's page, and keeps the report files.

FlashApx is free on your own machine. A pipeline needs a CI key: [get one](https://flashapx.dev/register). The action itself
holds no FlashApx code: it installs FlashApx and runs it with your key.

## Three steps

1. Save two repository secrets: `FLASH_APX_CI_KEY`, the CI key of your FlashApx account page, and `FLASH_APX_SFDX_AUTH_URL`,
   the sign-in to a sandbox. `sf org auth show-sfdx-auth-url --target-org my-sandbox` shows it; treat it like a password.
2. Add `.github/workflows/apex-tests.yml`:
   ```yaml
   name: Apex tests
   on: pull_request
   permissions:
     contents: read
   jobs:
     apex-tests:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v7
         - uses: 5ub0/flashapx@v1
           with:
             ci-key: ${{ secrets.FLASH_APX_CI_KEY }}
             sfdx-auth-url: ${{ secrets.FLASH_APX_SFDX_AUTH_URL }}
   ```
3. Open a pull request. The job fails when a test fails.

The job reads its settings from `.flash-apx/flash-apx.json` in the repository, when the file is there.

## What the job reads

- **With `sfdx-auth-url`,** the job reads the setup of the org as it is now. The URL signs in as its user until it is revoked in
  the org, and whoever can change a workflow can use it. Use a user made for this, in a sandbox without real customer data.
  When the sign-in fails, the job fails too.
- **Without it, the job runs only what is in the repository,** on a plain Salesforce org that comes with FlashApx. What exists
  only in your org, such as an installed package, is missing.
- **To save time and API requests,** pack the setup on your computer (`flash-apx run --all --refresh`, then `flash-apx pack`),
  commit the file and leave `sfdx-auth-url` out. **Only do this in a private repository**: the file holds your org's setup, and
  names in running text are not masked. Pack again after new setup in the org.
- Reading the org takes minutes and a few hundred of its daily API requests (2,000 to 3,000 up to version 0.6.1). It is much
  faster on `ubuntu-latest` than on `windows-latest`.
- The action installs the Salesforce CLI when the runner has none.
- The code comes from the repository only. Apex that exists only in the org doesn't run.

## A long run on several machines

```yaml
jobs:
  apex-tests:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        shard: [1/4, 2/4, 3/4, 4/4]
    steps:
      - uses: actions/checkout@v7
      - uses: 5ub0/flashapx@v1
        with:
          ci-key: ${{ secrets.FLASH_APX_CI_KEY }}
          shard: ${{ matrix.shard }}
  results:
    needs: apex-tests
    if: ${{ !cancelled() }}
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: 5ub0/flashapx@v1
        with:
          ci-key: ${{ secrets.FLASH_APX_CI_KEY }}
          merge-shards: "true"
```

Each shard counts as one of the jobs that your license runs at the same time. A job that finds no free place waits up to
10 minutes; a cancelled job gives its place back when it ends. The coverage of the whole project is in the results job. This
needs the packed file.

## Inputs

| Input | |
|---|---|
| `ci-key` | the CI key of your FlashApx account page, from a secret. Required |
| `sfdx-auth-url` | sign-in URL of a sandbox, from a secret: read the setup from the org |
| `project` | folder with the `sfdx-project.json` (default: the repository's folder) |
| `workspace` | the packed file, when it isn't `flash-apx-workspace.zip` beside the `sfdx-project.json` |
| `tests` | test classes, or `Class.method`, separated by spaces or lines (default: all) |
| `shard` | run only a part of all test classes, for example `1/4` |
| `merge-shards` | `true`: run no tests, put the reports of all shards together |
| `arguments` | more options for `flash-apx run`, for example `--flow-version latest` |
| `version` | FlashApx version (default: the newest) |
| `reports-name` | name of the artifact with the report files (default `flash-apx-reports`) |
| `index-url` | where FlashApx is installed from, for a mirror of your own |

## Outputs

`exit-code`, `tests`, `failed`, `coverage` (percent, for example `91.5`), and the paths `junit` and `cobertura` for later
steps, for example to send them to another service. Use `if: ${{ !cancelled() }}` on such a step, because the job has failed
when a test failed.

| Exit code | |
|---|---|
| 0 | all tests passed |
| 1 | some tests failed |
| 2 | some tests ended in an error, or use something FlashApx doesn't support |
| 3 | the run could not start, for example without a workspace |
| 4 | no valid license |

## What it keeps

- **Report files:** JUnit and Cobertura, as an artifact of the workflow run.
- **Cache:** in a private repository the prepared sources, the unpacked setup, the FlashApx package and the last license, so
  that the next run starts faster and a short outage of flashapx.dev doesn't stop it. In a public repository, whose cache
  anyone can read through a pull request, only FlashApx's prepared Apex grammar.
- The CI key and the sign-in URL are in neither. GitHub gives secrets neither to pull requests from forks nor to
  Dependabot's, so the action can't run there.
