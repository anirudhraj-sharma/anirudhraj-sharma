# Icon licenses

The icon path data in `scripts/icons.json` (the `path` and `hex` values) comes
from [Simple Icons](https://github.com/simple-icons/simple-icons), which is
released under [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/).
It was taken from the `develop` branch (package version 16.40.0) on 2026-12-10.

All brand names, logos and trademarks belong to their respective owners. They
appear here only to name the tools listed in this profile. Their use does not
imply any affiliation with or endorsement by those owners.

## Icons with their own license

Simple Icons is CC0, but its data lists a separate license for some icons. The
icons below are used under these licenses:

| Icon | License | Source | Attribution |
| --- | --- | --- | --- |
| JavaScript | MIT | <https://github.com/voodootikigod/logo.js> | Copyright (c) 2011 Christopher Williams |
| GNU Bash | MIT | <https://github.com/odb/official-bash-logo> | Copyright (c) 2016 ol' dirty bashnerds |
| Git | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) | <https://git-scm.com/community/logos> | Git Logo by Jason Long, licensed under the Creative Commons Attribution 3.0 Unported License. Simple Icons redrew it as a single-color 24x24 path. |
| Apache Spark | [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) | <https://apache.org/logos> | Apache Spark and the Spark logo are trademarks of The Apache Software Foundation. |

MIT license text for the JavaScript and GNU Bash icons (copyright lines above):

```text
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Notes

- **AWS** and **VS Code** are not in Simple Icons, so `icons.json` marks them
  `"missing": true` and uses no logo for them.
- **CSS3** uses the Simple Icons `css` icon, which is how Simple Icons now
  publishes the CSS logo. It is the current CSS logo, not the older CSS3 shield.
- **SQL** is a language rather than a product, so it has no logo. `icons.json`
  marks it `"glyph": "database"` and `build_profile.py` draws a plain database
  symbol for it (its own drawing, not taken from Simple Icons).
- **JavaScript**, **HuggingFace** and **Linux** keep their yellow brand colour
  in the light theme, with a thin darker rim for contrast on white.
