# Dino Done

Dino Done is a calm, memory-first household chore board for Synology DSM.

## Run locally

```
python3 -m app.server
```

The server binds to `0.0.0.0:8090` by default.

Environment variables:

- `DINODONE_DB_PATH` (default `/var/packages/dinodone/var/data/dinodone.db`)
- `DINODONE_ASSETS_DIR` (default `/var/packages/dinodone/var/assets`)
- `DINODONE_BIND_HOST` (default `0.0.0.0`)
- `DINODONE_PORT` (default `8090`)
- `DINODONE_SEED` (optional, makes placeholder selection deterministic)

## Generate placeholders

```
python3 -m app.tools.generate_placeholders
```

## Tests

```
python3 -m unittest
```

## Build SPK

```
./synology/build_spk.sh
```

The package will be written to `synology/build/dinodone.spk`.
