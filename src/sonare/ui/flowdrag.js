// Script flow: drag a step card onto another; on drop, sends [dragged, target, side].
// The cards never move here: the flow is redrawn whole from the state.
(() => {
  const card = (ev) => ev.target.closest?.('.flow-node[data-step]');
  const clear = () => document.querySelectorAll('.flow-node.drop-before, .flow-node.drop-after')
    .forEach((node) => node.classList.remove('drop-before', 'drop-after'));
  const side = (ev, node) => {
    const box = node.getBoundingClientRect();
    return ev.clientY < box.top + box.height / 2 ? 'before' : 'after';
  };
  let dragged = null;

  document.addEventListener('dragstart', (ev) => {
    const node = card(ev);
    if (!node || node.getAttribute('draggable') !== 'true') return;
    dragged = node;
    node.classList.add('dragging');
    ev.dataTransfer.effectAllowed = 'move';
    ev.dataTransfer.setData('text/plain', node.dataset.step);
  });

  document.addEventListener('dragover', (ev) => {
    const node = card(ev);
    if (!dragged || !node || node === dragged) return;
    ev.preventDefault();
    clear();
    node.classList.add(`drop-${side(ev, node)}`);
  });

  document.addEventListener('drop', (ev) => {
    const node = card(ev);
    const flow = node?.closest('[data-key="flow"]');
    if (!dragged || !node || node === dragged || !flow) return;
    ev.preventDefault();
    UI.emit(Number(flow.dataset.id), 'reorder',
      JSON.stringify([dragged.dataset.step, node.dataset.step, side(ev, node)]));
  });

  document.addEventListener('dragend', () => {
    dragged?.classList.remove('dragging');
    dragged = null;
    clear();
  });
})();
