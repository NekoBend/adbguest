# Security policy

## Reporting a vulnerability

Report a suspected vulnerability privately through GitHub: on the repository's **Security** tab, choose **Report a vulnerability**. This is the only channel for reports; there is no email address. Please do not open a public issue for a vulnerability. When you are not sure whether something is a security problem, report it privately anyway.

Please include the adbguest commit you ran (the version number does not identify a snapshot), your operating system and Python version and, when a device is involved, its Android version or API level.

What a device prints and what is on its clipboard can hold personal data. Leave such data out of a report, or replace it with made-up text.

## Supported versions

adbguest is alpha software, and no version is tagged yet. Only the latest commit on the `main` branch is supported.

## What counts as a vulnerability

Any way to make adbguest break a rule that its documentation states is a vulnerability. For example:

- `pinned_jar()` or `require_pinned()` returns bytes whose SHA-256 is not `JAR_SHA256`.
- adbguest opens a network connection, starts a program, or opens a file. The files that Python itself opens to load modules and codecs do not count.
- The clipboard helper does something on the device that [its page](docs/clipboard-helper.md) does not describe: it reads the clipboard, deletes a file other than its own jar, prints the text it was given, or changes the clipboard when its input ended before the line feed.

Documented limits are not vulnerabilities, such as a text that stays on the clipboard after the adb connection was closed, or a jar or a compiled copy of it that is left behind. A limit as the documentation describes it can go in an ordinary issue. If you find a security impact that it does not describe, report it privately.

How a helper is placed, started and cleaned up is up to the program that uses adbguest. That program has its own security policy.
