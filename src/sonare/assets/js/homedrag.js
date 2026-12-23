// Home Customize: drag cards between the two columns; on drop, sends the new order.
(() => {
  const grid = () => document.querySelector('[data-key="home-grid"].home-editing');
  const name = (card) => card.dataset.key.slice('home-card-'.length);
  let dragged = null;
  let origin = null; // where the card was: the renderer must find its nodes where it left them

  document.addEventListener('dragstart', (ev) => {
    const card = ev.target.closest?.('[data-key^="home-card-"]');
    if (!card || !grid()?.contains(card)) return;
    dragged = card;
    origin = { parent: card.parentNode, next: card.nextSibling };
    card.classList.add('dragging');
    ev.dataTransfer.effectAllowed = 'move';
    ev.dataTransfer.setData('text/plain', name(card));
  });

  document.addEventListener('dragover', (ev) => {
    const col = ev.target.closest?.('[data-key^="home-col-"]');
    if (!dragged || !col || !grid()?.contains(col)) return;
    ev.preventDefault();
    const after = [...col.querySelectorAll(':scope > [data-key^="home-card-"]:not(.dragging)')]
      .find((card) => ev.clientY < card.getBoundingClientRect().top + card.offsetHeight / 2);
    if (after) col.insertBefore(dragged, after);
    else col.append(dragged);
  });

  document.addEventListener('dragend', () => {
    const g = grid();
    if (!dragged || !g) return;
    dragged.classList.remove('dragging');
    const cols = [...g.querySelectorAll(':scope > [data-key^="home-col-"]')].map((col) =>
      [...col.querySelectorAll(':scope > [data-key^="home-card-"]')].map(name));
    // Put the card back: the new order arrives from the state, and a node moved behind the
    // renderer's back ends up duplicated or in the wrong column.
    origin.parent.insertBefore(dragged, origin.next?.parentNode === origin.parent ? origin.next : null);
    dragged = null;
    UI.emit(Number(g.dataset.id), 'arrange', JSON.stringify(cols));
  });

  new MutationObserver(() => {
    const g = grid();
    document.querySelectorAll('[data-key^="home-card-"]').forEach((card) => {
      card.draggable = Boolean(g?.contains(card));
    });
  }).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['class'] });
})();
