// Gives every piece of text and every form field a number, in reading order, so it can be found again in another view.
const NUMBERED = new Set(['SELECT', 'TEXTAREA', 'INPUT', 'IMG']);
const numberAll = root => {
  const numbers = new Map();
  const visit = parent => {
    for (const n of (parent.tagName === 'TEMPLATE' ? parent.content : parent).childNodes) {
      if (n.nodeType === 3) { if (n.data.trim()) numbers.set(n, numbers.size); }
      else if (n.nodeType === 1) { if (NUMBERED.has(n.tagName)) numbers.set(n, numbers.size); visit(n); }
    }
  };
  if (root) visit(root);
  return numbers;
};
