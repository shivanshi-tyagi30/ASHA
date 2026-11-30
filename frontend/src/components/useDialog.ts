import { useEffect, useRef } from 'react';

// Add keyboard/focus behavior to existing modal markup without changing its layout.
export function useDialog(open: boolean, onClose: () => void) {
  const close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    if (!open) return;
    const nodes = document.querySelectorAll<HTMLElement>('[role="dialog"]');
    const dialog = nodes[nodes.length - 1];
    if (!dialog) return;
    dialog.querySelectorAll<HTMLLabelElement>('label').forEach((label, index) => {
      const fields = label.parentElement?.querySelectorAll<HTMLInputElement>('input, select, textarea');
      if (!label.htmlFor && fields?.length === 1) {
        const field = fields[0];
        if (!field.id) field.id = `asha-dialog-field-${index}`;
        label.htmlFor = field.id;
      }
    });
    const previous = document.activeElement as HTMLElement | null;
    const heading = dialog.querySelector('h2');
    if (heading) dialog.setAttribute('aria-label', heading.textContent || '');
    const selector = 'button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), a[href], [tabindex="0"]';
    const focusable = () => Array.from(dialog.querySelectorAll<HTMLElement>(selector)).filter(node => node.getClientRects().length > 0);
    (focusable()[0] || dialog).focus();
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { event.preventDefault(); close.current(); }
      if (event.key !== 'Tab') return;
      const elements = focusable();
      if (!elements.length) { event.preventDefault(); dialog.focus(); return; }
      const first = elements[0], last = elements[elements.length - 1];
      if (event.shiftKey && (document.activeElement === first || !dialog.contains(document.activeElement))) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && (document.activeElement === last || !dialog.contains(document.activeElement))) { event.preventDefault(); first.focus(); }
    };
    document.addEventListener('keydown', onKeyDown);
    return () => { document.removeEventListener('keydown', onKeyDown); previous?.focus(); };
  }, [open]);
}
