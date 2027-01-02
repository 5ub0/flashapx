# FlashApx for Azure Pipelines

Runs the Apex tests of a Salesforce project on a Linux agent, without deploying to an org. It shows the results on the run's
**Tests** tab and the covered lines on its **Code Coverage** tab.

FlashApx is free on your own machine. A pipeline needs a CI key: [get one](https://flashapx.dev/register).

## Three steps

1. Edit the pipeline, open **Variables** and add two, both with **Keep this value secret**:
   - `FLASH_APX_CI_KEY`, the CI key of your FlashApx account page
   - `FLASH_APX_SFDX_AUTH_URL`, the sign-in to a sandbox. `sf org auth show-sfdx-auth-url --target-org my-sandbox` shows it;
     treat it like a password. Without it the job runs only what is in the repository, on a plain Salesforce org.
2. Copy [`apex-tests.yml`](apex-tests.yml) into your repository as `pipelines/apex-tests.yml`, and use it in
   `azure-pipelines.yml`:
   ```yaml
   trigger:
     branches:
       include: ["*"]
   pool:
     vmImage: ubuntu-latest
   steps:
     - template: pipelines/apex-tests.yml
   ```
3. Push a branch. The job fails when a test fails.

To run it for pull requests in Azure Repos, add the pipeline as a **build validation** in the branch policies.

**Without a copy of the file:** with a service connection to GitHub, Azure reads it from there.

```yaml
resources:
  repositories:
    - repository: flashapx
      type: github
      name: 5ub0/flashapx
      endpoint: my-github-connection
      ref: refs/tags/v1
steps:
  - template: azure-pipelines/apex-tests.yml@flashapx
```

What the job reads, and how to pack the setup of your org instead of signing in: https://flashapx.dev/docs/ci

## Parameters

```yaml
steps:
  - template: pipelines/apex-tests.yml
    parameters:
      project: salesforce
      arguments: --flow-version latest
```

| Parameter | |
|---|---|
| `project` | folder with the `sfdx-project.json` (default: the repository's folder) |
| `workspace` | the packed file, when it isn't `flash-apx-workspace.zip` beside the `sfdx-project.json` |
| `tests` | test classes, or `Class.method`, separated by spaces (default: all) |
| `arguments` | more options for `flash-apx run`, separated by spaces |
| `shard` | run only a part of all test classes, for example `1/4` |
| `version` | FlashApx version (default: the newest) |

The agent must be Linux on x86-64. An agent of your own needs `curl`, `xz` and the .NET SDK, which Azure's coverage task uses.

## A long run on several machines

Copy [`apex-tests-results.yml`](apex-tests-results.yml) too.

```yaml
jobs:
  - job: apex_tests
    strategy:
      parallel: 4
    steps:
      - template: pipelines/apex-tests.yml
        parameters:
          shard: $(System.JobPositionInPhase)/$(System.TotalJobsInPhase)
  - job: results
    dependsOn: apex_tests
    condition: succeededOrFailed()
    steps:
      - checkout: self
      - template: pipelines/apex-tests-results.yml
```

Each part counts as one of the jobs that your license runs at the same time. This goes with the packed file or the
repository alone: with `FLASH_APX_SFDX_AUTH_URL` every part would read the org again, so FlashApx refuses it.

## What it keeps

The cache holds only files of FlashApx itself, nothing of your project, org or license, because builds of forks may read it.
Azure gives secrets to no build of a fork, so the job can't run there.
