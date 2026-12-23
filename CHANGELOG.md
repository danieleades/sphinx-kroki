# Changelog

## [0.3.0](https://github.com/danieleades/sphinx-kroki/compare/v0.2.0...v0.3.0) (2026-12-23)


### Features

* add configurable directives and type aliases ([#125](https://github.com/danieleades/sphinx-kroki/issues/125)) ([7cb5870](https://github.com/danieleades/sphinx-kroki/commit/7cb5870f5096adff1b2bf30ddb551bc6bf647b6b))

## [0.2.0](https://github.com/danieleades/sphinx-kroki/compare/v0.1.0...v0.2.0) (2026-12-23)


### ⚠ BREAKING CHANGES

* directive arguments have a fixed order, and a type can no longer be combined with a filename argument. Use the type option instead.

### Features

* pass diagram types through to the Kroki server ([#116](https://github.com/danieleades/sphinx-kroki/issues/116)) ([ef8170e](https://github.com/danieleades/sphinx-kroki/commit/ef8170efd2dec542b4c5fd841047b2577e69d04b))


### Bug Fixes

* address minor potential bugs and tidy some logic ([#15](https://github.com/danieleades/sphinx-kroki/issues/15)) ([3066624](https://github.com/danieleades/sphinx-kroki/commit/30666241abe086b6235993c95cc4393442f5588a))
* **ci:** remove invalid renovate packageRule ([#90](https://github.com/danieleades/sphinx-kroki/issues/90)) ([0f7a72b](https://github.com/danieleades/sphinx-kroki/commit/0f7a72b3f2f50bb073d0fc94ec2620942e106737))
* keep the source location of rendered diagrams ([#113](https://github.com/danieleades/sphinx-kroki/issues/113)) ([35ce7b2](https://github.com/danieleades/sphinx-kroki/commit/35ce7b2e4d38445f7c2eece99a4da80150327812))
* prepare for Sphinx 11 ([#114](https://github.com/danieleades/sphinx-kroki/issues/114)) ([c1cd2cd](https://github.com/danieleades/sphinx-kroki/commit/c1cd2cd5a1e3c16a7252f49ddbefdb7c424347f9))
* warn instead of crashing when a diagram fails to render ([#107](https://github.com/danieleades/sphinx-kroki/issues/107)) ([4873924](https://github.com/danieleades/sphinx-kroki/commit/48739242bdb9df72c9f17eb64f2a40ded43ed232))


### Miscellaneous Chores

* set the next release version to 0.2.0 ([#123](https://github.com/danieleades/sphinx-kroki/issues/123)) ([7c4a32a](https://github.com/danieleades/sphinx-kroki/commit/7c4a32aaef88db3472a65927861b81615a115eec))

## 0.1.0 (2026-04-24)


### Bug Fixes

* tighten linting ([#3](https://github.com/danieleades/sphinx-kroki/issues/3)) ([8ae41ef](https://github.com/danieleades/sphinx-kroki/commit/8ae41efc20d348138c3742641ef55d8a6eae1183))
