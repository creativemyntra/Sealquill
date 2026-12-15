# Contributing

Thanks for helping. Issues and pull requests are welcome on
[creativemyntra/sealquill](https://github.com/creativemyntra/sealquill).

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
claude --plugin-dir ./sealquill          # try your changes
python3 -m unittest discover -s tests
claude plugin validate sealquill
claude plugin validate .claude-plugin/marketplace.json
```

Add or update a test for any change to a hook, a script or the rules.

## Pull requests

- One change per pull request, with a short before and after.
- Update `CHANGELOG.md` under an "Unreleased" heading, and the docs if
  behaviour changes.
- Bump the version in `.claude-plugin/plugin.json` and the marketplace entry
  only when releasing.

## Releasing

Releases are made by the owner. Publishing a GitHub release with the tag
`v<version>` (matching `.claude-plugin/plugin.json`) starts the
`Release zip` workflow: it runs the repository checks and tests, builds
`sealquill-<version>.zip`, and attaches the zip and its SHA-256 file to that
release. A tag that doesn't match the version stops the workflow. Running the
workflow by hand from the Actions tab builds and checks the zip without
uploading it.
