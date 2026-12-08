const assert=require('node:assert/strict');
const fs=require('node:fs');const path=require('node:path');const http=require('node:http');
const {chromium}=require('playwright');
(async()=>{
 const root=path.resolve(process.argv[2]||'ui/static');
 const server=http.createServer((req,res)=>{
  if(req.url==='/'){
   res.setHeader('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; font-src 'self'");
   res.end('<!doctype html><html><head><link rel="stylesheet" href="/vendor/katex/katex.min.css"></head><body><div id="message"></div>'+['vendor/marked/marked.umd.js','vendor/dompurify/purify.min.js','vendor/katex/katex.min.js','rich-text.js'].map(p=>`<script src="/${p}"></script>`).join('')+'</body></html>');return;
  }
  const file=path.resolve(root,'.'+req.url);if(!file.startsWith(root+path.sep)){res.statusCode=404;res.end();return;}
  try {res.setHeader('Content-Type',file.endsWith('.js')?'text/javascript':file.endsWith('.css')?'text/css':'application/octet-stream');res.end(fs.readFileSync(file));}catch{res.statusCode=404;res.end();}
 });
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));let browser;
 try {
  browser=await chromium.launch({channel:'chrome',headless:true});const page=await browser.newPage();const errors=[];page.on('pageerror',e=>errors.push(String(e)));
  await page.goto('http://127.0.0.1:'+server.address().port,{waitUntil:'networkidle'});
  assert.equal(await page.evaluate(()=>typeof window.MarketMindText),'object');
  const text=String.raw`**Research** with *uncertainty* and [source](https://example.org).

| Scenario | Probability |
| --- | --- |
| Base | 60% |

Inline \(x^2 + 1\) and $p=0.6$.

$$
\frac{1}{2}
$$

Cost $3.25 and $2.80.

\`$notmath$\`

<img src=x onerror="window.pwned=true"><script>window.pwned=true</script>
[bad](javascript:alert(1))
\(\href{javascript:alert(1)}{bad}\)`;
  // String construction preserves literal Markdown backticks.
  await page.evaluate(text=>MarketMindText.render(document.querySelector('#message'),text.replaceAll('\\`','`')),text);
  const content=await page.locator('#message').innerText();
  assert.equal(await page.locator('#message strong').count(),1);
  assert.equal(await page.locator('#message table').count(),1);
  assert.ok(await page.locator('#message .katex').count()>=3,content);
  assert.ok(content.includes('Cost $3.25 and $2.80.'),content);
  assert.equal(await page.locator('#message code').innerText(),'$notmath$');
  assert.equal(await page.locator('#message script,#message img,#message [onclick],#message a[href^="javascript:"]').count(),0);
  assert.equal(await page.evaluate(()=>window.pwned),undefined);
  assert.equal(await page.locator('#message a[href="https://example.org/"]').getAttribute('rel'),'noopener noreferrer');
  assert.deepEqual(errors,[]);
  await page.screenshot({path:process.env.MARKETMIND_SCREENSHOT||'/tmp/marketmind-rich-messages.png'});
  console.log('PASS: browser Markdown, table, inline/display math, currency, code, hostile markup, unsafe links, no script errors');
 } finally {if(browser)await browser.close();await new Promise(resolve=>server.close(resolve));}
})().catch(error=>{console.error(error);process.exitCode=1});
