# FlashApx

**Run your Salesforce Apex tests on your own machine, without deploying to an org.**

FlashApx runs the tests from the files in your Salesforce DX project. What no file states, such as record type
Ids, a user's permissions or your org's settings, it reads from your sandbox and keeps on your machine. When it
can't reproduce something faithfully, it reports the test as `Blocked` with the reason instead of guessing.

```text
flash-apx init --target-org my-sandbox    # read the sandbox's setup
flash-apx run --all                       # run every test class
flash-apx run AccountServiceTest          # or just one
```

**[Join the free beta](https://flashapx.dev/register)**: every feature on one machine, free until 30 March 2027.
No card needed. Windows 10/11 for now; macOS and Linux follow.

- [How it works](https://flashapx.dev/how-it-works): what comes from your project and what from your sandbox
- [Documentation](https://flashapx.dev/docs)
- [Instructions for AI coding agents](https://flashapx.dev/docs/agents)

## Report a problem or ask a question

[Open an issue](https://github.com/5ub0/flashapx/issues/new/choose). The most useful report is a test whose
result differs from Salesforce.

**Issues are public.** Leave out your license key, your install command (it contains the key), names of customers,
and any code you can't share. A small made-up example that shows the same problem is ideal.

## About this repository

This is where you reach us. FlashApx itself is proprietary, so its source code isn't here.
