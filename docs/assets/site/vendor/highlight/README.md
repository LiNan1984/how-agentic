# Highlight.js 11.11.1

Vendored browser assets from the official `highlightjs/cdn-release` distribution:

- https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11.11.1/build/highlight.min.js
- https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11.11.1/build/languages/powershell.min.js
- https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11.11.1/build/LICENSE

License: BSD-3-Clause (see LICENSE). The common browser bundle includes Python,
JSON, Bash, JavaScript, YAML, XML/HTML, and other common languages. PowerShell is
loaded separately. These files are unmodified upstream assets.

The bilingual reader uses explicit fenced-code language labels. Missing or
unsupported labels, including `text` and `pseudocode`, remain plain text.
Token colors live in the reader's styles.css. All highlighting assets are served
locally with the site, so reading requires no request to a highlighting CDN.
