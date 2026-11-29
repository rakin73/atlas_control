# Backing up retained SEC responses

`runs/` is ignored by Git, so retained responses and snapshots exist only on the machine that retrieved them. Retrieving again does **not** replace a lost copy: SEC content and retrieval times change, which produces different hashes.

Back up the whole store: `raw/` (response bytes), `receipts/` (retrieval records) and `normalized/` (snapshots). Run from the project folder on macOS.

## Back up

Choose a destination outside the project, preferably on another device or encrypted drive. A copy on the same disk does not protect against disk loss.

```bash
BACKUP="/Volumes/YOUR_DRIVE/atlas-snapshots-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$BACKUP/store"
cp -Rp runs/snapshots/. "$BACKUP/store/"
(cd "$BACKUP/store" && find . -type f -print0 | sort -z | xargs -0 shasum -a 256) > "$BACKUP/manifest.sha256"
```

## Verify

```bash
(cd "$BACKUP/store" && shasum -a 256 -c ../manifest.sha256)
.venv/bin/python sec_snapshot.py --store "$BACKUP/store" show SNAPSHOT_HASH > /dev/null && echo verified
```

The first command checks every listed file; it does not report extra files. The second re-derives one snapshot from its raw bytes; repeat it for each pinned hash.

For the pinned snapshots, confirm the backup also reproduces the committed reports (no output from `cmp` means identical):

```bash
.venv/bin/python screen_report.py --store "$BACKUP/store" \
  --snapshot e3046dd175f1851077c2f47cd7ed6b9d5ba890f8ebca057500c87e4496762cba \
  --as-of 2026-11-29T04:30:00+00:00 | cmp - examples/screen/aapl.json
.venv/bin/python screen_report.py --store "$BACKUP/store" \
  --snapshot d8672f42114703fef5ca444c027c95fa6506ee568f5a893fc822909ebbe81465 \
  --as-of 2026-11-29T04:30:00+00:00 | cmp - examples/screen/msft.json
```

The pinned response hashes are also recorded in Git (`tests/fixtures/sec_real/*/provenance.json`), a reference separate from the backup's own manifest.

## Restore

Restore into a **new** folder so nothing is overwritten, verify it, then point commands at it with `--store`:

```bash
if test -e runs/snapshots-restored; then
  echo "Restore destination already exists; choose a new folder. Nothing copied." >&2
else
  mkdir -p runs/snapshots-restored &&
    cp -Rp "$BACKUP/store/." runs/snapshots-restored/ &&
    (cd runs/snapshots-restored && shasum -a 256 -c "$BACKUP/manifest.sha256")
fi
```

If `runs/snapshots` is missing entirely, you may use that name instead.

## Notes

- Files in the store are readable only by their owner; `cp -Rp` keeps that.
- The store does not contain your SEC user-agent string.
- Do not add `runs/` to Git.
- Make a new dated backup after every new retrieval.
- Hashes detect changes to a copy; they do not prove where the data came from.
