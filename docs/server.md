# Run an Atrium memory server

A computer with a local Atrium index can send selected pages and redacted synthesis records to this service. Hosted sessions search that copy and can propose memories. The computers continue working offline. The server administrator can read every stored page and record. Choose a host whose administrators you trust with that material.

**Validation scope.** Repository tests cover synthetic data, request limits, key checks, sync, review and recovery. A separate macOS trial used Homebrew Apache 2.4.72 on loopback, a temporary self-signed certificate trusted by the test client and a words-only server on a Unix socket. With local paths and an ephemeral port, the virtual host below passed its syntax check. HTTPS requests to `/mcp` returned 401 without a key, 405 for authenticated GET and 200 with every tool for authenticated `tools/list`. The challenge file returned 200 and an unrelated path returned 403. The trial used one OS account. Linux account separation, systemd startup and reboot, public certificate renewal, external connectors and real memory transfers remain untested.

## Prepare a dedicated account

Use Linux with a regular login for the service user `atrium`, Python 3.11 or later with venv and SQLite FTS5 trigram support, systemd user services and Apache 2.4. The example uses a dedicated DNS name, an existing certificate and a checkout of this repository at `/srv/atrium/src`. Use a checkout containing the server commands. The instructions do not assume a published package has those commands.

The administrator handles host provisioning and the HTTPS virtual host below. The account needs a traversable parent directory and a private data folder separate from any local Atrium instance. The socket directory inherits the web server group through its setgid bit. Adapt `www-data` to the Apache group on your system.

```sh
sudo install -d -o root -g root -m 0755 /srv/atrium
sudo install -d -o atrium -g atrium -m 0700 /srv/atrium/data /srv/atrium/app
sudo install -d -o atrium -g www-data -m 2710 /srv/atrium/socket
sudo loginctl enable-linger atrium
```

As `atrium`, install a reviewed checkout in a virtual environment. Initialize a new or empty folder. Never use a computer's local index directory. Initialization emits the source computer's key once. In the following commands, `store-key NAME` denotes your own password manager's secure stdin import command. Substitute it before running any key command. Keep shell tracing off, never put the key itself in an argument and do not capture terminal output in a log.

```sh
umask 077
python3 -m venv /srv/atrium/app/venv
. /srv/atrium/app/venv/bin/activate
python -m pip install '/srv/atrium/src[server]'
atrium server init --data /srv/atrium/data --url https://memory.example.com \
  --socket /srv/atrium/socket/memory.sock --threads 4 | store-key source
```

For lexical retrieval alone, add `--words-only` to `init` before the pipe. Otherwise cache the models once as the same user, with network access. The service below uses the offline cache. The first load writes to that cache, because it replaces the model files' symbolic links with hard links and writes `onnx/model_quantized.lookup.onnx` for the embedder. Start the server once as a user who can write there before you make the cache read-only for the service. The check below warns when a model file cannot be read, or is still a symbolic link in a folder that cannot be written, without changing the cache. It answers for the user and the filesystem view it runs in, so run it as the service user. A sandbox that makes the cache read-only for the service alone is not visible to it.

```sh
hf download onnx-community/embeddinggemma-300m-ONNX tokenizer.json onnx/model_quantized.onnx onnx/model_quantized.onnx_data
hf download onnx-community/gte-multilingual-reranker-base tokenizer.json onnx/model_quantized.onnx
HF_HUB_OFFLINE=1 atrium server check --data /srv/atrium/data --json
```

Inspect the warnings even when the command exits successfully. Check trigram support, available memory, model presence and the estimated candidates that fit in a reranking budget. A missing model warning is expected when you deliberately skipped the downloads for word search. The probe uses short invented text. It cannot predict latency on your questions. Each 100,000 vectors adds about 146 MiB of raw float32 data at 384 dimensions. Allow additional memory for the models, metadata, temporary copies and concurrent requests. The check's memory threshold is a heuristic. With the full engine, plan for at least 4 GB. In a 4 GB container with 100,000 vectors, the server process held 1.3 GB at rest, 1.4 GB while it answered and 2.2 GB while it embedded an upload of long records and answered two clients. About 0.5 GB of that stays with the process after the upload. The limit also counts the file cache of the index, and the total reached 3.0 GB. A 2 GB limit ends the process on a large index.

## Keep the service running

As `atrium`, create `~/.config/systemd/user/atrium.service`. The limits below are examples. Check available host headroom first.

```ini
[Unit]
Description=Atrium memory server

[Service]
ExecStart=/srv/atrium/app/venv/bin/atrium server start --data /srv/atrium/data
Environment=HF_HUB_OFFLINE=1
MemoryMax=4G
CPUQuota=400%
Restart=on-failure
RestartSec=10
UMask=0077

[Install]
WantedBy=default.target
```

```sh
systemctl --user daemon-reload
systemctl --user enable --now atrium.service
systemctl --user status atrium.service
```

Check that the socket has mode 0660 and group `www-data`. Its parent must allow group traversal without group writes. The data folder stays at 0700.

## Forward HTTPS to the socket

Have the administrator configure a dedicated virtual host. This example assumes the SSL, proxy, proxy_http and reqtimeout modules are enabled and the certificate files already exist. Keep the public Host header or Atrium rejects it with 421. Reserve the challenge directory for certificate renewal. Remove the sync forwarding rule if no computers need to connect or exchange records. HTTP/1.1 is sufficient.

```apache
<VirtualHost *:443>
    ServerName memory.example.com
    SSLEngine on
    SSLCertificateFile /etc/letsencrypt/live/memory.example.com/fullchain.pem
    SSLCertificateKeyFile /etc/letsencrypt/live/memory.example.com/privkey.pem
    DocumentRoot /srv/atrium/public
    ProxyRequests Off
    ProxyPreserveHost On
    RequestReadTimeout header=10-20,MinRate=500 body=20,MinRate=500
    LimitRequestBody 33554432
    ProxyPass "/.well-known/acme-challenge/" "!"
    ProxyPass "/mcp" "unix:/srv/atrium/socket/memory.sock|http://localhost/mcp"
    ProxyPass "/sync/" "unix:/srv/atrium/socket/memory.sock|http://localhost/sync/"
    <LocationMatch "^/(?!mcp$|sync/|\.well-known/acme-challenge/)">
        Require all denied
    </LocationMatch>
    <Directory /srv/atrium/public/.well-known/acme-challenge>
        Require all granted
    </Directory>
    <IfModule security2_module>
        SecRuleEngine Off
        SecAuditEngine Off
    </IfModule>
    CustomLog /var/log/apache2/atrium-access.log "%t %m %>s %B"
</VirtualHost>
```

Keep these logging changes specific to this virtual host. Inspect inherited audit, tracing, proxy and firewall settings for any other capture of headers or bodies. The Authorization header carries the credential. Provision the challenge webroot for the certificate client, enable the site, and validate the entire Apache configuration before reloading it.

```sh
sudo apache2ctl -t && sudo systemctl reload apache2
```

A request without a key should return 401. A valid key on GET should return 405 because the MCP endpoint accepts POST only. For the second probe, replace `read-key source` with a command that emits the saved key to stdout. Only the pipe receives the header.

```sh
curl -sS -o /dev/null -w '%{http_code}\n' https://memory.example.com/mcp
read-key source | sed 's/^/Authorization: Bearer /' | \
  curl -sS --header @- -o /dev/null -w '%{http_code}\n' https://memory.example.com/mcp
```

## Connect computers and review the first upload

Choose one source computer. It supplies the pages, exclusions, recipe priorities, forget ledger and review decisions. It must sync before the other computers can upload records. A `sync` key can replace statements, so grant it only to trusted computers. Each computer needs a separate key.

On the source, run these commands against the intended local instance. Point each page provider at the base of its indexed identifiers. With `ingest-pages`, use the instance root for each provider, including mounted ones. Repeat `--pages` as needed.

```sh
read-key source | atrium connect https://memory.example.com --pages brain=/srv/example-instance
atrium sync --export /srv/private/first-export
```

The example stdin login saves the key in the local state's mode-0600 `connect.json`. To keep the key only in a password manager, supply `ATRIUM_SERVER_KEY` from its environment integration for both `connect` and every sync instead. The export directory must be new or empty and private. Inspect it offline with a redacting scanner before sending any real data. Put excluded job keys or `provider/path` entries on separate lines in `<state>/sync/held-back.txt`. Repeat the scan in a clean export directory and keep all copies private.

After approval, start with a small record batch. The limit applies to records. Send large batches at a quiet time: a question waits while the server embeds a received record. With four cores the longest records brought a prompt-hook question to 4.6 of its 5 seconds, and past them on a busy host ([measurement](evaluations/2026-12-30-question-wait-during-upload.md)). The source also sends its decision files and configured pages. An active sync holds a lock that prevents `atrium erase`. The default page-removal guard stops a deletion over ten percent of one provider's pages. Use `--confirm-removal` only after verifying the source inventory. Pages of a provider whose folder this computer does not map stay on the server and are counted as kept, even with `--confirm-removal`; map an empty folder for that provider to remove them. A held-back page already sent stays on the server. The server hides an automation verdict and can show it again when the source withdraws it; it deletes an erasure for good.

```sh
atrium sync --limit 1000
atrium sync
atrium sync --full
```

On the server, make a second computer key. On the second computer, use that key with `atrium connect https://memory.example.com` and then run `atrium sync`. A successful connection alone transfers no memory. This computer first asks which records the server lacks and uploads only those.

```sh
atrium server key add laptop --allow sync --data /srv/atrium/data | store-key laptop
```

Schedule regular syncs only after the trial. A fifteen-minute interval is a starting point. Check `last_sync`, `unacknowledged` (the least advanced computer), `unacknowledged_by_source` and `computers` in the host report. A newly hosted memory may have only one copy until a computer receives it.

## Add a hosted application

Issue a separate key per application. Use only `--allow read` for read-only access. The optional [hosted feedback tool](retrieval.md#hosted-feedback) requires both `--allow read` and `--allow feedback`. The endpoint is `https://memory.example.com/mcp`. The HTTP request must carry `Authorization: Bearer` followed by a space and the key.

During a rolling upgrade, use the new CLI to grant feedback. The key ledger keeps the original permission names and stores the grant as an optional boolean `allow_feedback_v1` on the add event. A missing flag means no grant. Older servers and CLIs ignore the flag, so rolling back keeps existing reads and revocations working without a ledger migration. Feedback is unavailable on older servers. Upgrading again restores grants for active keys. Revoke a key before rollback if its grant should stay disabled after the next upgrade.

```sh
atrium server key add editor --allow read --allow remember --data /srv/atrium/data | store-key editor
```

- In Claude, use a custom connector with API-key authentication if the client offers a bearer header. A client requiring OAuth cannot use this server directly.
- For Claude Code, use HTTP transport and a client-managed header. The installed CLI supports `--header`, but passing the expanded key that way exposes it in process arguments. Use an environment reference in the client configuration and verify header expansion in your client version.
- For Codex, supply the key in the client process environment through your password manager and register its variable name with the command below. Restart the client before checking its tool list.

```sh
codex mcp add atrium-hosted --url https://memory.example.com/mcp --bearer-token-env-var ATRIUM_SERVER_KEY
```

Test with invented data first. Confirm the tools `context`, `search`, `recall`, `file_context` and `remember`. A newly saved statement appears as unreviewed in explicit search. It has no vector and stays out of automatic retrieval until reviewed. On the source computer, sync and inspect pending statements. Substitute a real record id from your own review list for `ID`.

Hosted `search` ranks meaning from the vectors the server keeps in memory, in the same order as a read of the index. While that copy is missing or older than the index, it reads the index, which takes longer: about 2.5 seconds over 136,000 vectors.

```sh
atrium sync
atrium review
atrium review --accept ID
atrium sync
```

Use `atrium review --withdraw ID` to withdraw a decision, or `atrium review --withdraw-key editor` to withdraw all memories from that writer. A second computer may still mark an accepted memory unreviewed or show a withdrawn one in explicit search. Forget it at the source to remove it from retrieval. After restoring a forgotten memory, other computers may need `atrium sync --full`. A client whose newer redaction rules change a received statement refuses it and counts the refusal.

## Operate and recover

Authenticated access records go to `access-YYYY-MM.jsonl` in the data folder. They include time, key name, operation, status, record identifiers, latency and response size. They omit the key value, questions and returned text. Set a retention policy because Atrium does not delete these files. Each key gets up to 120 MCP requests per minute and half the available request slots, with a minimum of one. New hosted saves have an in-process rolling limit of 300 saves and 50 MB of text per key per day. The four source decision uploads allow 32 MiB each. Other requests allow 4 MiB.

```sh
atrium server key list --data /srv/atrium/data
atrium server key revoke editor --data /srv/atrium/data
atrium server rebuild --data /srv/atrium/data
```

Revocation stops future access. Replacing the source key requires revoking the old one first, then creating a fresh name with `--allow sync --source`. A rebuild reads the server's own files. Invalid record files get a `.damaged` suffix and a nonzero result. Keep them for inspection and run a full sync from a computer with a good copy. An unreadable file stops the rebuild. Resolve permissions before retrying.

For an upgrade, stop the user service, preserve the private data directory, install the new reviewed checkout into a fresh environment and run the check before switching the service's executable. If the service reads the model cache without write access, load the embedder once as a user who can write there, so that the new version can add `onnx/model_quantized.lookup.onnx`; without it the server works but logs a warning and uses about 768 MB more memory for each question. Keep the previous environment for rollback. After restoring an older server backup, run `atrium sync --full` on every computer. For a lost server, initialize a new empty directory, issue new keys, reconnect and sync the source first, then each other computer. Only the source can send hosted memories back to a rebuilt server. Memories that had not reached it may be lost.

To return to local operation, sync pending memories to the source if possible, stop the scheduled syncs, disable the service with `systemctl --user disable --now atrium.service` and have the administrator remove the proxy. The computers keep their local indexes.
