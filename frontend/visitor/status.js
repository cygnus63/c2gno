export function clearNotice(container) {
  container?.querySelector(':scope > .load-notice')?.remove();
}
export function showNotice(container, message, retry) {
  if (!container) return;
  clearNotice(container);
  const notice = document.createElement('div');
  notice.className = 'load-notice';
  notice.setAttribute('role', 'status');
  const text = document.createElement('p');
  text.textContent = message;
  notice.appendChild(text);
  if (retry) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = document.documentElement.lang === 'en' ? 'Try again' : '다시 시도';
    button.addEventListener('click', async () => {
      if (button.disabled) return;
      button.disabled = true;
      try { await retry(); } finally { button.disabled = false; }
    });
    notice.appendChild(button);
  }
  container.appendChild(notice);
}
