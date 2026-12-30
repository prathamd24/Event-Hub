import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const cssPath = path.resolve(__dirname, '../src/index.css');

test('index.css defines high-contrast :focus-visible ring that overrides outline-none', () => {
    const css = fs.readFileSync(cssPath, 'utf8');

    // Must target all core interactive elements with :focus-visible
    assert.match(css, /:is\(a,\s*button,\s*input,\s*select,\s*textarea,\s*summary,\s*\[tabindex\]\):focus-visible\s*\{/);
    // Must use !important so .outline-none and .focus\:outline-none cannot suppress it
    assert.match(css, /outline:\s*2px\s+solid\s+#818cf8\s*!important/);
    assert.match(css, /outline-offset:\s*2px\s*!important/);
    // Must also provide a high-contrast light-mode ring
    assert.match(css, /\[data-theme="light"\]\s*:is\([^)]+\):focus-visible\s*\{/);
    assert.match(css, /outline:\s*2px\s+solid\s+#4338ca\s*!important/);

    // Must NOT sit inside @layer base (where utilities override it)
    const baseStart = css.indexOf('@layer base');
    const ruleStart = css.indexOf(':is(a, button, input, select, textarea, summary, [tabindex]):focus-visible');
    assert.ok(ruleStart > baseStart, ':focus-visible rule must appear after @layer base');
});
