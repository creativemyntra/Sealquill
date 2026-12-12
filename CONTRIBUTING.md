# Contributing

Thanks for helping. Issues and pull requests are welcome on
[creativemyntra/linkedin-automation](https://github.com/creativemyntra/linkedin-automation).

## Ground rules

- Keep the plugin personal-free. No real names, employers, clients, voice
  samples, posts or settings in the repository. Use made-up examples such as
  `ExampleCorp` in tests and docs.
- Never weaken the text gate. Anything that schedules, publishes, comments or
  reshares must keep requiring the owner's typed approval of the exact text.
- Standard library Python only, 3.9 or later. Open every text file with an
  explicit `encoding="utf-8"`.
- Write fresh. Don't paste code from other projects unless its licence allows
  it and you add the notice to `ACKNOWLEDGEMENTS.md`.

## Develop

```bash
claude --plugin-dir ./linkedin-content-workflow          # try your changes
python3 -m unittest discover -s linkedin-content-workflow/tests
claude plugin validate linkedin-content-workflow
claude plugin validate .claude-plugin/marketplace.json
```

Add or update a test for any change to a hook, a script or the rules.

## Pull requests

- One change per pull request, with a short before and after.
- Update `CHANGELOG.md` under an "Unreleased" heading, and the docs if
  behaviour changes.
- Bump the version in `.claude-plugin/plugin.json` and the marketplace entry
  only when releasing.
