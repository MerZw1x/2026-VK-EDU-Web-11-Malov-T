const form = document.querySelector('.search');
const input = form.querySelector('.search__input');
const list = form.querySelector('.search__results');
let timer;

form.addEventListener('submit', (event) => event.preventDefault());

input.addEventListener('input', () => {
    clearTimeout(timer);
    list.replaceChildren();
    list.hidden = true;

    const query = input.value.trim();
    if (query.length < 2) return;

    timer = setTimeout(async () => {
        const response = await fetch(`${form.action}?q=${encodeURIComponent(query)}`);
        if (!response.ok) return;

        const { results } = await response.json();
        if (input.value.trim() !== query) return;

        for (const result of results) {
            const item = document.createElement('li');
            const link = document.createElement('a');
            link.href = result.url;
            link.textContent = result.title;
            item.append(link);
            list.append(item);
        }

        list.hidden = results.length === 0;
    }, 300);
});