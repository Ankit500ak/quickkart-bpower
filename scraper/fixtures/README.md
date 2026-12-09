# Fixtures — what each file is, honestly

**No file in this directory is a genuine capture from the platforms.**
From this build environment, Blinkit returns a Cloudflare 403 geo-fence
and Zepto returns an AWS WAF challenge (evidence in
`docs/DATA_SOURCES.md`), so genuine payloads can only be captured from
an Indian connection in a real browser session. Every fixture below is
labelled for what it is; none of them is presented as scraped output.

| File | What it is |
|---|---|
| `blinkit_sample.json`, `zepto_sample.json` | Demo payloads in a simplified search-response shape, used by DEMO_MODE. Prices mirror the assignment brief's own sample table. The `captured_for` field inside each file says the same. |
| `blinkit_preloaded_demo.html` | **Synthetic reconstruction** of Blinkit's documented `window.grofers.PRELOADED_STATE` page shape, for testing `BlinkitCollector.parse_preloaded_state`. |
| `zepto_product_demo.html` | **Synthetic reconstruction** of a Zepto product page's schema.org JSON-LD block, for testing `ZeptoCollector.parse_json_ld`. |
| `zepto_rsc_demo.html` | **Synthetic reconstruction** of Zepto's Next.js RSC stream chunks, for testing `ZeptoCollector.parse_rsc_stream`. |
| `microdata_demo.html` | **Synthetic reconstruction** of schema.org microdata product cards + a JSON-LD block, for testing the BeautifulSoup fallback extractor (`scraper/collectors/html_fallback.py`). |

The parser tests in `services/api/tests/test_scraper_pipeline.py` run
against the three HTML fixtures. When a genuine capture is available
(owner's machine, Indian connection), it can be dropped in next to
these and the same parsers run on it unchanged.
