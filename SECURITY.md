# Security policy

## Supported versions

Only the latest 0.1.x release receives fixes.

## Reporting a vulnerability

Report vulnerabilities privately with GitHub's "Report a vulnerability" button on the Security tab of this repository (private vulnerability reporting). Do not open a public issue or pull request for a security problem.

If you cannot use private vulnerability reporting, email hashimmohammed212@gmail.com instead.

Please include what you ran, what happened, and the version or commit you used. Remove any private text from your report.

## Scope

In scope:

- Any path where private text could leave the user's machine: network calls, logs, error messages, or generated files that others can read.
- Any path where text that should be redacted (secrets, emails, phone numbers, tokens in URLs) is stored or shown without redaction.
