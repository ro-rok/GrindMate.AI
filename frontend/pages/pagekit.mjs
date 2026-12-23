// Page writer for concept generators (Node). Theme is set before first paint.
export const themeBoot = (key) => `<script>(function(){var d=document.documentElement,q=new URLSearchParams(location.search),k='gm-${key}-theme',t=q.get('theme'),s=null;try{s=localStorage.getItem(k)}catch(e){}d.dataset.theme=(t==='light'||t==='dark')?t:((s==='light'||s==='dark')?s:(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'));if(q.get('motion')==='reduced'||matchMedia('(prefers-reduced-motion: reduce)').matches)d.dataset.motion='reduced';d.classList.add('js')})()</script>`;
export function doc({ key, title, desc = '', css = [], body, bodyAttrs = '', scripts = [], index = true }) {
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, interactive-widget=resizes-content">
${index ? '' : '<meta name="robots" content="noindex">\n'}<title>${title}</title>
<meta name="description" content="${desc}">
${themeBoot(key)}
<link rel="icon" href="/icon.svg">
<link rel="stylesheet" href="/fonts/familjen-grotesk.css">
<link rel="stylesheet" href="/fonts/geist-mono.css">
<link rel="stylesheet" href="/lib/kernel.css">
${css.map((c) => `<link rel="stylesheet" href="${c}">`).join('\n')}
</head>
<body ${bodyAttrs}>
${body}
${scripts.map((s) => `<script type="module" src="${s}"></script>`).join('\n')}
</body>
</html>
`;
}
