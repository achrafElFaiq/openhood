// Where to draw the cards and the arrows of the Map.

// A layered drawing of a directed graph (Sugiyama's method): ids, links [{a, b}] -> {at: id -> {col, y}, bends: link -> [{col, y}], crossings}
// 1. cycles: the links that close one are found by a depth-first search and set aside                O(V + E)
// 2. columns: the longest way from a start, so that every other link goes from left to right         O(V + E)
// 3. a link over several columns holds a thin place in each, so it goes around the cards
// 4. order in a column: near the neighbours (barycentre), back and forth; the order with the fewest crossings, counted with a Fenwick tree, O(E log V), is kept
// 5. height: as near as possible to the neighbours without overlap: the exact least-squares answer, by pool adjacent violators, O(V)
export function layered(ids, links, { start = () => 0, high = 62, thin = 20 } = {}) {
  const n = ids.length,
    ix = new Map(ids.map((id, i) => [id, i])),
    out = ids.map(() => []),
    deg = new Array(n).fill(0),
    bends = new Map();
  for (const l of links) {
    const a = ix.get(l.a),
      b = ix.get(l.b);
    if (a !== b) {
      out[a].push({ b, l });
      deg[b]++;
    }
  }
  const state = new Uint8Array(n),
    post = [],
    back = new Set(),
    roots = [...Array(n).keys()].sort((x, y) => !!deg[x] - !!deg[y]);
  for (const r of roots) {
    if (state[r]) continue;
    state[r] = 1;
    const st = [[r, 0]];
    while (st.length) {
      const t = st[st.length - 1],
        e = out[t[0]][t[1]++];
      if (!e) {
        state[t[0]] = 2;
        post.push(t[0]);
        st.pop();
      } else if (state[e.b] === 1) back.add(e.l);
      else if (!state[e.b]) {
        state[e.b] = 1;
        st.push([e.b, 0]);
      }
    }
  }
  const col = ids.map((id) => start(id));
  for (let i = n - 1; i >= 0; i--)
    for (const e of out[post[i]]) if (!back.has(e.l)) col[e.b] = Math.max(col[e.b], col[post[i]] + 1);
  const cols = [],
    up = [],
    down = [],
    size = [],
    place = (i, c, s) => {
      (cols[c] ||= []).push(i);
      up[i] = [];
      down[i] = [];
      size[i] = s;
    };
  ids.forEach((_, i) => place(i, col[i], high));
  let m = n;
  const edge = (a, b) => {
    down[a].push(b);
    up[b].push(a);
  };
  for (let a = 0; a < n; a++)
    for (const { b, l } of out[a]) {
      if (back.has(l)) continue;
      let from = a;
      const way = [];
      for (let c = col[a] + 1; c < col[b]; c++) {
        place(m, c, thin);
        col[m] = c;
        edge(from, m);
        way.push(m);
        from = m++;
      }
      edge(from, b);
      if (way.length) bends.set(l, way);
    }
  for (let c = 0; c < cols.length; c++) cols[c] ||= [];
  const pos = new Float64Array(m),
    index = (c) => cols[c].forEach((v, i) => (pos[v] = i));
  cols.forEach((_, c) => index(c));
  const crossings = () => {
    let sum = 0;
    for (let c = 1; c < cols.length; c++) {
      const w = cols[c].length,
        tree = new Int32Array(w + 1);
      let seen = 0;
      for (const v of cols[c - 1]) {
        const t = down[v].map((b) => pos[b]);
        for (const p of t) {
          let s = 0;
          for (let i = p + 1; i; i -= i & -i) s += tree[i];
          sum += seen - s;
        }
        for (const p of t) for (let i = p + 1; i <= w; i += i & -i) tree[i]++;
        seen += t.length;
      }
    }
    return sum;
  };
  let best = crossings(),
    kept = cols.map((c) => [...c]);
  for (let round = 0, idle = 0; best && round < 30 && idle < 6; round++, idle++) {
    const fwd = round % 2 === 0;
    for (let k = 1; k < cols.length; k++) {
      const c = fwd ? k : cols.length - 1 - k,
        near = fwd ? up : down,
        key = new Map(
          cols[c].map((v) => [v, near[v].length ? near[v].reduce((s, x) => s + pos[x], 0) / near[v].length : pos[v]]),
        );
      cols[c].sort((x, y) => key.get(x) - key.get(y) || pos[x] - pos[y]);
      index(c);
    }
    const now = crossings();
    if (now < best) {
      best = now;
      kept = cols.map((c) => [...c]);
      idle = 0;
    }
  }
  kept.forEach((c, i) => {
    cols[i] = c;
  });
  const y = new Float64Array(m);
  for (const c of cols) {
    let t = 0;
    for (const v of c) {
      y[v] = t + size[v] / 2;
      t += size[v];
    }
  }
  const settle = (c, want) => {
    const off = [],
      pools = [];
    let t = 0;
    cols[c].forEach((v, i) => {
      if (i) t += (size[cols[c][i - 1]] + size[v]) / 2;
      off.push(t);
      const w = v < n ? 1 : 2;
      let p = { sum: (want(v) - t) * w, w, n: 1 }; // a bend weighs more: long links stay straight
      while (pools.length && pools[pools.length - 1].sum / pools[pools.length - 1].w > p.sum / p.w) {
        const q = pools.pop();
        p = { sum: p.sum + q.sum, w: p.w + q.w, n: p.n + q.n };
      }
      pools.push(p);
    });
    let i = 0;
    for (const p of pools) for (let k = 0; k < p.n; k++, i++) y[cols[c][i]] = p.sum / p.w + off[i];
  };
  for (let round = 0; round < 9; round++)
    for (let k = 0; k < cols.length; k++) {
      const c = round % 2 ? cols.length - 1 - k : k,
        near = round % 2 ? down : up,
        both = round === 8;
      settle(c, (v) => {
        const t = both ? up[v].concat(down[v]) : near[v];
        return t.length ? t.reduce((s, x) => s + y[x], 0) / t.length : y[v];
      });
    }
  const top = y.reduce((s, v, i) => Math.min(s, v - size[i] / 2), Infinity),
    spot = (i) => ({ col: col[i], y: y[i] - top });
  return {
    at: new Map(ids.map((id, i) => [id, spot(i)])),
    bends: new Map([...bends].map(([l, w]) => [l, w.map(spot)])),
    crossings: best,
    back,
  };
}
