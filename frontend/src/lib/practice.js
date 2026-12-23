export class BackendUnavailableError extends Error {
  constructor(message = 'MOCK backend unavailable — input preserved for retry') {
    super(message);
    this.name = 'BackendUnavailableError';
    this.labelled = true;
  }
}

export function attachPracticeEditor(textarea, { onEscape } = {}) {
  if (!textarea) throw new TypeError('attachPracticeEditor requires a textarea');
  let releaseNextTab = false;
  const helperId = textarea.getAttribute('aria-describedby') || `${textarea.id || 'gm-editor'}-tab-help`;
  if (!textarea.id) textarea.id = 'gm-editor';
  let helper = document.getElementById(helperId);
  if (!helper) {
    helper = document.createElement('span');
    helper.id = helperId;
    helper.textContent = 'Tab indents. Press Escape, then Tab, to leave the editor.';
    helper.style.position = 'absolute';
    helper.style.width = helper.style.height = '1px';
    helper.style.overflow = 'hidden';
    helper.style.clipPath = 'inset(50%)';
    textarea.insertAdjacentElement('afterend', helper);
  }
  textarea.setAttribute('aria-describedby', helperId);

  const setValueSelection = (value, start, end = start) => {
    textarea.value = value;
    textarea.selectionStart = start;
    textarea.selectionEnd = end;
    textarea.dispatchEvent(new Event('input', { bubbles: true }));
  };

  const indent = () => {
    const { value, selectionStart: start, selectionEnd: end } = textarea;
    const lineStart = value.lastIndexOf('\n', start - 1) + 1;
    const lineEndIndex = value.indexOf('\n', end);
    const lineEnd = lineEndIndex === -1 ? value.length : lineEndIndex;
    const chunk = value.slice(lineStart, lineEnd);
    const indented = chunk.split('\n').map((line) => '    ' + line).join('\n');
    const added = indented.length - chunk.length;
    setValueSelection(value.slice(0, lineStart) + indented + value.slice(lineEnd), start + 4, end + added);
  };

  const unindent = () => {
    const { value, selectionStart: start, selectionEnd: end } = textarea;
    const lineStart = value.lastIndexOf('\n', start - 1) + 1;
    const lineEndIndex = value.indexOf('\n', end);
    const lineEnd = lineEndIndex === -1 ? value.length : lineEndIndex;
    const lines = value.slice(lineStart, lineEnd).split('\n');
    const removals = lines.map((line) => line.match(/^ {1,4}/)?.[0].length || 0);
    const out = lines.map((line, i) => line.slice(removals[i])).join('\n');
    const startRemoval = removals[0] || 0;
    const totalRemoval = removals.reduce((a, b) => a + b, 0);
    setValueSelection(value.slice(0, lineStart) + out + value.slice(lineEnd), Math.max(lineStart, start - startRemoval), Math.max(lineStart, end - totalRemoval));
  };

  const keydown = (event) => {
    if (event.key === 'Escape') {
      releaseNextTab = true;
      onEscape?.(event);
      return;
    }
    if (event.key !== 'Tab') return;
    if (releaseNextTab) {
      releaseNextTab = false;
      return;
    }
    event.preventDefault();
    if (event.shiftKey) unindent();
    else indent();
  };
  textarea.addEventListener('keydown', keydown);
  return {
    getState: () => ({ value: textarea.value, selectionStart: textarea.selectionStart, selectionEnd: textarea.selectionEnd }),
    restore(state) {
      textarea.value = state.value ?? '';
      textarea.selectionStart = state.selectionStart ?? textarea.value.length;
      textarea.selectionEnd = state.selectionEnd ?? textarea.selectionStart;
    },
    releaseFocus() { releaseNextTab = true; },
    destroy() { textarea.removeEventListener('keydown', keydown); }
  };
}

export function createHintLadder({ hints, onChange } = {}) {
  if (!Array.isArray(hints) || hints.length === 0) throw new TypeError('createHintLadder requires hints');
  let count = 0;
  const copy = (hint) => ({ ...hint });
  const emit = () => onChange?.(hints.slice(0, count).map(copy), count);
  return {
    revealNext() {
      if (count < hints.length) count += 1;
      emit();
      return count > 0 ? copy(hints[count - 1]) : null;
    },
    revealed() { return hints.slice(0, count).map(copy); },
    reset() { count = 0; emit(); },
    get count() { return count; },
    get exhausted() { return count >= hints.length; }
  };
}

export function createFeedbackSim({ failFirst = false, latency = 450 } = {}) {
  let calls = 0;
  return function requestFeedback(input = '') {
    calls += 1;
    const fail = failFirst && calls === 1;
    return new Promise((resolve, reject) => {
      setTimeout(() => {
        if (fail) reject(new BackendUnavailableError());
        else resolve({
          simulated: true,
          label: 'Scripted sample — not live AI output',
          inputPreserved: input,
          text: 'Scripted feedback: state the invariant, then test one empty input, one single-element input, and one duplicate-heavy input.'
        });
      }, latency);
    });
  };
}
