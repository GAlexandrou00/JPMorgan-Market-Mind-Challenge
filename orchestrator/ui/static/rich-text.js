/* Offline rendering. Raw HTML is text; sanitized Markdown precedes trusted math rendering. */
(() => {
    const escape = value => value.replace(/[&<>"']/g, c => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;'
    } [c]));
    const parser = new marked.Marked({
        gfm: true,
        breaks: true
    });

    function mathToken(src, block) {
        const patterns = block ? [/^\$\$([\s\S]+?)\$\$(?:\n|$)/, /^\\\[([\s\S]+?)\\\](?:\n|$)/] : [/^\\\(([^\n]+?)\\\)/, /^\$([^$\n]+?)\$(?!\d)/];
        for (const pattern of patterns) {
            const match = pattern.exec(src);
            if (!match) continue;
            const text = match[1];
            if (!block && match[0][0] === '$' && (/^\s|\s$/.test(text) || /^\d[\d,.]*\s/.test(text))) continue;
            return {
                type: block ? 'mathBlock' : 'mathInline',
                raw: match[0],
                text,
                display: block
            };
        }
    }
    const renderer = token => `<span class="math-source" data-display="${token.display}">${escape(token.text)}</span>`;
    parser.use({
        renderer: {
            html: token => escape(token.text)
        },
        extensions: [{
            name: 'mathBlock',
            level: 'block',
            start: src => src.search(/\$\$|\\\[/),
            tokenizer: src => mathToken(src, true),
            renderer
        }, {
            name: 'mathInline',
            level: 'inline',
            start: src => src.search(/\$|\\\(/),
            tokenizer: src => mathToken(src, false),
            renderer
        }]
    });
    window.MarketMindText = {
        render(element, text) {
            try {
                const html = DOMPurify.sanitize(parser.parse(String(text)), {
                    ALLOWED_TAGS: ['p', 'br', 'strong', 'em', 'del', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'li', 'blockquote', 'pre', 'code', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'hr', 'a', 'span'],
                    ALLOWED_ATTR: ['href', 'title', 'class', 'data-display'],
                    ALLOW_DATA_ATTR: false
                });
                element.innerHTML = html;
                element.querySelectorAll('a').forEach(link => {
                    try {
                        const url = new URL(link.getAttribute('href'));
                        if (!['https:', 'http:'].includes(url.protocol)) throw Error('Unsupported link');
                        link.href = url.href;
                        link.target = '_blank';
                        link.rel = 'noopener noreferrer';
                    } catch {
                        link.removeAttribute('href');
                    }
                });
                element.querySelectorAll('.math-source').forEach(slot => {
                    const source = slot.textContent;
                    try {
                        katex.render(source, slot, {
                            displayMode: slot.dataset.display === 'true',
                            trust: false,
                            throwOnError: false,
                            maxSize: 20,
                            maxExpand: 1000,
                            strict: 'ignore'
                        });
                    } catch {
                        slot.textContent = source;
                    }
                });
            } catch {
                element.textContent = String(text);
            }
        }
    };
})();
