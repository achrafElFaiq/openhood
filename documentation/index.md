---
title: Get started
hide: [toc]
---

# What is OpenHood?

OpenHood is a development tool for FastAPI applications. It shows every request your app handles as a graph of the functions it ran, the values they passed and the outside calls they made. It helps you monitor and debug your API while it runs, and builds a map of your API automatically.

<div class="def-graph">
<svg class="hero-graph" viewBox="0 0 352 190" aria-hidden="true">
<g class="e">
<path d="M86 95 L110 95"/>
<path d="M213 95 C228 95 226 30 240 30"/>
<path d="M213 95 C228 95 226 72 240 72"/>
<path class="sel" d="M213 95 C228 95 226 118 240 118"/>
<path d="M213 95 C228 95 226 160 240 160"/>
</g>
<rect class="n route" x="0" y="80" width="86" height="30" rx="15"/><text class="nm" x="43.0" y="93">POST /orders</text><text class="sb" x="43.0" y="104">200 · 8.3 ms</text>
<rect class="n fn" x="110" y="80" width="94" height="30" rx="15"/><text class="nm" x="157.0" y="93">create_order()</text><text class="sb" x="157.0" y="104">6.5 ms</text><circle class="num" cx="204" cy="95" r="9"/><text class="nt" x="204" y="98.5">1</text>
<rect class="n fn" x="240" y="15" width="98" height="30" rx="15"/><text class="nm" x="289.0" y="28">find_book()</text><text class="sb" x="289.0" y="39">0.5 ms</text><circle class="num" cx="338" cy="30" r="9"/><text class="nt" x="338" y="33.5">2</text>
<rect class="n fn" x="240" y="57" width="98" height="30" rx="15"/><text class="nm" x="289.0" y="70">total_price()</text><text class="sb" x="289.0" y="81">0.1 ms</text><circle class="num" cx="338" cy="72" r="9"/><text class="nt" x="338" y="75.5">4</text>
<rect class="n fn sel" x="240" y="103" width="98" height="30" rx="15"/><text class="nm" x="289.0" y="116">pay()</text><text class="sb" x="289.0" y="127">4.0 ms</text><circle class="num" cx="338" cy="118" r="9"/><text class="nt" x="338" y="121.5">5</text>
<rect class="n fn" x="240" y="145" width="98" height="30" rx="15"/><text class="nm" x="289.0" y="158">save_order()</text><text class="sb" x="289.0" y="169">1.3 ms</text><circle class="num" cx="338" cy="160" r="9"/><text class="nt" x="338" y="163.5">6</text>
<rect class="ext" x="248" y="96" width="38" height="12" rx="6"/><text class="et" x="267" y="104.5">External</text>
</svg>
<div class="mini-panel">
  <div class="mp-head"><span class="mp-dot b"></span><div><b>pay()</b><small>Run at 15:25:13 · shop.py:74–77</small></div></div>
  <div class="mp-card">
    <div class="mp-title"><span class="mp-dot o"></span>Execution</div>
    <div class="mp-row"><span>Time</span><code>4.0 ms</code></div>
    <div class="mp-row"><span>Ran</span><code>1 time</code></div>
    <div class="mp-row"><span>External calls</span><code>localhost:8001</code></div>
  </div>
  <div class="mp-card">
    <div class="mp-title"><span class="mp-dot b"></span>Code</div>
    <pre class="mp-code"><i>74</i><em>def</em> pay(amount, card):
<span class="hl"><i>75</i>    answer = httpx.post(…)</span>
<i>76</i>    answer.raise_for_status()
<i>77</i>    <em>return</em> answer.json()["id"]</pre>
  </div>
  <div class="mp-card">
    <div class="mp-title"><span class="mp-dot g"></span>Returned</div>
    <div class="mp-val"><code>'ch_11021'</code></div>
  </div>
</div>
</div>

## Getting started

<div class="steps" markdown>

<div class="step" markdown>
<p class="step-title">Install</p>

```bash
pip install openhood  # requires Python 3.12 and FastAPI 0.143.5, or later
```
</div>

<div class="step" markdown>
<p class="step-title">Add one line to your app</p>

```python hl_lines="2 5"
from fastapi import FastAPI
from openhood import openhood

app = FastAPI()
openhood(app)
```

</div>

<div class="step" markdown>
<p class="step-title">Run your app as usual</p>

```bash
uvicorn main:app
```

```bash
[openhood] http://127.0.0.1:8770  # open this address in your browser
```
</div>

</div>

## The four views

<div class="views" markdown>

<a class="view" href="views/overview/">
  <img class="only-l" src="assets/shots/overview-light.png" alt=""><img class="only-d" src="assets/shots/overview-dark.png" alt="">
  <b>Overview</b><span>Health of the whole app at a glance.</span>
</a>

<a class="view" href="views/api/">
  <img class="only-l" src="assets/shots/api-run-light.png" alt=""><img class="only-d" src="assets/shots/api-run-dark.png" alt="">
  <b>API</b><span>Send a request and follow its execution.</span>
</a>

<a class="view" href="views/map/">
  <img class="only-l" src="assets/shots/map-light.png" alt=""><img class="only-d" src="assets/shots/map-dark.png" alt="">
  <b>Map</b><span>Cartography based on previous runs.</span>
</a>

<a class="view" href="views/runs/">
  <img class="only-l" src="assets/shots/runs-graph-light.png" alt=""><img class="only-d" src="assets/shots/runs-graph-dark.png" alt="">
  <b>Runs</b><span>Saved requests, their details and comparison.</span>
</a>

</div>
