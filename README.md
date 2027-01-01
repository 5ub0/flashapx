<p align="center">
  <a href="https://flashapx.dev"><img src="assets/flashapx.png" alt="FlashApx: run Salesforce Apex tests on your machine" width="720"></a>
</p>

<p align="center">
  <a href="https://flashapx.dev"><b>Website</b></a> ·
  <a href="https://flashapx.dev/docs"><b>Documentation</b></a> ·
  <a href="https://marketplace.visualstudio.com/items?itemName=flashapx.flash-apx"><b>VS Code extension</b></a> ·
  <a href="#in-your-pipeline"><b>CI</b></a> ·
  <a href="https://github.com/5ub0/flashapx/issues/new/choose"><b>Report a bug</b></a>
</p>

# FlashApx

**Run your Salesforce Apex tests on your own machine, without deploying to an org.**

FlashApx is a command-line tool that runs the tests from the files in your Salesforce DX project, including changes
no org has seen yet. What no file states, such as record type Ids, a user's permissions or your org's settings, it
reads from your sandbox and keeps on your machine.

**Use it to:**

- get test results while you write code, without a deployment or an org queue in between
- let an AI coding agent test its own Apex after every change
- step through a test with breakpoints in VS Code
- find failing tests and coverage gaps before you deploy
- run all tests in your CI pipeline, for example on every pull request

> **Free on your own Windows PC or Mac,** also at work: every feature, without an account or a license key.
> [Pipelines](#in-your-pipeline) and Linux machines need a CI key.

**Here for the GitHub action?** Go to [In your pipeline](https://github.com/5ub0/flashapx#in-your-pipeline): one secret and a few
lines, and every pull request runs your Apex tests.

## What a run looks like

An example with made-up classes:

```text
PS> flash-apx run --all
Running 5 classes across 8 workers...
[1/5] AccountServiceTest      Passed (4/4)         0m 01s
[2/5] LeadRoutingTest         Passed (6/6)         0m 01s
[3/5] InvoiceServiceTest      Failed (2/3)         0m 01s
  - InvoiceServiceTest.roundsTaxPerLine on line 41: AssertException: Expected: 19.99, Actual: 20.00
[4/5] OpportunityTriggerTest  Passed (9/9)         0m 02s
[5/5] QuoteCalculatorTest     Passed (5/5)         0m 01s

Total successful methods:          26/27
Total failed methods:              1
Code coverage:                     91.4% (approx.)
```

## How it works

```mermaid
flowchart TD
    P["<b>Your project</b><br/>Apex, triggers, objects, fields, rules, flows<br/><i>your files win</i>"] --> F
    S["<b>Your sandbox</b><br/>Ids, permissions, roles, org settings, package fields<br/><i>fills the gaps</i>"] --> F
    F["<b>FlashApx, on your machine</b><br/>empty in-memory database, no network calls from tests"] --> R["Outcomes, failure messages, line coverage"]
```

FlashApx treats your files as if you had just deployed them. Add a field, a validation rule or a flow, write the test
and run it: none of it has to exist in the sandbox. [More about what comes from where](https://flashapx.dev/how-it-works).

## What it supports

| | |
|---|---|
| **Data** | SOQL, SOSL and DML, record types, formula fields |
| **Automation** | triggers, validation rules, record-triggered and autolaunched flows |
| **Security** | sharing, `System.runAs`, profiles, permission sets and permission set groups |
| **Async Apex** | `@future`, Queueable, Batch and Schedulable, `Test.startTest` and `Test.stopTest` |
| **Mocks** | `HttpCalloutMock`, `StubProvider` |
| **Limits** | governor limits |
| **Results** | Salesforce's failure messages with line numbers, line-by-line code coverage |

### Can I trust the result?

A wrong pass is worse than no answer. When a test needs something FlashApx can't reproduce faithfully, it is reported
as `Blocked`, with the reason, instead of a guess.

We run the same tests in Salesforce and in FlashApx and compare them: more than 5,500 give the same outcome (December
2026). They are the tests of the open-source projects fflib-apex-mocks, fflib-apex-common, force-di and at4dx, and our
own tests of how Salesforce behaves.

### Limits

- The code and flows of installed packages don't run, because Salesforce hides them. Tests that depend on them need mocks.
- CPU time is not measured, because your machine's speed says nothing about Salesforce's.
- Code coverage is an estimate.
- Salesforce stays the final check before production.

## Install

FlashApx runs on Windows and on Mac. You need:

- Windows 10 or 11 (64-bit), or a Mac with an Apple M processor and macOS 11 or later. 64-bit Linux needs a
  [CI key](https://flashapx.dev/docs/licensing#licensing), also on your own computer and in WSL.
- The [Salesforce CLI](https://developer.salesforce.com/tools/salesforcecli), signed in to a sandbox or Developer Edition
  org.
- A Salesforce DX project with its metadata retrieved.

**In VS Code:** get the [FlashApx extension](https://marketplace.visualstudio.com/items?itemName=flashapx.flash-apx) and
choose **Install FlashApx**. It does the rest.

**In a terminal:**

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then open a new terminal.
2. Install FlashApx:

   ```powershell
   uv tool install flash-apx --python 3.14 --index flashapx=https://flashapx.dev/simple
   ```

## Quick start

```powershell
cd C:\path\to\your\project
flash-apx doctor                          # check the setup
flash-apx init --target-org my-sandbox    # read the sandbox's setup; the first time takes a few minutes
flash-apx run --all                       # run every test class
flash-apx run AccountServiceTest          # or one class
flash-apx run AccountServiceTest.testInsert
flash-apx report --below                  # classes and triggers under 75% coverage
```

Exit codes: `0` all passed, `1` some tests failed, `2` errors or blocked tests, `3` the run could not start,
`4` a pipeline job or a Linux machine without a valid CI key. Every command is in the [documentation](https://flashapx.dev/docs).

**With an AI coding agent:** give it the [ready-made instructions](https://flashapx.dev/docs/agents), so that it runs
the tests itself and reads the results correctly.

## Debug with breakpoints

With the [VS Code extension](https://marketplace.visualstudio.com/items?itemName=flashapx.flash-apx) you debug a test while it
runs on your machine, without a debug log:

1. Click beside a line number to set a breakpoint, in a class, a trigger or a test.
2. Press F5, or click the bug beside the test in the FlashApx window.
3. Look at the variables, step through the code, and try Apex or SOQL in the debug console.

It also stops by itself at uncaught exceptions and failed assertions. [How to debug](https://flashapx.dev/docs/vscode)

## In your pipeline

FlashApx runs the same tests in GitHub Actions, GitLab CI, Azure Pipelines, Jenkins and other CI systems, and writes JUnit
and Cobertura files for the results and the coverage:

```text
flash-apx run --all --ci --junit reports/junit.xml --cobertura reports/cobertura.xml
```

A pipeline needs a CI key. [Get one](https://flashapx.dev/register), then follow the
[three steps for your pipeline](https://flashapx.dev/docs/ci). [What it costs](https://flashapx.dev/#pricing)

**In GitHub Actions,** this repository's action does the work. It shows failed tests on the lines of the pull request, and the
results and the coverage on the job's page. Save your CI key as the repository secret `FLASH_APX_CI_KEY`, then add
`.github/workflows/apex-tests.yml`:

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
```

This runs what is in the repository. To use the setup of a sandbox too, or to split a long run over several machines, see
[all options of the action](https://github.com/5ub0/flashapx/blob/main/github-action.md).

## Your code stays on your machine

- Tests run locally. Your code, metadata and results are never sent to us.
- There is no license check on your machine. FlashApx only asks flashapx.dev for a newer version, and you can turn that off.
  flashapx.dev counts downloads by version, source and country, without storing your IP address.
- A pipeline or a Linux machine sends its CI key, a random id of the job, the FlashApx version and the operating system.
- FlashApx reads setup from your sandbox through your own Salesforce CLI. It never reads business records such as
  accounts or contacts, never writes to the org, and refuses production orgs.

[Everything that is stored and sent](https://flashapx.dev/docs#privacy)

## Report a bug

1. Look for your message under [Troubleshooting](https://flashapx.dev/docs#troubleshooting).
2. [Open an issue](https://github.com/5ub0/flashapx/issues/new/choose) and pick the form that fits:
   - **A result differs from Salesforce.** The most useful report of all.
   - **FlashApx doesn't work.** Installing, `init` or `run` stops with an error.
   - **Idea or question.**
3. Add the command, its output and your version (`flash-apx --version`).

**Issues are public.** Leave out your CI key, names of customers, and any code you can't share. A small made-up example that shows the same problem is ideal.

## About this repository

This is where you learn about FlashApx and reach us, and it holds the GitHub action. The tool itself is proprietary, so its
source code isn't here.

FlashApx is an independent product and is not affiliated with Salesforce. Salesforce and Apex are trademarks of
Salesforce, Inc.
