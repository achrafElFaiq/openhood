DESCRIPTION = """
# Observatoire — « Étoiles » 🔭

Read the **sky** of *tonight*.

| Dome | Mirror |
|------|--------|
| East | 1.2 m  |

```python
client.get("/stars?limit=1")
```

<script>document.title = "changed"</script>
"""

TAGS = [
    {"name": "stars", "description": "Everything that <b>shines</b>."},
    {"name": "domes", "description": "Buildings. 東のドーム", "externalDocs": {"url": "https://domes.example"}},
    {"name": "not used yet", "description": "Planned."},
    {"name": "nights"},
]
