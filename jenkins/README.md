# FlashApx for Jenkins

Runs the Apex tests of a Salesforce project in a Jenkins pipeline, without deploying to an org. It shows the test results
and the covered lines on the build.

FlashApx is free on your own machine. A pipeline needs a CI key: [get one](https://flashapx.dev/register).

## Three steps

1. Under **Manage Jenkins > Credentials**, add two of the kind **Secret text**:
   - `flash-apx-ci-key`, the CI key of your FlashApx account page
   - `flash-apx-sfdx-auth-url`, the sign-in to a sandbox. `sf org auth show-sfdx-auth-url --target-org my-sandbox` shows it;
     treat it like a password. To run only what is in the repository, on a plain Salesforce org, remove its line from the
     `Jenkinsfile` instead.
2. Copy the [`Jenkinsfile`](Jenkinsfile) into the folder of your repository. Jenkins needs the plugins **Docker Pipeline**,
   **JUnit** and **Coverage**, and a Linux agent on x86-64 with Docker.
3. Build the branch. The build fails when a test fails.

What the build reads, and how to pack the setup of your org instead of signing in: https://flashapx.dev/docs/ci

## Good to know

- **Without Docker:** write `agent any`, and install [uv](https://docs.astral.sh/uv/) on the agent.
- The container gets the agent's `/etc/passwd`, read only, because the Salesforce CLI needs a name for the user. When the
  agent's user isn't in that file, for example one from LDAP, pack the setup of your org instead of signing in.
- When the `sfdx-project.json` is in a folder of the repository, add `--project that-folder` to `flash-apx run`.
- FlashApx and its cache stay in the folder `.flash-apx-ci` of the workspace, so the next build on the same agent starts faster.
  The folder also holds the setup of your org and the last license: don't publish the workspace.
- An aborted build gives its place on your CI license back at once.

## A long run on several machines

Run `flash-apx run --ci --shard 1/4` to `4/4` in `parallel` stages, each on an agent of its own, and `stash` the folder
`reports` of each. A last stage unstashes them all and runs `flash-apx merge-reports`, which writes `reports/junit.xml` and
`reports/cobertura.xml`. Each part counts as one of the jobs that your license runs at the same time. This goes with the
packed file or the repository alone, not with the sign-in.
