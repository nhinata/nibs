# Changelog

## [0.4.1](https://github.com/nhinata/nibs/compare/v0.4.0...v0.4.1) (2026-12-19)


### Documentation

* add a pull request template ([#45](https://github.com/nhinata/nibs/issues/45)) ([b82fcbe](https://github.com/nhinata/nibs/commit/b82fcbecf109359a9a35d257530d29fb5c58ebab))

## [0.4.0](https://github.com/nhinata/nibs/compare/v0.3.4...v0.4.0) (2026-12-04)


### Features

* serve toc, section and find as MCP tools with nibs mcp ([#43](https://github.com/nhinata/nibs/issues/43)) ([f73e897](https://github.com/nhinata/nibs/commit/f73e89761752d06ad0b6fff08f5aa330f8851588))

## [0.3.4](https://github.com/nhinata/nibs/compare/v0.3.3...v0.3.4) (2026-11-23)


### Bug Fixes

* say when a page was cut at the size limit ([#41](https://github.com/nhinata/nibs/issues/41)) ([779c6b7](https://github.com/nhinata/nibs/commit/779c6b74d623e0a95ab71c301c1f8c207ca725fa)), closes [#17](https://github.com/nhinata/nibs/issues/17)

## [0.3.3](https://github.com/nhinata/nibs/compare/v0.3.2...v0.3.3) (2026-11-19)


### Documentation

* move the details of how a page is read out of the README ([#37](https://github.com/nhinata/nibs/issues/37)) ([99043b4](https://github.com/nhinata/nibs/commit/99043b47dd20c21058f336c7d3d13bb50d70d6be))

## [0.3.2](https://github.com/nhinata/nibs/compare/v0.3.1...v0.3.2) (2026-11-16)


### Bug Fixes

* look for the .md version by the path, and use it only when it is Markdown or plain text ([#32](https://github.com/nhinata/nibs/issues/32)) ([5723806](https://github.com/nhinata/nibs/commit/57238068fde4efaa6d40aae29b242f3141cd917b))

## [0.3.1](https://github.com/nhinata/nibs/compare/v0.3.0...v0.3.1) (2026-11-15)


### Bug Fixes

* keep no user name, password, query or fragment of a URL in the usage record or the cache ([#29](https://github.com/nhinata/nibs/issues/29)) ([b146f97](https://github.com/nhinata/nibs/commit/b146f97ab5f0c3add4a72915394781695d1eca1f))


### Documentation

* add badges to the README and split its long paragraphs into lists ([#31](https://github.com/nhinata/nibs/issues/31)) ([892dd21](https://github.com/nhinata/nibs/commit/892dd2105bb16fb333ff8d504c4bcde18e1b938d))

## [0.3.0](https://github.com/nhinata/nibs/compare/v0.2.1...v0.3.0) (2026-11-10)


### Features

* leave out elements given the role of a left-out element ([#25](https://github.com/nhinata/nibs/issues/25)) ([9ece8f9](https://github.com/nhinata/nibs/commit/9ece8f9ee7b0c293bb18c23610de2e789a458152))


### Bug Fixes

* leave out the contents of a template ([#28](https://github.com/nhinata/nibs/issues/28)) ([8757964](https://github.com/nhinata/nibs/commit/875796445f0942dc50395d4921c5f26e89b1d890))


### Documentation

* show a PostgreSQL page in the example and say what nibs reads ([#27](https://github.com/nhinata/nibs/issues/27)) ([21a9ab2](https://github.com/nhinata/nibs/commit/21a9ab21de3d3756a9ded701915b3e3b0e05dc85))

## [0.2.1](https://github.com/nhinata/nibs/compare/v0.2.0...v0.2.1) (2026-11-05)


### Bug Fixes

* end a left-out element at the closing tag of an element around it ([#21](https://github.com/nhinata/nibs/issues/21)) ([354bf1e](https://github.com/nhinata/nibs/commit/354bf1e4dbf92fc72aa96a3bfcd004ec2d2993d7)), closes [#19](https://github.com/nhinata/nibs/issues/19)

## [0.2.0](https://github.com/nhinata/nibs/compare/v0.1.0...v0.2.0) (2026-11-04)


### Features

* record each page's headings and how it was read in the usage log ([#12](https://github.com/nhinata/nibs/issues/12)) ([397c90e](https://github.com/nhinata/nibs/commit/397c90e389d2feb646f2be19c66d2267338ce390))


### Bug Fixes

* find where sections end in one pass over the headings ([#14](https://github.com/nhinata/nibs/issues/14)) ([5d12dc1](https://github.com/nhinata/nibs/commit/5d12dc1337309d0327c1b8b1aa9140538dd430d8))
* refuse --max and --limit below 1 ([#18](https://github.com/nhinata/nibs/issues/18)) ([075d2d9](https://github.com/nhinata/nibs/commit/075d2d9bcdfa82b7cd798be377117c62cc6610ea))

## 0.1.0 (2026-11-03)


### Features

* read a web page by its headings ([6e42fc1](https://github.com/nhinata/nibs/commit/6e42fc1571dc3a17e93febf0caed0db9d289857d))


### Bug Fixes

* close a code fence only with one at least as long ([#10](https://github.com/nhinata/nibs/issues/10)) ([e4c363d](https://github.com/nhinata/nibs/commit/e4c363d66e23bc12209a5d2cf74925f532b180b4))
* keep article headers, forms and code blocks when reading HTML ([#4](https://github.com/nhinata/nibs/issues/4)) ([7ff6281](https://github.com/nhinata/nibs/commit/7ff62811e90ba1530804212c997fb0eea10782ad))
* read only http and https URLs ([#2](https://github.com/nhinata/nibs/issues/2)) ([11dd070](https://github.com/nhinata/nibs/commit/11dd070561fb2a1fb682ecadaeab9d1224b24aed))
* read the charset a page declares in a meta tag ([#5](https://github.com/nhinata/nibs/issues/5)) ([478c52e](https://github.com/nhinata/nibs/commit/478c52ead8fb284a0b1d8cdfb5c4bf145122b28c))
* show a message instead of a traceback on broken input ([#6](https://github.com/nhinata/nibs/issues/6)) ([6d603c2](https://github.com/nhinata/nibs/commit/6d603c29036f55f68e8328f5e82c5cb74ea12495))
