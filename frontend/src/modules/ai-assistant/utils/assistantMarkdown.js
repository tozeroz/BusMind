/**
 * 文件：src/modules/ai-assistant/utils/assistantMarkdown.js
 * 用途：把 AI 回答渲染成安全的分段 HTML（段落 / 列表 / 表格 / 粗体 / 行内代码）。
 * 说明：先转义再套用格式，避免模型输出注入 HTML；不引入第三方 markdown 依赖。
 */

const ESCAPE_MAP = {
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;'
}

const escapeHtml = (text) => String(text ?? '').replace(/[&<>"']/g, (char) => ESCAPE_MAP[char])

const renderInline = (text) =>
  escapeHtml(text)
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')

const isTableRow = (line) => line.startsWith('|') && line.endsWith('|')
const isSeparatorRow = (line) => /^\|[\s:|-]+\|$/.test(line)
const splitRow = (line) =>
  line
    .slice(1, -1)
    .split('|')
    .map((cell) => cell.trim())

const renderTable = (rows) => {
  const [header, ...body] = rows
  if (!header) return ''
  const thead = `<thead><tr>${splitRow(header)
    .map((cell) => `<th>${renderInline(cell)}</th>`)
    .join('')}</tr></thead>`
  const tbody = body
    .map(
      (row) =>
        `<tr>${splitRow(row)
          .map((cell) => `<td>${renderInline(cell)}</td>`)
          .join('')}</tr>`
    )
    .join('')
  return `<div class="md-table"><table>${thead}<tbody>${tbody}</tbody></table></div>`
}

export function renderAssistantMarkdown(input) {
  const text = String(input ?? '').replace(/\r\n/g, '\n').trim()
  if (!text) return ''

  const lines = text.split('\n')
  const html = []
  let listType = null
  let paragraph = []
  let table = []

  const flushParagraph = () => {
    if (!paragraph.length) return
    html.push(`<p>${paragraph.map(renderInline).join('<br>')}</p>`)
    paragraph = []
  }
  const flushList = () => {
    if (!listType) return
    html.push(`</${listType}>`)
    listType = null
  }
  const flushTable = () => {
    if (!table.length) return
    html.push(renderTable(table.filter((row) => !isSeparatorRow(row))))
    table = []
  }
  const flushAll = () => {
    flushParagraph()
    flushList()
    flushTable()
  }

  for (const raw of lines) {
    const line = raw.trim()

    if (!line) {
      flushAll()
      continue
    }
    if (isTableRow(line)) {
      flushParagraph()
      flushList()
      table.push(line)
      continue
    }
    flushTable()

    const bullet = line.match(/^[-*•]\s+(.*)$/)
    const ordered = line.match(/^\d+[.)]\s+(.*)$/)
    if (bullet) {
      flushParagraph()
      if (listType !== 'ul') {
        flushList()
        html.push('<ul>')
        listType = 'ul'
      }
      html.push(`<li>${renderInline(bullet[1])}</li>`)
      continue
    }
    if (ordered) {
      flushParagraph()
      if (listType !== 'ol') {
        flushList()
        html.push('<ol>')
        listType = 'ol'
      }
      html.push(`<li>${renderInline(ordered[1])}</li>`)
      continue
    }

    flushList()
    paragraph.push(line)
  }

  flushAll()
  return html.join('')
}
