# Hosted email (since v1.6.0)

`cetic email` manages email domains, mailboxes, aliases and application
tokens.

- **The password is never passed as an argument**: masked interactive input, or
  read from standard input (`printf '%s' "$PASSWORD" | cetic email account create …`).
  A password given as an argument ends up in the shell history and in the
  process list. The 12-character minimum is checked **before** the call;
  otherwise a password that is too short would be typed twice (confirmation)
  for a 422.
- **A domain starts as pending**: the name is reserved, nothing is routed until
  the ownership TXT record is published and checked.
- **`--to` and `--forward` REPLACE** the existing list: passing only one removes
  the others.
- The **default quota comes from the API** (1 GB today): when `--quota-gb` is
  omitted, the CLI sends nothing.
- Antispam settings are not exposed (enforced by the platform), and "Send as"
  shows on the mailbox details but cannot be enabled from the CLI: it is a
  privilege escalation within the domain, delegated through IAM.
- **`CCP_OUTPUT=json` returns the API payload as is** for lists: `jq
  '.[].destinations[]'` gets the array, and a gauge gets `quota_bytes`, not
  "5.0 GB". Human-readable labels only exist in table output.
- **`domain show` returns the MX record in three fields** (full value, server,
  priority) because DNS interfaces ask for two of them: pasting
  `10 mail.example.com.` into the "server" field breaks the record and no mail
  arrives anymore.

```bash
cetic email domain create example.com
cetic email domain show example.com          # DNS records to publish + their state
cetic email domain verify example.com        # checks the ownership TXT record
cetic email domain recheck example.com       # checks the state of the records again
cetic email domain delete example.com --yes  # refused while it holds addresses or aliases

cetic email account create contact@example.com --quota-gb 5   # password prompted
cetic email account list --domain example.com
cetic email account show contact@example.com                  # + mail client settings
cetic email account update contact@example.com \
    --forward archive@elsewhere.com --no-forward-keep         # REPLACES the destinations
cetic email account password contact@example.com              # masked input
cetic email account delete contact@example.com --yes          # no recycle bin

cetic email account token create contact@example.com \
    --comment "backup" --ip 203.0.113.7/32                    # value shown ONCE
cetic email account token list contact@example.com            # the list is authoritative
cetic email account token revoke contact@example.com <TOKEN_ID> --yes

cetic email alias create info@example.com --to contact@example.com --to b@elsewhere.com
cetic email alias create "*@example.com" --to contact@example.com --wildcard
cetic email alias update info@example.com --to only@elsewhere.com   # REPLACES
cetic email alias delete info@example.com --yes
```

[Back to the README](../README.md)
