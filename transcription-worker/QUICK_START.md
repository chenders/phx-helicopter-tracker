# Transcription worker configuration — deployment deferred

The local `docker-compose.yml` describes a legacy **full-stack** layout, not a
standalone GPU worker. Do not run it on a remote GPU host as if it were GPU-only.
A supported standalone deployment is deferred pending validation of the image,
Python/CUDA dependencies and shared audio/transcript storage.

## Validate legacy configuration without starting services

From this directory, create a private configuration file without overwriting one:

```bash
umask 077
cp -n .env.example .env
```

Fill `POSTGRES_PASSWORD`, `DOCKER_DATABASE_URL` and `SECRET_KEY`. The URL for this
full-stack layout uses `db:5432`, the matching password (URL-encoded), and the
`phoenix_helicopters` database. Use a random signing secret of at least 32 characters.
These values are not rotated automatically and must match the deployed clients.

```bash
docker compose --env-file .env -f docker-compose.yml config --quiet
```

This validates interpolation only: the legacy layout also expects backend,
frontend and database build assets that are not supplied in this directory.
Do not treat validation as permission to create or replace an evidence database.

## Remote GPU prerequisites (not a deployment procedure)

A future standalone worker needs a reachable database/Redis host and published
ports, not `db`/`redis` names belonging to the main server's Compose network.
It also needs the deployed backend's signing secret and **shared or deliberately
synchronized audio and transcript storage**: radio tasks read audio from the
mounted data directory and write transcripts alongside it. Empty local storage
cannot process remote audio; copies must propagate outputs back to the server.

Do not archive the entire backend directory or bake private dotenv files into
images. Transfer only tracked source from a reviewed commit, with explicit private
file exclusions in the build context. Never copy collected evidence as incidental
source packaging. Image and storage verification remain owner/deployment work.

The alternate `QUICKSTART.md` and `start.ps1` deliberately stop here rather than
starting the wrong layout. No live startup or migration is performed by this guide.
