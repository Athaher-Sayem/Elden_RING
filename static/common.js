// Names and reviews are written by people. esc() makes them safe to put into HTML.
const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

async function api(path, options = {}) {
    if (options.body) {
        options = { method: 'POST', ...options, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(options.body) };
    }
    const res = await fetch(path, options);
    const data = res.status === 204 ? null : await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data?.error || 'Something went wrong. Try again.');
    return data;
}

// The picture of a character, or its first letter when there is none.
function portrait(char, className) {
    const letter = `<div class="${className} portrait-letter" aria-hidden="true">${esc([...(char.name || '?')][0])}</div>`;
    if (!/^(https?:\/\/|\/static\/)/.test(char.image || '')) return letter;
    return `<img class="${className}" src="${esc(char.image)}" alt="" data-letter="${esc(letter)}">`;
}
document.addEventListener('error', (e) => {
    if (e.target.dataset?.letter) e.target.outerHTML = e.target.dataset.letter;
}, true);
