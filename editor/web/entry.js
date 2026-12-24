// Opening a same-page panel keeps the game document visible and its clocks untouched.
(() => {
  const nav = document.querySelector('header nav [data-do="gallery"]');
  if (!nav) return;
  const glyph = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5"/></svg>';
  const makeButton = () => {
    const button = document.createElement('button');
    button.type = 'button';
    button.innerHTML = glyph + '素材库';
    button.dataset.openMaterials = '';
    button.title = '打开素材工作台';
    button.setAttribute('aria-haspopup', 'dialog');
    button.addEventListener('click', open);
    return button;
  };
  const link = makeButton();
  link.id = 'open-materials';
  nav.after(link);

  // The wardrobe is created lazily and redraws its controls when an outfit changes.
  const wardrobe = new MutationObserver(() => {
    const header = document.querySelector('#wardrobe .editor-title');
    if (header && !header.querySelector('[data-open-materials]')) {
      header.querySelector('.editor-close')?.before(makeButton());
    }
  });
  const scan = () => {
    wardrobe.disconnect();
    const dialog = document.querySelector('#wardrobe');
    if (dialog) {
      wardrobe.observe(dialog, {childList:true});
      const close = dialog.querySelector('.editor-close');
      if (close && !dialog.querySelector('[data-open-materials]')) close.before(makeButton());
    }
  };
  new MutationObserver(scan).observe(document.body, {childList:true});
  scan();

  function open(event) {
    event.stopPropagation();
    if (document.getElementById('materials-shell')) return;
    const shell = document.createElement('dialog');
    shell.id = 'materials-shell';
    shell.setAttribute('aria-label','龙巢素材工作台');
    const frame = document.createElement('iframe');
    frame.title = '素材工作台';
    frame.src = '/materials/';
    shell.append(frame);
    const receiver = ({source,origin,data}) => {
      if (origin === location.origin && source === frame.contentWindow && data === 'dragonlab:close-materials') {
        shell.close();
      }
    };
    window.addEventListener('message', receiver);
    shell.addEventListener('cancel', e => {
      e.preventDefault();
      if (frame.contentWindow?.requestStudioClose) frame.contentWindow.requestStudioClose();
      else shell.close();
    });
    shell.addEventListener('close', () => {
      window.removeEventListener('message', receiver);
      shell.remove();
    }, {once:true});
    document.body.append(shell);
    shell.showModal();
    frame.focus();
  }
})();
