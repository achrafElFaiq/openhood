# Block 3b: saving

**The question:** is every request that ended kept in the file, exactly as it was recorded, whatever happens to the app or to the file?

```
request ends  ->  memory  ->  writing thread  ->  runs.db  ->  dashboard
```

## What is checked

| Check | Red when |
|---|---|
| Every request is listed once | one is missing, or there twice |
| What is read is what was recorded | a value, a call or an error changed on the way |
| Many at once | one is missing, and not counted |
| `kill -9` | a request that was listed is missing, or one is there in part |
| Trouble with the file | the app answers differently, or the dashboard does not say why nothing is saved |
| Several workers, several apps | requests are missing, or in the list of another app |
| Secrets | a known secret is in a file, at any moment |
| 10,000 requests | more are kept, or the Map forgets what the older ones taught |
| Update | the file of an older version cannot be read |

## How

Real servers, with small apps. The client knows what it sent and what it got back; this is compared with the dashboard.

The rules and the user stories: [SPEC.md](../part_3b/SPEC.md). Each test in one line: [TESTED.md](../part_3b/TESTED.md).

```bash
python tests/part_3b/run.py
```

## Not checked here

Which functions are recorded (block 3a), and how the pages draw them.
