# Servers and deployment

OpenHood starts inside your app's process, so the dashboard runs wherever the app runs. This page covers several workers, `--reload`, Docker and remote machines.

## uvicorn, gunicorn, several workers

Each worker serves its own dashboard, on its own port, printed at start. All workers save to the same file, so each dashboard shows the runs of all.

With `host="0.0.0.0"`, only the first worker opens the dashboard. The others print that the port is taken.

## `--reload`

Works. The dashboard comes back at the same address after each reload.

## Docker or a remote machine

The dashboard listens on `127.0.0.1` by default, which cannot be reached from outside a container. Open it to the network and publish the port:

```python
openhood(app, host="0.0.0.0")
```

```bash
docker run -p 8000:8000 -p 8770:8770 my-app
```

!!! warning
    Anyone who can reach that port sees your requests and their data. See [Secrets](secrets.md).

## Right after a start

Requests are followed and saved from the first one.
