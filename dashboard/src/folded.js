// Folded stacks contain semicolon-separated frames followed by a sample count.
export function parseFolded(text) {
  const root = { name: "all samples", value: 0, children: [] };
  const branches = new WeakMap();

  for (const [index, rawLine] of text.split(/\r?\n/).entries()) {
    const line = rawLine.trim();
    if (!line) continue;
    const match = /^(.*\S)\s+(\d+)$/.exec(line);
    if (!match || !Number.isSafeInteger(Number(match[2])) || Number(match[2]) < 1) {
      throw new Error(`Invalid sample count on line ${index + 1}.`);
    }
    const frames = match[1].split(";");
    if (frames.some((frame) => !frame.trim())) {
      throw new Error(`Empty frame on line ${index + 1}.`);
    }
    const count = Number(match[2]);
    let node = root;
    node.value += count;
    for (const frame of frames) {
      if (!branches.has(node)) branches.set(node, new Map());
      const children = branches.get(node);
      const name = frame.trim();
      if (!children.has(name)) {
        const child = { name, value: 0, children: [] };
        children.set(name, child);
        node.children.push(child);
      }
      node = children.get(name);
      node.value += count;
    }
  }
  if (!root.value) throw new Error("The profile contains no samples.");
  sortBySamples(root);
  return root;
}

function sortBySamples(node) {
  node.children.sort((a, b) => b.value - a.value || a.name.localeCompare(b.name));
  for (const child of node.children) {
    sortBySamples(child);
  }
}

export function selfSamples(node) {
  const childSum = node.children.reduce((sum, child) => sum + child.value, 0);
  return Math.max(0, node.value - childSum);
}

// Count matching frames and total matched samples without double-counting nested matches.
export function summarizeSearch(root, query) {
  const needle = query.trim().toLowerCase();
  if (!needle) return null;

  let frames = 0;
  let samples = 0;

  function visit(node, ancestorMatched) {
    const isMatch = node.name.toLowerCase().includes(needle);
    if (isMatch) {
      frames += 1;
      if (!ancestorMatched) samples += node.value;
    }
    const covered = ancestorMatched || isMatch;
    for (const child of node.children) {
      visit(child, covered);
    }
  }

  for (const child of root.children) {
    visit(child, false);
  }

  return { frames, samples };
}
