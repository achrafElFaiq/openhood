# Overview

The Overview is the first page of the dashboard. It summarises the state of your app: how many requests it received, which ones failed, how long they took and which outside addresses your code called. Use it to see what needs attention, then open the route or run concerned in the other views.

![](../assets/shots/overview-light.png#only-light){ .shot }
![](../assets/shots/overview-dark.png#only-dark){ .shot }

## Summary

The title is your app's `title` and `version`, as given to `FastAPI(...)`. Under it, six numbers:

<div class="stage tiles-stage"><div class="tile-grid"><figure class="tile-fig"><img class="only-l" src="../../assets/shots/ov-tile1-light.png" alt="Runs"><img class="only-d" src="../../assets/shots/ov-tile1-dark.png" alt="Runs"><figcaption><b>Requests received</b><span>With a line of how many came over time.</span></figcaption></figure><figure class="tile-fig"><img class="only-l" src="../../assets/shots/ov-tile2-light.png" alt="Failed"><img class="only-d" src="../../assets/shots/ov-tile2-dark.png" alt="Failed"><figcaption><b>Failed requests</b><span>Status 400 or more, or an error.</span></figcaption></figure><figure class="tile-fig"><img class="only-l" src="../../assets/shots/ov-tile3-light.png" alt="Routes run"><img class="only-d" src="../../assets/shots/ov-tile3-dark.png" alt="Routes run"><figcaption><b>Routes called</b><span>At least once, out of all your routes.</span></figcaption></figure><figure class="tile-fig"><img class="only-l" src="../../assets/shots/ov-tile4-light.png" alt="Median time"><img class="only-d" src="../../assets/shots/ov-tile4-dark.png" alt="Median time"><figcaption><b>Typical request time</b><span>Half of the requests are faster.</span></figcaption></figure><figure class="tile-fig"><img class="only-l" src="../../assets/shots/ov-tile5-light.png" alt="External"><img class="only-d" src="../../assets/shots/ov-tile5-dark.png" alt="External"><figcaption><b>Outside addresses</b><span>APIs, databases, model providers.</span></figcaption></figure><figure class="tile-fig"><img class="only-l" src="../../assets/shots/ov-tile6-light.png" alt="Last run"><img class="only-d" src="../../assets/shots/ov-tile6-dark.png" alt="Last run"><figcaption><b>Latest request</b><span>When it came, and its status.</span></figcaption></figure></div></div>

## Panels

### <span class="chip c-b"><span class="dot b"></span>Routes</span><span class="h-desc">Every route, failing ones first. A route never called shows <em>Never run</em>.</span> { data-toc-label="Routes" .bar .c-b }

<div class="stage"><div class="annot"><img class="only-l" src="../../assets/shots/ov-routes-light.png" alt=""><img class="only-d" src="../../assets/shots/ov-routes-dark.png" alt=""></div></div>

### <span class="chip c-o"><span class="dot o"></span>Errors</span><span class="h-desc">Status codes and errors that reached the client.</span> { data-toc-label="Errors" .bar .c-o }

<div class="stage narrow"><div class="annot"><img class="only-l" src="../../assets/shots/ov-errors-light.png" alt=""><img class="only-d" src="../../assets/shots/ov-errors-dark.png" alt=""></div></div>

### <span class="chip c-y"><span class="dot y"></span>External</span><span class="h-desc">Outside addresses your code reached.</span> { data-toc-label="External" .bar .c-y }

<div class="stage narrow"><div class="annot"><img class="only-l" src="../../assets/shots/ov-external-light.png" alt=""><img class="only-d" src="../../assets/shots/ov-external-dark.png" alt=""></div></div>

### <span class="chip c-b"><span class="dot b"></span>Run times</span><span class="h-desc">One dot per request: when it came, and how long it took. Red dots failed.</span> { data-toc-label="Run times" .bar .c-b }

<div class="stage"><div class="annot"><img class="only-l" src="../../assets/shots/ov-runtimes-light.png" alt=""><img class="only-d" src="../../assets/shots/ov-runtimes-dark.png" alt=""></div></div>

### <span class="chip c-g"><span class="dot g"></span>New</span><span class="h-desc">Things your code did for the first time. See <a href="../runs/#new">what “New” means</a>.</span> { data-toc-label="New" .bar .c-g }

<div class="stage narrow slim"><div class="annot"><img class="only-l" src="../../assets/shots/ov-new-light.png" alt=""><img class="only-d" src="../../assets/shots/ov-new-dark.png" alt=""></div></div>

!!! note "Warnings"
    If some requests could not be followed or saved, a line under the title says how many and why. See [Limits](../about/limits.md).
