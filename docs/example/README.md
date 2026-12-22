# Example

The app used in the documentation's screenshots: a small bookshop, and a stand-in for a payment provider.

```bash
pip install -r requirements.txt
python payments.py &
uvicorn shop:app --port 8000
```

Then open http://127.0.0.1:8770.
