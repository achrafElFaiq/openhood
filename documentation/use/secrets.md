# Secrets

OpenHood saves and shows the real values of your requests and functions. Values that look like secrets are replaced with `•••`. This page lists what is hidden and what is not.

## What is hidden

**By name.** A value whose name looks like a secret: `password`, `secret`, `api_key`, `token`, `authorization`, `cookie`, `private_key`, `jwt`, `cvv`, `dsn`, and similar. In arguments, variables, fields and headers.

**By form.** Text that looks like a key, wherever it appears: `Bearer …` headers, JWTs, private keys, passwords in URLs (`user:•••@host`), and keys starting with `sk-`, `pk_`, `ghp_`, `AKIA`, `AIza`, `xox…`.

**Everywhere it goes.** Once a value is hidden by name, the same value is hidden in the rest of the run.

## What is not

A secret with an ordinary name and no recognisable form, such as a code in a field called `value`.
Short values, numbers and plain words are hidden under their own name only.

!!! warning
    The dashboard has no login, like Swagger. Whoever can open its address sees your data.
    By default it listens on `127.0.0.1`: only your own machine can reach it.
