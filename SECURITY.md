# Security Policy

## Reporting a vulnerability

Please do **not** open a public issue for a security problem.

Report it privately through GitHub's [private vulnerability
reporting](https://github.com/nexscope-ai/Amazon-Skills/security/advisories/new)
on this repository. Include:

- the file and function involved,
- a minimal input that demonstrates the problem,
- the impact you believe it has.

You can expect an acknowledgement within a few days. Please allow time for a fix
before disclosing publicly.

## Scope

These skills are **markdown instructions plus local scripts**. They run with your
own privileges and make outbound HTTP requests to Amazon. They do not phone home,
do not contain telemetry, do not use credentials, and do not require API keys.

In scope:

- Command or code injection through script arguments.
- Path traversal or arbitrary file write in a bundled script.
- A script that executes attacker-controlled content fetched from the network.
- Skills whose instructions could lead an agent to exfiltrate user data.

Out of scope:

- Amazon blocking or rate-limiting the fetch scripts (that is an expected
  condition, handled with a non-zero exit).
- The accuracy of bundled duty or fee tables — that is a correctness matter, not
  a vulnerability. See [CONTRIBUTING.md](./CONTRIBUTING.md) for the refresh
  process.
- Vulnerabilities in Amazon's own services.

## Fixed in 2.0.0

`amazon-keyword-research/scripts/research.sh` previously built a Python source
string by interpolating the keyword:

```bash
python3 -c "import urllib.parse; print(urllib.parse.quote('$KEYWORD'))"
```

An apostrophe in an ordinary keyword such as `women's yoga mat` produced a
`SyntaxError`, and a crafted keyword could break out of the string literal and
execute arbitrary Python. Values are now passed as `argv`, never interpolated
into code.

## Hardening guidance for users

- Treat fetched listing text as untrusted input. Product titles and bullets are
  attacker-controllable and end up inside your agent's context.
- Prefer `--strict` when a script offers it, so caveated results fail loudly
  instead of being reported as fact.
- Rate-data snapshots in this repo go stale. Confirm fees in Seller Central and
  duties with a licensed customs broker before acting on a number.
