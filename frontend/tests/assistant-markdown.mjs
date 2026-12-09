/**
 * AI 回答 Markdown 渲染测试（node 直接运行）。
 * 运行：node tests/assistant-markdown.mjs
 */
import assert from 'node:assert/strict'

import { renderAssistantMarkdown } from '../src/modules/ai-assistant/utils/assistantMarkdown.js'

let passed = 0
const check = (name, fn) => {
  fn()
  passed += 1
  console.log(`  ok - ${name}`)
}

check('renders paragraphs and line breaks', () => {
  const html = renderAssistantMarkdown('第一段\n都还在第一段\n\n第二段')
  assert.equal(html, '<p>第一段<br>都还在第一段</p><p>第二段</p>')
})

check('renders bold and inline code', () => {
  const html = renderAssistantMarkdown('**重点** 与 `code`')
  assert.equal(html, '<p><strong>重点</strong> 与 <code>code</code></p>')
})

check('renders unordered lists', () => {
  const html = renderAssistantMarkdown('- 第一条\n- 第二条')
  assert.equal(html, '<ul><li>第一条</li><li>第二条</li></ul>')
})

check('renders ordered lists', () => {
  const html = renderAssistantMarkdown('1. 先登录\n2. 再检索')
  assert.equal(html, '<ol><li>先登录</li><li>再检索</li></ol>')
})

check('renders comparison tables and drops the separator row', () => {
  const html = renderAssistantMarkdown('| 线路 | 等待 |\n| --- | --- |\n| Bus 852 | 5.8 分钟 |')
  assert.match(html, /<div class="md-table"><table><thead><tr><th>线路<\/th><th>等待<\/th><\/tr><\/thead>/)
  assert.match(html, /<tbody><tr><td>Bus 852<\/td><td>5.8 分钟<\/td><\/tr><\/tbody>/)
})

check('escapes raw HTML instead of rendering it', () => {
  const html = renderAssistantMarkdown('<script>alert(1)</script>')
  assert.ok(!html.includes('<script>'))
  assert.ok(html.includes('&lt;script&gt;'))
})

check('handles empty input', () => {
  assert.equal(renderAssistantMarkdown(''), '')
  assert.equal(renderAssistantMarkdown(null), '')
})

console.log(`\nassistant-markdown: ${passed} checks passed`)
