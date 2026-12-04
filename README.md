# Acme Notes

A small notes app: notebooks and notes, per user, with search.

```sh
python3 server.py            # http://127.0.0.1:8765
python3 -m unittest discover -s tests
```

Log in as `olivia@acme.test`, `eddie@acme.test`, `mia@acme.test` or `otto@acme.test`, password `demo`.
Data lives in memory; `POST /api/reset` (or a restart) brings back the demo notebooks.

No dependencies: Python 3.9+ and a browser.
