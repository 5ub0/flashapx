# FlashApx for Bitbucket Pipelines

Runs the Apex tests of a Salesforce project in a Bitbucket step, without deploying to an org. It shows the failed tests on
the step, and a report with the results and the code coverage on the commit and the pull request.

FlashApx is free on your own machine. A pipeline needs a CI key: [get one](https://flashapx.dev/register).

## Three steps

1. Add two variables under **Repository settings > Repository variables**, both **Secured**:
   - `FLASH_APX_CI_KEY`, the CI key of your FlashApx account page
   - `FLASH_APX_SFDX_AUTH_URL`, the sign-in to a sandbox. `sf org auth show-sfdx-auth-url --target-org my-sandbox` shows it;
     treat it like a password. Without it the step runs only what is in the repository, on a plain Salesforce org.
2. Copy [`bitbucket-pipelines.yml`](bitbucket-pipelines.yml) into the folder of your repository. When you already have one,
   copy the step and the cache into it, and give the step the line `image:`.
3. Push a branch. The step fails when a test fails.

What the step reads, and how to pack the setup of your org instead of signing in: https://flashapx.dev/docs/ci

## Good to know

- When the `sfdx-project.json` is in a folder of the repository, add `--project that-folder` to `flash-apx run`.
- A step has 4 GB of memory, so FlashApx runs with one worker. `size: 2x` and the two variables in the file allow two;
  Bitbucket then counts the minutes twice.
- The cache holds only files of FlashApx itself, nothing of your project, org or license.
- When you stop a step by hand, its place on your CI license can take 5 minutes to become free.

## A long run on several machines

Put the steps into `parallel` and give each one its part; Bitbucket counts them from 0:

```yaml
- flash-apx run --ci --shard $((BITBUCKET_PARALLEL_STEP + 1))/$BITBUCKET_PARALLEL_STEP_COUNT
```

This writes `reports/junit-1.xml`, `reports/cobertura-1.xml` and so on. Keep `reports/**` as artifacts and leave the
`after-script` out. In a step after the parallel ones, `flash-apx merge-reports` puts them together and prints the code
coverage of the whole project. It doesn't run when a part failed. Each part counts as one of the jobs that your license runs
at the same time. This goes with the packed file or the repository alone, not with `FLASH_APX_SFDX_AUTH_URL`.
