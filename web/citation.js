for (const citation of document.querySelectorAll('[data-citation]')) {
  const button = citation.querySelector('button');
  const details = citation.querySelector('details');
  const text = citation.querySelector('[data-citation-text]');
  const status = citation.querySelector('[role="status"]');
  button.hidden = false;
  button.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(text.textContent.trim());
      status.textContent = 'Citation copied.';
    } catch {
      details.open = true;
      const selection = window.getSelection();
      if (selection) selection.selectAllChildren(text);
      status.textContent = 'Use your device’s Copy command on the citation below.';
    }
  });
}
