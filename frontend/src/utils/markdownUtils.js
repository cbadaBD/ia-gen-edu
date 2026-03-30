export function parseMarkdownTable(markdown) {
  if (!markdown) return null;
  const lines = markdown.trim().split('\n').filter(line => line.includes('|'));
  if (lines.length < 3) return null;
  
  const extractCells = (line) => {
    return line.split('|').map(s => s.trim()).filter((_, i, arr) => i > 0 && i < arr.length - 1);
  };
  
  const headers = extractCells(lines[0]);
  const rows = [];
  
  for (let i = 2; i < lines.length; i++) {
    const cells = extractCells(lines[i]);
    if (cells.length > 0) {
      rows.push(cells);
    }
  }
  
  return { headers, rows };
}

export function serializeMarkdownTable(headers, rows) {
  let md = '| ' + headers.join(' | ') + ' |\n';
  md += '|' + headers.map(() => ' :--- ').join('|') + '|\n';
  rows.forEach(row => {
    md += '| ' + row.map(r => r.replace(/\n|\|/g, " ")).join(' | ') + ' |\n';
  });
  return md;
}

export function isMarkdownTable(text) {
  if (!text) return false;
  const lines = text.trim().split('\n');
  let tableLinesCount = 0;
  for (const line of lines) {
    if (line.trim().startsWith('|') && line.includes('|')) tableLinesCount++;
  }
  const nonEmpty = lines.filter(l => l.trim().length > 0).length;
  return tableLinesCount > 2 && tableLinesCount >= nonEmpty * 0.4;
}
