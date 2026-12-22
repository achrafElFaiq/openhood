# Servers and deployment

OpenHood starts inside your app's process, so the dashboard runs wherever the app runs. This page covers several workers, `--reload`, Docker and remote machines.

## uvicorn, gunicorn, several workers

Each worker serves its own dashboard, on its own port, printed at start. All workers save to the same file, so each dashboard shows the runs of all.

## `--reload`

Works. After each reload the code is read again.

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

Requests are followed and saved from the first one. The code is read in the background: about 2 seconds for a small app, more for a large one.
Runs from the very first second can be missing their functions.
